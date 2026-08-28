"""
database/purchase_returns.py
Sending stock back TO a supplier -- the mirror image of a purchase:
reduces inventory instead of adding it, and reduces what we owe the
supplier instead of increasing it.
"""
from database.db import get_connection


def find_purchases_by_supplier(supplier_id: int):
    conn = get_connection()
    rows = conn.execute("""
        SELECT id, purchase_date, supplier_invoice_number, total
        FROM purchases WHERE supplier_id = ? ORDER BY purchase_date DESC, id DESC
    """, (supplier_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_purchase_items_with_returns(purchase_id: int):
    """Each line item from that purchase, how much has already been
    returned, and how much remains available to return (capped by
    both the original quantity AND whatever is still physically in
    that batch -- can't return stock that's already been sold)."""
    conn = get_connection()
    items = conn.execute("""
        SELECT pi.id AS purchase_item_id, pi.product_id, pi.batch_id,
               pi.quantity AS quantity_purchased, pi.purchase_price,
               p.name AS product_name, b.batch_number, b.quantity AS batch_current_quantity
        FROM purchase_items pi
        JOIN products p ON p.id = pi.product_id
        JOIN batches b ON b.id = pi.batch_id
        WHERE pi.purchase_id = ?
    """, (purchase_id,)).fetchall()

    result = []
    for item in items:
        returned = conn.execute("""
            SELECT COALESCE(SUM(quantity),0) AS r FROM purchase_return_items
            WHERE purchase_item_id = ?
        """, (item["purchase_item_id"],)).fetchone()["r"]
        d = dict(item)
        d["quantity_returned"] = returned
        remaining_from_purchase = d["quantity_purchased"] - returned
        d["max_returnable"] = max(min(remaining_from_purchase, d["batch_current_quantity"]), 0)
        result.append(d)
    conn.close()
    return result


def process_purchase_return(purchase_id, supplier_id, items, reason, created_by):
    """
    items: list of {purchase_item_id, product_id, batch_id, quantity, purchase_price}
    Atomic: creates the return record, reduces each batch's stock, and
    the refund_amount reduces what we owe the supplier (via
    get_supplier_payable, which reads purchase_returns directly).
    """
    if not items:
        raise ValueError("Select at least one item to return.")

    conn = get_connection()
    try:
        refund_amount = sum(i["quantity"] * i["purchase_price"] for i in items)

        cur = conn.execute("""
            INSERT INTO purchase_returns (purchase_id, supplier_id, reason, refund_amount, created_by)
            VALUES (?, ?, ?, ?, ?)
        """, (purchase_id, supplier_id, reason, refund_amount, created_by))
        return_id = cur.lastrowid

        for item in items:
            # Re-check both constraints inside the transaction: can't
            # return more than was purchased-and-not-yet-returned, and
            # can't return more than currently sits in the batch.
            purchase_item = conn.execute(
                "SELECT quantity FROM purchase_items WHERE id=?", (item["purchase_item_id"],)
            ).fetchone()
            already_returned = conn.execute(
                "SELECT COALESCE(SUM(quantity),0) AS r FROM purchase_return_items WHERE purchase_item_id=?",
                (item["purchase_item_id"],)
            ).fetchone()["r"]
            batch = conn.execute("SELECT quantity FROM batches WHERE id=?", (item["batch_id"],)).fetchone()

            if purchase_item is None or batch is None:
                raise ValueError("Purchase item or batch not found.")

            max_returnable = min(purchase_item["quantity"] - already_returned, batch["quantity"])
            if item["quantity"] > max_returnable:
                raise ValueError(
                    f"Cannot return {item['quantity']} units -- only {max_returnable} remain returnable."
                )

            line_total = item["quantity"] * item["purchase_price"]
            conn.execute("""
                INSERT INTO purchase_return_items (purchase_return_id, purchase_item_id, product_id,
                                                     batch_id, quantity, purchase_price, line_total)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (return_id, item["purchase_item_id"], item["product_id"], item["batch_id"],
                  item["quantity"], item["purchase_price"], line_total))

            new_qty = batch["quantity"] - item["quantity"]
            new_status = "SOLD_OUT" if new_qty == 0 else "ACTIVE"
            conn.execute("UPDATE batches SET quantity=?, status=? WHERE id=?",
                         (new_qty, new_status, item["batch_id"]))

        conn.commit()

        from database.auth import log_action
        log_action(created_by, "PURCHASE_RETURN_PROCESSED",
                   f"return_id={return_id} purchase_id={purchase_id} refund=Rs.{refund_amount/100:.2f}")

        return return_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_recent_purchase_returns(limit=50):
    conn = get_connection()
    rows = conn.execute("""
        SELECT pr.id, pr.created_at, s.name AS supplier_name, pr.reason, pr.refund_amount
        FROM purchase_returns pr JOIN suppliers s ON s.id = pr.supplier_id
        ORDER BY pr.id DESC LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]
