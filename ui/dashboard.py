"""
ui/dashboard.py
Every number here is a real SQL query against pharmacy.db -- nothing
hardcoded. Top row is the at-a-glance KPIs with a trend chart; the
detail grid below keeps every number from the original dashboard for
anyone who wants the full picture.
"""
from datetime import date, timedelta
from PySide6.QtWidgets import (
    QWidget, QGridLayout, QLabel, QFrame, QVBoxLayout, QHBoxLayout,
    QScrollArea, QGroupBox
)
from PySide6.QtCore import Qt
from database.db import get_connection
from ui.theme import CARD_PALETTES

import matplotlib
matplotlib.use("QtAgg")
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure


def rs(paisa: int) -> str:
    """Format paisa (integer) as a 'Rs. 1,234.00' string for display."""
    return f"Rs. {paisa / 100:,.2f}"


class StatCard(QFrame):
    def __init__(self, title, value, color="#2563eb"):
        super().__init__()
        self.setStyleSheet(f"""
            QFrame {{
                background-color: white;
                border-left: 5px solid {color};
                border-radius: 6px;
                padding: 10px;
            }}
        """)
        layout = QVBoxLayout()
        val_label = QLabel(str(value))
        val_label.setStyleSheet("font-size: 20px; font-weight: bold; border: none;")
        title_label = QLabel(title)
        title_label.setStyleSheet("color: #555; font-size: 12px; border: none;")
        layout.addWidget(val_label)
        layout.addWidget(title_label)
        self.setLayout(layout)


class BigStatCard(QFrame):
    """The pastel-tinted KPI cards along the top, matching the
    reference dashboard's style: soft background, icon, big number,
    small caption."""
    def __init__(self, icon, title, value, bg_color, accent_color):
        super().__init__()
        self.setMinimumHeight(100)
        self.setStyleSheet(f"""
            QFrame {{
                background-color: {bg_color};
                border-radius: 16px;
                padding: 16px;
            }}
        """)
        layout = QVBoxLayout()
        layout.setSpacing(4)

        icon_label = QLabel(icon)
        icon_label.setStyleSheet(f"font-size: 20px; border: none; background: transparent;")
        layout.addWidget(icon_label)

        val_label = QLabel(str(value))
        val_label.setStyleSheet(f"font-size: 24px; font-weight: 800; color: {accent_color}; border: none; background: transparent;")
        layout.addWidget(val_label)

        title_label = QLabel(title)
        title_label.setStyleSheet("color: #6b6f80; font-size: 12px; font-weight: 600; border: none; background: transparent;")
        layout.addWidget(title_label)

        self.setLayout(layout)


class TrendChart(FigureCanvas):
    """Sales vs. Net Profit over the last 14 days -- the same shape of
    chart as the reference dashboard's 'Orders Overview' line graph."""
    def __init__(self, dates, sales_values, profit_values):
        fig = Figure(figsize=(6, 3), dpi=100)
        fig.patch.set_facecolor("#ffffff")
        super().__init__(fig)
        ax = fig.add_subplot(111)
        ax.set_facecolor("#ffffff")

        x = range(len(dates))
        ax.plot(x, sales_values, color="#e0912b", linewidth=2.5, label="Sales", marker="o", markersize=3)
        ax.plot(x, profit_values, color="#7c4fe0", linewidth=2.5, label="Net Profit", marker="o", markersize=3)

        ax.set_xticks(list(x)[::2])
        ax.set_xticklabels([d[5:] for d in dates][::2], fontsize=8, color="#8a8d9c")
        ax.tick_params(axis="y", labelsize=8, colors="#8a8d9c")
        for spine in ["top", "right"]:
            ax.spines[spine].set_visible(False)
        for spine in ["left", "bottom"]:
            ax.spines[spine].set_color("#e7e7ec")
        ax.grid(axis="y", color="#f0f0f3", linewidth=1)
        ax.legend(fontsize=8, frameon=False, loc="upper left")
        fig.tight_layout()


