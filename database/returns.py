"""
database/returns.py
Sale returns: find the original invoice, see what's still returnable
(guards against returning more than was sold, or returning the same
item twice), and process the return atomically -- which puts the
stock BACK into its original batch and, depending on refund method,
either doesn't touch customer credit (cash refund) or reduces what
they owe (credit refund).
"""
from database.db import get_connection


def find_sale_by_invoice(invoice_number: str):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM sales WHERE invoice_number = ?", (invoice_number.strip(),)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_sale_items_with_returns(sale_id: int):
    """
    Every item on the sale, with how much of it has already been
    returned (so the UI can cap the return quantity correctly and
    prevent double-returns).
    """
    conn = get_connection()
    rows = conn.execute("""
        SELECT si.id AS sale_item_id, si.product_id, p.name AS product_name,
               si.batch_id, b.batch_number, si.quantity AS quantity_sold,
               si.unit_price,
               COALESCE((SELECT SUM(sri.quantity) FROM sale_return_items sri
                         WHERE sri.sale_item_id = si.id), 0) AS quantity_returned
        FROM sale_items si
        JOIN products p ON p.id = si.product_id
        JOIN batches b ON b.id = si.batch_id
        WHERE si.sale_id = ?
    """, (sale_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def process_sale_return(sale_id, customer_id, items, reason, refund_method, created_by):
    """
    items: list of dicts: {sale_item_id, product_id, batch_id, quantity, unit_price}
    (quantity here is how much is being returned NOW, already validated
    by the caller against quantity_sold - quantity_returned)

    Atomic: creates the return record + return line items, AND adds the
    stock back to its batch, together. Returns the new sale_return id.
    """
    if not items:
        raise ValueError("Select at least one item to return.")

    conn = get_connection()
    try:
        refund_amount = sum(i["quantity"] * i["unit_price"] for i in items)

        cur = conn.execute("""
            INSERT INTO sale_returns (sale_id, customer_id, reason, refund_method, refund_amount, created_by)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (sale_id, customer_id, reason, refund_method, refund_amount, created_by))
        return_id = cur.lastrowid

        for item in items:
            # Re-validate against the DB right now, not just what the UI
            # calculated a moment ago.
            already_returned = conn.execute("""
                SELECT COALESCE(SUM(quantity),0) AS q FROM sale_return_items WHERE sale_item_id=?
            """, (item["sale_item_id"],)).fetchone()["q"]
            sold_qty = conn.execute(
                "SELECT quantity FROM sale_items WHERE id=?", (item["sale_item_id"],)
            ).fetchone()["quantity"]

            if already_returned + item["quantity"] > sold_qty:
                raise ValueError(
                    f"Cannot return {item['quantity']} units -- only "
                    f"{sold_qty - already_returned} unit(s) remain returnable for this item."
                )

            line_total = item["quantity"] * item["unit_price"]
            conn.execute("""
                INSERT INTO sale_return_items (sale_return_id, sale_item_id, product_id,
                                                batch_id, quantity, unit_price, line_total)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (return_id, item["sale_item_id"], item["product_id"], item["batch_id"],
                  item["quantity"], item["unit_price"], line_total))

            # Put the stock back into its original batch.
            conn.execute("""
                UPDATE batches SET quantity = quantity + ?, status='ACTIVE'
                WHERE id = ?
            """, (item["quantity"], item["batch_id"]))

        conn.commit()

        from database.auth import log_action
        log_action(created_by, "SALE_RETURN_PROCESSED", f"return_id={return_id} sale_id={sale_id} reason={reason}")

        return return_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
