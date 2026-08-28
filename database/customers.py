"""
database/customers.py
Customer accounts and credit (Udhaar) tracking. A customer's balance
owed = opening balance + unpaid portion of every completed sale to
them - payments they've made - credit issued back to them via returns.
"""
from database.db import get_connection


def get_customers():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM customers ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def create_customer(name, phone="", address="", opening_balance_paisa=0):
    conn = get_connection()
    conn.execute("""
        INSERT INTO customers (name, phone, address, opening_balance)
        VALUES (?, ?, ?, ?)
    """, (name, phone, address, opening_balance_paisa))
    conn.commit()
    conn.close()


def get_customer_balance(customer_id: int) -> int:
    """
    What this customer currently owes us, in paisa:
        opening balance
      + unpaid portion of every completed sale (total - amount_received)
      - payments they've made since
      - credit issued back to them via sale returns
    A "Walk-in Customer" (id=1) will normally show 0 since walk-in
    sales are paid in full at the counter.
    """
    conn = get_connection()
    customer = conn.execute("SELECT opening_balance FROM customers WHERE id=?", (customer_id,)).fetchone()
    if customer is None:
        conn.close()
        return 0

    unpaid_sales = conn.execute("""
        SELECT COALESCE(SUM(total - amount_received), 0) AS u
        FROM sales WHERE customer_id=? AND status='COMPLETED' AND total > amount_received
    """, (customer_id,)).fetchone()["u"]

    payments = conn.execute(
        "SELECT COALESCE(SUM(amount),0) AS a FROM customer_payments WHERE customer_id=?",
        (customer_id,)
    ).fetchone()["a"]

    credit_returns = conn.execute("""
        SELECT COALESCE(SUM(refund_amount),0) AS a FROM sale_returns
        WHERE customer_id=? AND refund_method='CREDIT'
    """, (customer_id,)).fetchone()["a"]

    conn.close()
    return customer["opening_balance"] + unpaid_sales - payments - credit_returns


def get_customer_ledger(customer_id: int):
    """Combined, date-sorted list of sales (that added credit), payments, and returns."""
    conn = get_connection()
    sales = conn.execute("""
        SELECT created_at AS date, 'SALE' AS type, invoice_number AS reference,
               (total - amount_received) AS debit, 0 AS credit
        FROM sales
        WHERE customer_id = ? AND status='COMPLETED' AND total > amount_received
    """, (customer_id,)).fetchall()
    payments = conn.execute("""
        SELECT payment_date AS date, 'PAYMENT' AS type, COALESCE(note,'payment') AS reference,
               0 AS debit, amount AS credit
        FROM customer_payments WHERE customer_id = ?
    """, (customer_id,)).fetchall()
    returns = conn.execute("""
        SELECT sr.created_at AS date, 'RETURN' AS type,
               'return on ' || s.invoice_number AS reference,
               0 AS debit, sr.refund_amount AS credit
        FROM sale_returns sr JOIN sales s ON s.id = sr.sale_id
        WHERE sr.customer_id = ? AND sr.refund_method='CREDIT'
    """, (customer_id,)).fetchall()
    conn.close()

    combined = [dict(r) for r in sales] + [dict(r) for r in payments] + [dict(r) for r in returns]
    combined.sort(key=lambda r: r["date"])
    return combined


def record_customer_payment(customer_id: int, amount_paisa: int, note: str, created_by: int):
    conn = get_connection()
    conn.execute("""
        INSERT INTO customer_payments (customer_id, amount, note, created_by)
        VALUES (?, ?, ?, ?)
    """, (customer_id, amount_paisa, note, created_by))
    conn.commit()
    conn.close()
