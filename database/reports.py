"""
database/reports.py
Every report is just a read-only query against data we're already
saving correctly elsewhere (sales, purchases, batches, expenses...).
Nothing here writes to the database -- reports only look, never touch.
"""
from datetime import date
from database.db import get_connection


# ---------------- SALES REPORTS ----------------

def sales_summary(date_from: str, date_to: str):
    conn = get_connection()
    rows = conn.execute("""
        SELECT s.invoice_number, s.created_at, COALESCE(c.name,'Walk-in') AS customer_name,
               u.full_name AS cashier_name, s.subtotal, s.discount, s.total, s.payment_method
        FROM sales s
        LEFT JOIN customers c ON c.id = s.customer_id
        JOIN users u ON u.id = s.cashier_id
        WHERE s.status='COMPLETED' AND date(s.created_at) BETWEEN ? AND ?
        ORDER BY s.created_at
    """, (date_from, date_to)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def sales_by_product(date_from: str, date_to: str):
    conn = get_connection()
    rows = conn.execute("""
        SELECT p.name AS product_name, SUM(si.quantity) AS qty_sold,
               SUM(si.line_total) AS revenue,
               SUM((si.unit_price - si.unit_cost) * si.quantity) AS profit
        FROM sale_items si
        JOIN sales s ON s.id = si.sale_id
        JOIN products p ON p.id = si.product_id
        WHERE s.status='COMPLETED' AND date(s.created_at) BETWEEN ? AND ?
        GROUP BY p.id ORDER BY revenue DESC
    """, (date_from, date_to)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def sales_by_payment_method(date_from: str, date_to: str):
    conn = get_connection()
    rows = conn.execute("""
        SELECT payment_method, COUNT(*) AS invoice_count, SUM(total) AS total_amount
        FROM sales
        WHERE status='COMPLETED' AND date(created_at) BETWEEN ? AND ?
        GROUP BY payment_method ORDER BY total_amount DESC
    """, (date_from, date_to)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def sales_by_customer(date_from: str, date_to: str):
    conn = get_connection()
    rows = conn.execute("""
        SELECT COALESCE(c.name,'Walk-in') AS customer_name,
               COUNT(*) AS invoice_count, SUM(s.total) AS total_amount
        FROM sales s LEFT JOIN customers c ON c.id = s.customer_id
        WHERE s.status='COMPLETED' AND date(s.created_at) BETWEEN ? AND ?
        GROUP BY s.customer_id ORDER BY total_amount DESC
    """, (date_from, date_to)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ---------------- PURCHASE REPORTS ----------------

def purchases_summary(date_from: str, date_to: str):
    conn = get_connection()
    rows = conn.execute("""
        SELECT p.id, p.purchase_date, s.name AS supplier_name,
               p.supplier_invoice_number, p.total, p.paid_amount,
               (p.total - p.paid_amount) AS balance
        FROM purchases p JOIN suppliers s ON s.id = p.supplier_id
        WHERE p.purchase_date BETWEEN ? AND ?
        ORDER BY p.purchase_date
    """, (date_from, date_to)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def purchases_by_supplier(date_from: str, date_to: str):
    conn = get_connection()
    rows = conn.execute("""
        SELECT s.name AS supplier_name, COUNT(*) AS purchase_count,
               SUM(p.total) AS total_amount, SUM(p.paid_amount) AS total_paid
        FROM purchases p JOIN suppliers s ON s.id = p.supplier_id
        WHERE p.purchase_date BETWEEN ? AND ?
        GROUP BY p.supplier_id ORDER BY total_amount DESC
    """, (date_from, date_to)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ---------------- INVENTORY REPORTS ----------------

def current_stock_report():
    conn = get_connection()
    rows = conn.execute("""
        SELECT p.name AS product_name, b.batch_number, b.quantity,
               b.purchase_price, p.retail_price, b.expiry_date, b.status
        FROM batches b JOIN products p ON p.id = b.product_id
        WHERE b.quantity > 0
        ORDER BY p.name, b.expiry_date
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def low_stock_report():
    conn = get_connection()
    rows = conn.execute("""
        SELECT p.name AS product_name, p.min_stock_level,
               COALESCE(SUM(b.quantity),0) AS current_stock
        FROM products p
        LEFT JOIN batches b ON b.product_id = p.id AND b.status='ACTIVE'
        WHERE p.is_active = 1
        GROUP BY p.id
        HAVING current_stock < p.min_stock_level
        ORDER BY current_stock ASC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def expiry_report(bucket: str):
    """bucket: 'EXPIRED', '30', '60', '90', '180', or 'ALL'."""
    conn = get_connection()
    today = date.today().isoformat()
    if bucket == "EXPIRED":
        where = "b.expiry_date < ?"
        params = (today,)
    elif bucket == "ALL":
        where = "1=1"
        params = ()
    else:
        where = "b.expiry_date BETWEEN ? AND date(?, '+' || ? || ' days') AND b.status='ACTIVE'"
        params = (today, today, bucket)

    rows = conn.execute(f"""
        SELECT p.name AS product_name, b.batch_number, b.quantity,
               b.purchase_price, b.expiry_date,
               (julianday(b.expiry_date) - julianday(?)) AS days_left
        FROM batches b JOIN products p ON p.id = b.product_id
        WHERE {where} AND b.quantity > 0
        ORDER BY b.expiry_date ASC
    """, (today, *params)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def stock_valuation_report():
    conn = get_connection()
    rows = conn.execute("""
        SELECT p.name AS product_name, SUM(b.quantity) AS total_qty,
               SUM(b.quantity * b.purchase_price) AS cost_value,
               SUM(b.quantity * p.retail_price) AS retail_value
        FROM batches b JOIN products p ON p.id = b.product_id
        WHERE b.status='ACTIVE'
        GROUP BY p.id ORDER BY cost_value DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ---------------- PROFIT REPORTS ----------------

def profit_by_product(date_from: str, date_to: str):
    """Same shape as sales_by_product but named for the Profit report tab."""
    return sales_by_product(date_from, date_to)


def monthly_profit_report(year: int):
    from database.accounting import get_net_profit
    results = []
    for month in range(1, 13):
        month_str = f"{year}-{month:02d}"
        first_day = f"{month_str}-01"
        # last day of month, safely, using SQLite date math
        conn = get_connection()
        last_day = conn.execute("SELECT date(?, 'start of month', '+1 month', '-1 day') AS d", (first_day,)).fetchone()["d"]
        conn.close()
        net = get_net_profit(first_day, last_day)
        results.append({"month": month_str, "net_profit": net})
    return results


# ---------------- FINANCIAL REPORTS ----------------

def financial_summary(date_from: str, date_to: str):
    from database.expenses import get_expenses_total
    from database.accounting import get_gross_profit, get_net_profit
    conn = get_connection()

    total_receivable = conn.execute("""
        SELECT COALESCE(SUM(opening_balance),0) AS v FROM customers
    """).fetchone()["v"]
    # add unpaid sale amounts too, for a true current receivable figure
    unpaid_sales = conn.execute("""
        SELECT COALESCE(SUM(total - amount_received),0) AS v FROM sales
        WHERE status='COMPLETED' AND total > amount_received
    """).fetchone()["v"]

    total_payable = conn.execute("SELECT COALESCE(SUM(opening_balance),0) AS v FROM suppliers").fetchone()["v"]
    unpaid_purchases = conn.execute("""
        SELECT COALESCE(SUM(total - paid_amount),0) AS v FROM purchases WHERE total > paid_amount
    """).fetchone()["v"]

    conn.close()

    return {
        "total_receivable": total_receivable + unpaid_sales,
        "total_payable": total_payable + unpaid_purchases,
        "expenses_in_range": get_expenses_total(date_from, date_to),
        "gross_profit_in_range": get_gross_profit(date_from, date_to),
        "net_profit_in_range": get_net_profit(date_from, date_to),
    }
