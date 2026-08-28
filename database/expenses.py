"""
database/expenses.py
Recording pharmacy overhead (rent, salaries, electricity, etc.) so
profit calculations can subtract it from gross profit -- gross profit
alone overstates how the business is actually doing.
"""
from database.db import get_connection

EXPENSE_CATEGORIES = [
    "Rent", "Electricity", "Salaries", "Internet", "Transport",
    "Maintenance", "Miscellaneous", "Other",
]


def create_expense(category, description, amount_paisa, payment_method, expense_date, created_by):
    conn = get_connection()
    conn.execute("""
        INSERT INTO expenses (category, description, amount, payment_method, expense_date, created_by)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (category, description, amount_paisa, payment_method, expense_date, created_by))
    conn.commit()
    conn.close()


def get_expenses(date_from=None, date_to=None):
    conn = get_connection()
    query = "SELECT e.*, u.full_name AS created_by_name FROM expenses e LEFT JOIN users u ON u.id = e.created_by WHERE 1=1"
    params = []
    if date_from:
        query += " AND e.expense_date >= ?"
        params.append(date_from)
    if date_to:
        query += " AND e.expense_date <= ?"
        params.append(date_to)
    query += " ORDER BY e.expense_date DESC, e.id DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_expenses_total(date_from=None, date_to=None, payment_method=None):
    conn = get_connection()
    query = "SELECT COALESCE(SUM(amount),0) AS t FROM expenses WHERE 1=1"
    params = []
    if date_from:
        query += " AND expense_date >= ?"
        params.append(date_from)
    if date_to:
        query += " AND expense_date <= ?"
        params.append(date_to)
    if payment_method:
        query += " AND payment_method = ?"
        params.append(payment_method)
    row = conn.execute(query, params).fetchone()
    conn.close()
    return row["t"]