class DashboardWidget(QWidget):
    def __init__(self, current_user: dict = None):
        super().__init__()
        self.current_user = current_user or {}

        outer = QVBoxLayout()
        outer.setContentsMargins(0, 0, 0, 0)
        self.setLayout(outer)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        outer.addWidget(scroll)

        content = QWidget()
        self.content_layout = QVBoxLayout()
        self.content_layout.setSpacing(18)
        content.setLayout(self.content_layout)
        scroll.setWidget(content)

        # ---- Header ----
        name = self.current_user.get("full_name", "").split(" ")[0] or "there"
        title = QLabel(f"Welcome, {name} \U0001F44B")
        title.setObjectName("DashboardTitle")
        subtitle = QLabel("Here's what's happening in your pharmacy today.")
        subtitle.setObjectName("DashboardSubtitle")
        self.content_layout.addWidget(title)
        self.content_layout.addWidget(subtitle)

        # ---- Top KPI row (filled in refresh()) ----
        self.kpi_row = QHBoxLayout()
        self.kpi_row.setSpacing(14)
        self.content_layout.addLayout(self.kpi_row)

        # ---- Trend chart ----
        self.chart_box = QGroupBox("Sales & Profit Trend (Last 14 Days)")
        self.chart_layout = QVBoxLayout()
        self.chart_box.setLayout(self.chart_layout)
        self.content_layout.addWidget(self.chart_box)

        # ---- Detail grid ----
        self.detail_box = QGroupBox("Full Details")
        self.grid = QGridLayout()
        self.grid.setSpacing(14)
        self.detail_box.setLayout(self.grid)
        self.content_layout.addWidget(self.detail_box)
        self.content_layout.addStretch()

        self.refresh()

    def refresh(self):
        stats = self._compute_stats()
        from database.permissions import can_view_profit
        show_profit = can_view_profit(self.current_user.get("role", "CASHIER"))

        # ---- Top KPI cards ----
        while self.kpi_row.count():
            item = self.kpi_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        kpis = [("\U0001F4B0", "Today's Sales", rs(stats["today_sales"]))]
        if show_profit:
            kpis.append(("\U0001F4C8", "Today's Net Profit", rs(stats["today_net_profit"])))
        kpis.append(("\U0001F9FE", "Today's Invoices", stats["today_invoice_count"]))
        kpis.append(("\U0001F4E6", "Total Products", stats["total_products"]))

        for i, (icon, label, value) in enumerate(kpis):
            bg, accent = CARD_PALETTES[i % len(CARD_PALETTES)]
            self.kpi_row.addWidget(BigStatCard(icon, label, value, bg, accent))

        # ---- Trend chart ----
        while self.chart_layout.count():
            item = self.chart_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if show_profit:
            dates, sales_vals, profit_vals = self._get_trend_data()
            self.chart_layout.addWidget(TrendChart(dates, sales_vals, profit_vals))
            self.chart_box.setVisible(True)
        else:
            self.chart_box.setVisible(False)

        # ---- Detail grid (everything, same as before) ----
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        cards = [
            ("Today's Sales", rs(stats["today_sales"]), "#2563eb"),
            ("Today's Invoices", stats["today_invoice_count"], "#2563eb"),
        ]
        if show_profit:
            cards.append(("Today's Net Profit", rs(stats["today_net_profit"]),
                           "#16a34a" if stats["today_net_profit"] >= 0 else "#dc2626"))
            cards.append(("Today's Expenses", rs(stats["today_expenses"]), "#f97316"))
        cards.append(("Total Products", stats["total_products"], "#16a34a"))
        if show_profit:
            cards.append(("Inventory Value (cost)", rs(stats["inventory_value"]), "#16a34a"))
        cards += [
            ("Low Stock Items", stats["low_stock_count"], "#f59e0b"),
            ("Expired Batches", stats["expired_count"], "#dc2626"),
            ("Expiring in 30 Days", stats["exp_30"], "#dc2626"),
            ("Expiring in 90 Days", stats["exp_90"], "#f59e0b"),
            ("Expiring in 6 Months", stats["exp_180"], "#eab308"),
            ("Customer Credit Outstanding", rs(stats["customer_credit"]), "#7c3aed"),
        ]

        for i, (title, value, color) in enumerate(cards):
            row, col = divmod(i, 3)
            self.grid.addWidget(StatCard(title, value, color), row, col)

    def _get_trend_data(self, days=14):
        from database.accounting import get_net_profit
        conn = get_connection()
        dates, sales_vals, profit_vals = [], [], []
        for i in range(days - 1, -1, -1):
            d = (date.today() - timedelta(days=i)).isoformat()
            sales = conn.execute(
                "SELECT COALESCE(SUM(total),0) AS t FROM sales WHERE date(created_at)=? AND status='COMPLETED'",
                (d,)
            ).fetchone()["t"]
            dates.append(d)
            sales_vals.append(sales / 100)
            profit_vals.append(get_net_profit(d, d) / 100)
        conn.close()
        return dates, sales_vals, profit_vals

    def _compute_stats(self):
        conn = get_connection()
        today = date.today().isoformat()

        today_sales = conn.execute(
            "SELECT COALESCE(SUM(total),0) AS t FROM sales WHERE date(created_at)=? AND status='COMPLETED'",
            (today,)
        ).fetchone()["t"]

        today_invoice_count = conn.execute(
            "SELECT COUNT(*) AS c FROM sales WHERE date(created_at)=? AND status='COMPLETED'",
            (today,)
        ).fetchone()["c"]

        total_products = conn.execute("SELECT COUNT(*) AS c FROM products WHERE is_active=1").fetchone()["c"]

        inventory_value = conn.execute(
            "SELECT COALESCE(SUM(quantity * purchase_price),0) AS v FROM batches WHERE status='ACTIVE'"
        ).fetchone()["v"]

        # low stock = total quantity across active batches < product's min_stock_level
        low_stock_count = conn.execute("""
            SELECT COUNT(*) AS c FROM (
                SELECT p.id, p.min_stock_level, COALESCE(SUM(b.quantity),0) AS stock
                FROM products p
                LEFT JOIN batches b ON b.product_id = p.id AND b.status='ACTIVE'
                WHERE p.is_active = 1
                GROUP BY p.id
                HAVING stock < p.min_stock_level
            )
        """).fetchone()["c"]

        expired_count = conn.execute(
            "SELECT COUNT(*) AS c FROM batches WHERE expiry_date < ? AND status != 'DAMAGED'", (today,)
        ).fetchone()["c"]

        exp_30 = conn.execute(
            "SELECT COUNT(*) AS c FROM batches WHERE date(expiry_date) BETWEEN ? AND date(?, '+30 days') AND status='ACTIVE'",
            (today, today)
        ).fetchone()["c"]

        exp_90 = conn.execute(
            "SELECT COUNT(*) AS c FROM batches WHERE date(expiry_date) BETWEEN ? AND date(?, '+90 days') AND status='ACTIVE'",
            (today, today)
        ).fetchone()["c"]

        exp_180 = conn.execute(
            "SELECT COUNT(*) AS c FROM batches WHERE date(expiry_date) BETWEEN ? AND date(?, '+180 days') AND status='ACTIVE'",
            (today, today)
        ).fetchone()["c"]

        customer_credit = conn.execute(
            "SELECT COALESCE(SUM(opening_balance),0) AS v FROM customers"
        ).fetchone()["v"]

        conn.close()

        # Pulled from accounting.py so the dashboard and the Accounting
        # page always agree on the same numbers -- one source of truth.
        from database.expenses import get_expenses_total
        from database.accounting import get_net_profit
        today_expenses = get_expenses_total(date_from=today, date_to=today)
        today_net_profit = get_net_profit(today, today)

        return dict(
            today_sales=today_sales, today_invoice_count=today_invoice_count,
            total_products=total_products, inventory_value=inventory_value,
            low_stock_count=low_stock_count, expired_count=expired_count,
            exp_30=exp_30, exp_90=exp_90, exp_180=exp_180,
            customer_credit=customer_credit,
            today_expenses=today_expenses, today_net_profit=today_net_profit,
        )
        conn = get_connection()
        today = date.today().isoformat()

        today_sales = conn.execute(
            "SELECT COALESCE(SUM(total),0) AS t FROM sales WHERE date(created_at)=? AND status='COMPLETED'",
            (today,)
        ).fetchone()["t"]

        today_invoice_count = conn.execute(
            "SELECT COUNT(*) AS c FROM sales WHERE date(created_at)=? AND status='COMPLETED'",
            (today,)
        ).fetchone()["c"]

        total_products = conn.execute("SELECT COUNT(*) AS c FROM products WHERE is_active=1").fetchone()["c"]

        inventory_value = conn.execute(
            "SELECT COALESCE(SUM(quantity * purchase_price),0) AS v FROM batches WHERE status='ACTIVE'"
        ).fetchone()["v"]

        # low stock = total quantity across active batches < product's min_stock_level
        low_stock_count = conn.execute("""
            SELECT COUNT(*) AS c FROM (
                SELECT p.id, p.min_stock_level, COALESCE(SUM(b.quantity),0) AS stock
                FROM products p
                LEFT JOIN batches b ON b.product_id = p.id AND b.status='ACTIVE'
                WHERE p.is_active = 1
                GROUP BY p.id
                HAVING stock < p.min_stock_level
            )
        """).fetchone()["c"]

        expired_count = conn.execute(
            "SELECT COUNT(*) AS c FROM batches WHERE expiry_date < ? AND status != 'DAMAGED'", (today,)
        ).fetchone()["c"]

        exp_30 = conn.execute(
            "SELECT COUNT(*) AS c FROM batches WHERE date(expiry_date) BETWEEN ? AND date(?, '+30 days') AND status='ACTIVE'",
            (today, today)
        ).fetchone()["c"]

        exp_90 = conn.execute(
            "SELECT COUNT(*) AS c FROM batches WHERE date(expiry_date) BETWEEN ? AND date(?, '+90 days') AND status='ACTIVE'",
            (today, today)
        ).fetchone()["c"]

        exp_180 = conn.execute(
            "SELECT COUNT(*) AS c FROM batches WHERE date(expiry_date) BETWEEN ? AND date(?, '+180 days') AND status='ACTIVE'",
            (today, today)
        ).fetchone()["c"]

        customer_credit = conn.execute(
            "SELECT COALESCE(SUM(opening_balance),0) AS v FROM customers"
        ).fetchone()["v"]

        conn.close()

        # Pulled from accounting.py so the dashboard and the Accounting
        # page always agree on the same numbers -- one source of truth.
        from database.expenses import get_expenses_total
        from database.accounting import get_net_profit
        today_expenses = get_expenses_total(date_from=today, date_to=today)
        today_net_profit = get_net_profit(today, today)

        return dict(
            today_sales=today_sales, today_invoice_count=today_invoice_count,
            total_products=total_products, inventory_value=inventory_value,
            low_stock_count=low_stock_count, expired_count=expired_count,
            exp_30=exp_30, exp_90=exp_90, exp_180=exp_180,
            customer_credit=customer_credit,
            today_expenses=today_expenses, today_net_profit=today_net_profit,
        )
