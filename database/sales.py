"""
database/sales.py
All the business logic behind a sale: searching products, allocating
stock using FEFO (First-Expiry-First-Out), and the atomic transaction
that saves the invoice AND deducts stock together. "Atomic" here means
if anything goes wrong partway through, NOTHING is saved and NO stock
is touched -- this is what keeps stock counts trustworthy even if the
app crashes or two cashiers hit "complete sale" at the same moment.
"""
from datetime import date
from database.db import get_connection


def search_products(query: str):
    """Search by name, generic name, barcode, or SKU. Returns list of dicts."""
    conn = get_connection()
    like = f"%{query}%"
    rows = conn.execute("""
        SELECT id, name, generic_name, barcode, retail_price
        FROM products
        WHERE is_active = 1
          AND (name LIKE ? OR generic_name LIKE ? OR barcode = ? OR sku LIKE ?)
        ORDER BY name
        LIMIT 30
    """, (like, like, query, like)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_available_stock(product_id: int) -> int:
    """Total sellable stock across all active, non-expired batches."""
    conn = get_connection()
    row = conn.execute("""
        SELECT COALESCE(SUM(quantity),0) AS s FROM batches
        WHERE product_id=? AND status='ACTIVE' AND expiry_date >= date('now')
    """, (product_id,)).fetchone()
    conn.close()
    return row["s"]


def allocate_fefo(product_id: int, quantity_needed: int):
    """
    Picks which batch(es) to sell from, earliest expiry first (FEFO).
    If one batch doesn't have enough, it spills into the next-earliest
    batch automatically -- this is exactly what real pharmacies do.

    Returns a list of allocation dicts (possibly more than one, if it
    had to span batches):
        {batch_id, batch_number, expiry_date, qty, unit_cost}

    NOTE: expired batches are never included here -- expired stock
    cannot be sold (spec rule: "Expired products cannot normally be sold").
    """
    conn = get_connection()
    batches = conn.execute("""
        SELECT id, batch_number, expiry_date, quantity, purchase_price
        FROM batches
        WHERE product_id = ? AND status = 'ACTIVE' AND quantity > 0
          AND expiry_date >= date('now')
        ORDER BY expiry_date ASC
    """, (product_id,)).fetchall()
    conn.close()

    allocation = []
    remaining = quantity_needed
    for b in batches:
        if remaining <= 0:
            break
        take = min(remaining, b["quantity"])
        allocation.append({
            "batch_id": b["id"], "batch_number": b["batch_number"],
            "expiry_date": b["expiry_date"], "qty": take,
            "unit_cost": b["purchase_price"],
        })
        remaining -= take
    return allocation


def get_customers():
    conn = get_connection()
    rows = conn.execute("SELECT id, name FROM customers ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def _next_invoice_number(conn):
    today_str = date.today().strftime("%Y%m%d")
    row = conn.execute(
        "SELECT COUNT(*) AS c FROM sales WHERE invoice_number LIKE ?",
        (f"INV-{today_str}-%",)
    ).fetchone()
    seq = row["c"] + 1
    return f"INV-{today_str}-{seq:04d}"


def complete_sale(cart_items, customer_id, cashier_id, discount_paisa,
                   payment_method, amount_received_paisa):
    """
    cart_items: list of dicts, each already resolved to ONE specific batch:
        {product_id, batch_id, batch_number, quantity, unit_price, unit_cost}
    (the POS screen builds this list by calling allocate_fefo per product)

    Returns invoice_number on success.
    Raises ValueError with a human-readable message if the cart is
    empty or stock changed underneath us (re-checked here, not just
    trusted from what the UI showed a moment ago).
    """
    if not cart_items:
        raise ValueError("Cart is empty.")

    conn = get_connection()
    try:
        subtotal = sum(item["quantity"] * item["unit_price"] for item in cart_items)
        total = max(subtotal - discount_paisa, 0)
        change = max(amount_received_paisa - total, 0)

        invoice_number = _next_invoice_number(conn)

        cur = conn.execute("""
            INSERT INTO sales (invoice_number, customer_id, cashier_id, subtotal,
                                discount, total, amount_received, change_given,
                                payment_method, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'COMPLETED')
        """, (invoice_number, customer_id, cashier_id, subtotal, discount_paisa,
              total, amount_received_paisa, change, payment_method))
        sale_id = cur.lastrowid

        for item in cart_items:
            # Re-check stock right here, inside the transaction -- protects
            # against a race condition if two sales happen at nearly the
            # same instant.
            batch = conn.execute(
                "SELECT quantity FROM batches WHERE id = ?", (item["batch_id"],)
            ).fetchone()
            if batch is None or batch["quantity"] < item["quantity"]:
                raise ValueError(
                    f"Stock changed for batch {item.get('batch_number','?')} -- "
                    f"please refresh and try again."
                )

            line_total = item["quantity"] * item["unit_price"]
            conn.execute("""
                INSERT INTO sale_items (sale_id, product_id, batch_id, quantity,
                                         unit_price, unit_cost, line_total)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (sale_id, item["product_id"], item["batch_id"], item["quantity"],
                  item["unit_price"], item["unit_cost"], line_total))

            new_qty = batch["quantity"] - item["quantity"]
            new_status = "SOLD_OUT" if new_qty == 0 else "ACTIVE"
            conn.execute(
                "UPDATE batches SET quantity = ?, status = ? WHERE id = ?",
                (new_qty, new_status, item["batch_id"])
            )

        conn.commit()

        from database.auth import log_action
        log_action(cashier_id, "SALE_COMPLETED", f"{invoice_number} total=Rs.{total/100:.2f}")

        return invoice_number
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
