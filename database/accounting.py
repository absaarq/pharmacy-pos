"""
database/accounting.py
Two things: (1) a daily cash summary that shows exactly what changed
the physical cash drawer today -- cash sales in, customer payments in,
supplier payments out, cash expenses out, cash refunds out -- so the
pharmacy can do a daily cash closing and catch discrepancies early.
And (2) real net profit: gross profit (using each sale item's actual
batch cost, per business rule #6) minus that period's expenses.
"""
from datetime import date, timedelta
from database.db import get_connection

CASH_ONLINE_METHODS = ("BANK TRANSFER", "JAZZCASH", "EASYPAISA")


def get_previous_closing_cash(before_date_str: str) -> int:
    """The actual counted closing cash from the most recent closing
    before this date -- used as today's opening cash unless overridden."""
    conn = get_connection()
    row = conn.execute("""
        SELECT actual_closing_cash FROM cash_closings
        WHERE closing_date < ? ORDER BY closing_date DESC LIMIT 1
    """, (before_date_str,)).fetchone()
    conn.close()
    return row["actual_closing_cash"] if row else 0


def get_daily_cash_summary(date_str: str):
    conn = get_connection()

    cash_sales = conn.execute("""
        SELECT COALESCE(SUM(total),0) AS t FROM sales
        WHERE date(created_at)=? AND status='COMPLETED' AND payment_method='CASH'
    """, (date_str,)).fetchone()["t"]

    card_sales = conn.execute("""
        SELECT COALESCE(SUM(total),0) AS t FROM sales
        WHERE date(created_at)=? AND status='COMPLETED' AND payment_method='CARD'
    """, (date_str,)).fetchone()["t"]

    online_sales = conn.execute("""
        SELECT COALESCE(SUM(total),0) AS t FROM sales
        WHERE date(created_at)=? AND status='COMPLETED' AND payment_method IN (?,?,?)
    """, (date_str, *CASH_ONLINE_METHODS)).fetchone()["t"]

    credit_sales = conn.execute("""
        SELECT COALESCE(SUM(total),0) AS t FROM sales
        WHERE date(created_at)=? AND status='COMPLETED' AND payment_method='CREDIT'
    """, (date_str,)).fetchone()["t"]

    customer_payments = conn.execute("""
        SELECT COALESCE(SUM(amount),0) AS t FROM customer_payments WHERE payment_date=?
    """, (date_str,)).fetchone()["t"]

    supplier_payments = conn.execute("""
        SELECT COALESCE(SUM(amount),0) AS t FROM supplier_payments WHERE payment_date=?
    """, (date_str,)).fetchone()["t"]

    cash_expenses = conn.execute("""
        SELECT COALESCE(SUM(amount),0) AS t FROM expenses
        WHERE expense_date=? AND payment_method='CASH'
    """, (date_str,)).fetchone()["t"]

    cash_refunds = conn.execute("""
        SELECT COALESCE(SUM(refund_amount),0) AS t FROM sale_returns
        WHERE date(created_at)=? AND refund_method='CASH'
    """, (date_str,)).fetchone()["t"]

    conn.close()

    opening_cash = get_previous_closing_cash(date_str)
    computed_closing = (opening_cash + cash_sales + customer_payments
                         - supplier_payments - cash_expenses - cash_refunds)

    return {
        "opening_cash": opening_cash,
        "cash_sales": cash_sales,
        "card_sales": card_sales,
        "online_sales": online_sales,
        "credit_sales": credit_sales,
        "customer_payments": customer_payments,
        "supplier_payments": supplier_payments,
        "cash_expenses": cash_expenses,
        "cash_refunds": cash_refunds,
        "computed_closing_cash": computed_closing,
    }


def save_cash_closing(date_str, opening_cash, computed_closing, actual_closing, notes, created_by):
    """One closing per date -- re-closing the same date overwrites it (INSERT OR REPLACE)."""
    conn = get_connection()
    conn.execute("""
        INSERT INTO cash_closings (closing_date, opening_cash, computed_closing_cash,
                                    actual_closing_cash, notes, created_by)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(closing_date) DO UPDATE SET
            opening_cash=excluded.opening_cash,
            computed_closing_cash=excluded.computed_closing_cash,
            actual_closing_cash=excluded.actual_closing_cash,
            notes=excluded.notes,
            created_by=excluded.created_by,
            created_at=datetime('now')
    """, (date_str, opening_cash, computed_closing, actual_closing, notes, created_by))
    conn.commit()
    conn.close()


def get_cash_closing_history(limit=30):
    conn = get_connection()
    rows = conn.execute("""
        SELECT cc.*, u.full_name AS closed_by_name FROM cash_closings cc
        LEFT JOIN users u ON u.id = cc.created_by
        ORDER BY closing_date DESC LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_gross_profit(date_from: str, date_to: str) -> int:
    """
    Uses each sale item's unit_cost snapshot (the actual batch purchase
    price at the moment it was sold -- business rule #6), NOT today's
    prices. Return items reduce it back out (we made less profit than
    the original sale suggested, since the item came back).
    """
    conn = get_connection()
    sales_profit = conn.execute("""
        SELECT COALESCE(SUM((si.unit_price - si.unit_cost) * si.quantity), 0) AS p
        FROM sale_items si JOIN sales s ON s.id = si.sale_id
        WHERE s.status='COMPLETED' AND date(s.created_at) BETWEEN ? AND ?
    """, (date_from, date_to)).fetchone()["p"]

    returns_profit_reduction = conn.execute("""
        SELECT COALESCE(SUM((sri.unit_price - si.unit_cost) * sri.quantity), 0) AS p
        FROM sale_return_items sri
        JOIN sale_items si ON si.id = sri.sale_item_id
        JOIN sale_returns sr ON sr.id = sri.sale_return_id
        WHERE date(sr.created_at) BETWEEN ? AND ?
    """, (date_from, date_to)).fetchone()["p"]

    conn.close()
    return sales_profit - returns_profit_reduction


def get_net_profit(date_from: str, date_to: str) -> int:
    from database.expenses import get_expenses_total
    gross = get_gross_profit(date_from, date_to)
    expenses = get_expenses_total(date_from, date_to)
    return gross - expenses
