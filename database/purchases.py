"""
database/purchases.py
Business logic for bringing stock IN: recording a purchase from a
supplier (which creates/updates batches -- this is the other half of
FEFO, since a purchase is what puts a batch there for POS to sell from
later), and tracking what the pharmacy owes each supplier.
"""
from database.db import get_connection


# ---------------- Suppliers ----------------

def get_suppliers():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM suppliers ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def create_supplier(name, company="", phone="", address="", email="", ntn_strn="", opening_balance_paisa=0):
    conn = get_connection()
    conn.execute("""
        INSERT INTO suppliers (name, company, phone, address, email, ntn_strn, opening_balance)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (name, company, phone, address, email, ntn_strn, opening_balance_paisa))
    conn.commit()
    conn.close()


def get_supplier_payable(supplier_id: int) -> int:
    """
    What we currently owe this supplier, in paisa:
        opening balance
      + total of all purchases made from them
      - amounts paid at the time of those purchases
      - any later ad-hoc payments
      - refunds from purchase returns (stock we sent back to them)
    """
    conn = get_connection()
    supplier = conn.execute("SELECT opening_balance FROM suppliers WHERE id=?", (supplier_id,)).fetchone()
    purchases_total = conn.execute(
        "SELECT COALESCE(SUM(total),0) AS t, COALESCE(SUM(paid_amount),0) AS p FROM purchases WHERE supplier_id=?",
        (supplier_id,)
    ).fetchone()
    payments_total = conn.execute(
        "SELECT COALESCE(SUM(amount),0) AS a FROM supplier_payments WHERE supplier_id=?",
        (supplier_id,)
    ).fetchone()
    returns_total = conn.execute(
        "SELECT COALESCE(SUM(refund_amount),0) AS a FROM purchase_returns WHERE supplier_id=?",
        (supplier_id,)
    ).fetchone()
    conn.close()

    if supplier is None:
        return 0
    return (supplier["opening_balance"] + purchases_total["t"]
            - purchases_total["p"] - payments_total["a"] - returns_total["a"])


def get_supplier_ledger(supplier_id: int):
    """Combined, date-sorted list of purchases, payments, and purchase returns for this supplier."""
    conn = get_connection()
    purchases = conn.execute("""
        SELECT purchase_date AS date, 'PURCHASE' AS type,
               COALESCE(supplier_invoice_number, 'purchase #' || id) AS reference,
               total AS debit, paid_amount AS credit
        FROM purchases WHERE supplier_id = ?
    """, (supplier_id,)).fetchall()
    payments = conn.execute("""
        SELECT payment_date AS date, 'PAYMENT' AS type,
               COALESCE(note, 'payment') AS reference,
               0 AS debit, amount AS credit
        FROM supplier_payments WHERE supplier_id = ?
    """, (supplier_id,)).fetchall()
    returns = conn.execute("""
        SELECT date(created_at) AS date, 'PURCHASE RETURN' AS type,
               COALESCE(reason, 'return #' || id) AS reference,
               0 AS debit, refund_amount AS credit
        FROM purchase_returns WHERE supplier_id = ?
    """, (supplier_id,)).fetchall()
    conn.close()

    combined = [dict(r) for r in purchases] + [dict(r) for r in payments] + [dict(r) for r in returns]
    combined.sort(key=lambda r: r["date"])
    return combined


def record_supplier_payment(supplier_id: int, amount_paisa: int, note: str, created_by: int):
    conn = get_connection()
    conn.execute("""
        INSERT INTO supplier_payments (supplier_id, amount, note, created_by)
        VALUES (?, ?, ?, ?)
    """, (supplier_id, amount_paisa, note, created_by))
    conn.commit()
    conn.close()


# ---------------- Products (for the purchase-entry dropdown) ----------------

def get_products_for_dropdown():
    conn = get_connection()
    rows = conn.execute("SELECT id, name, barcode FROM products WHERE is_active=1 ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ---------------- Purchase entry ----------------

def _get_or_create_batch(conn, product_id, batch_number, supplier_id,
                          manufacturing_date, expiry_date, purchase_price_paisa, quantity):
    """
    If this exact product+batch_number already exists (restocking the
    same batch), add to its quantity. Otherwise create a new batch row.
    Returns the batch_id.
    """
    existing = conn.execute(
        "SELECT id, quantity FROM batches WHERE product_id=? AND batch_number=?",
        (product_id, batch_number)
    ).fetchone()

    if existing:
        conn.execute(
            "UPDATE batches SET quantity = quantity + ?, status='ACTIVE' WHERE id=?",
            (quantity, existing["id"])
        )
        return existing["id"]

    cur = conn.execute("""
        INSERT INTO batches (product_id, batch_number, supplier_id, manufacturing_date,
                              expiry_date, purchase_price, quantity, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'ACTIVE')
    """, (product_id, batch_number, supplier_id, manufacturing_date,
          expiry_date, purchase_price_paisa, quantity))
    return cur.lastrowid


def record_purchase(supplier_id, supplier_invoice_number, items, paid_amount_paisa, created_by):
    """
    items: list of dicts:
        {product_id, batch_number, manufacturing_date, expiry_date,
         quantity, bonus_quantity, purchase_price, discount}
    (purchase_price and discount are in paisa)

    Atomic: saves the purchase record, its line items, AND creates/updates
    every batch together. If anything fails, nothing is saved and no
    stock is added.

    Also updates each product's retail_price is NOT touched here --
    pricing stays a deliberate decision made in Product Management, not
    silently overwritten by whatever the last purchase cost was.

    Returns the new purchase_id.
    """
    if not items:
        raise ValueError("Add at least one item to the purchase.")

    conn = get_connection()
    try:
        total = 0
        for item in items:
            line_total = (item["quantity"] * item["purchase_price"]) - item.get("discount", 0)
            total += line_total

        cur = conn.execute("""
            INSERT INTO purchases (supplier_id, supplier_invoice_number, total, paid_amount, created_by)
            VALUES (?, ?, ?, ?, ?)
        """, (supplier_id, supplier_invoice_number, total, paid_amount_paisa, created_by))
        purchase_id = cur.lastrowid

        for item in items:
            total_qty = item["quantity"] + item.get("bonus_quantity", 0)
            batch_id = _get_or_create_batch(
                conn, item["product_id"], item["batch_number"], supplier_id,
                item.get("manufacturing_date"), item["expiry_date"],
                item["purchase_price"], total_qty
            )
            line_total = (item["quantity"] * item["purchase_price"]) - item.get("discount", 0)
            conn.execute("""
                INSERT INTO purchase_items (purchase_id, product_id, batch_id, quantity,
                                             bonus_quantity, purchase_price, discount, line_total)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (purchase_id, item["product_id"], batch_id, item["quantity"],
                  item.get("bonus_quantity", 0), item["purchase_price"],
                  item.get("discount", 0), line_total))

        conn.commit()

        from database.auth import log_action
        log_action(created_by, "PURCHASE_RECORDED", f"purchase_id={purchase_id} total=Rs.{total/100:.2f}")

        return purchase_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_recent_purchases(limit=50):
    conn = get_connection()
    rows = conn.execute("""
        SELECT p.id, p.purchase_date, s.name AS supplier_name,
               p.supplier_invoice_number, p.total, p.paid_amount
        FROM purchases p JOIN suppliers s ON s.id = p.supplier_id
        ORDER BY p.id DESC LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]
