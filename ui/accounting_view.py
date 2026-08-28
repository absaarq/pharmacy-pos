"""
ui/accounting_view.py
Shows exactly what moved the cash drawer today (auto-calculated from
real transactions), lets the user enter what they actually counted,
and saves the closing -- flagging any variance so discrepancies get
caught the same day instead of weeks later.
"""
from datetime import date
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QDateEdit,
    QDoubleSpinBox, QLineEdit, QGroupBox, QFormLayout, QMessageBox,
    QTableWidget, QTableWidgetItem, QHeaderView
)
from PySide6.QtCore import QDate
from database.accounting import (
    get_daily_cash_summary, save_cash_closing, get_cash_closing_history,
    get_net_profit
)


def rs(paisa: int) -> str:
    return f"Rs. {paisa/100:,.2f}"


class AccountingView(QWidget):
    def __init__(self, current_user: dict):
        super().__init__()
        self.current_user = current_user
        self._computed_closing = 0
        self._opening_cash = 0

        root = QVBoxLayout()
        self.setLayout(root)

        date_row = QHBoxLayout()
        date_row.addWidget(QLabel("Date:"))
        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDate(QDate.currentDate())
        self.date_input.dateChanged.connect(self.refresh_summary)
        date_row.addWidget(self.date_input)
        date_row.addStretch()
        root.addLayout(date_row)

        summary_box = QGroupBox("Daily Cash Summary")
        self.summary_form = QFormLayout()
        self.summary_labels = {}
        for key, label in [
            ("opening_cash", "Opening Cash"),
            ("cash_sales", "+ Cash Sales"),
            ("customer_payments", "+ Customer Payments Received"),
            ("supplier_payments", "\u2212 Supplier Payments Made"),
            ("cash_expenses", "\u2212 Cash Expenses"),
            ("cash_refunds", "\u2212 Cash Refunds"),
            ("computed_closing_cash", "= Computed Closing Cash"),
        ]:
            lbl = QLabel("Rs. 0.00")
            if key == "computed_closing_cash":
                lbl.setStyleSheet("font-weight: bold; font-size: 14px;")
            self.summary_labels[key] = lbl
            self.summary_form.addRow(label + ":", lbl)

        self.card_sales_label = QLabel("Rs. 0.00")
        self.online_sales_label = QLabel("Rs. 0.00")
        self.credit_sales_label = QLabel("Rs. 0.00")
        self.summary_form.addRow("(Card Sales, not cash):", self.card_sales_label)
        self.summary_form.addRow("(Online/Mobile Sales, not cash):", self.online_sales_label)
        self.summary_form.addRow("(Credit Sales, not yet collected):", self.credit_sales_label)

        summary_box.setLayout(self.summary_form)
        root.addWidget(summary_box)

        closing_box = QGroupBox("Record Closing")
        closing_form = QFormLayout()
        self.actual_cash_input = QDoubleSpinBox()
        self.actual_cash_input.setPrefix("Rs. ")
        self.actual_cash_input.setMaximum(100_000_000)
        self.actual_cash_input.valueChanged.connect(self.update_variance)
        closing_form.addRow("Actual Cash Counted:", self.actual_cash_input)

        self.variance_label = QLabel("")
        closing_form.addRow("Variance:", self.variance_label)

        self.notes_input = QLineEdit()
        closing_form.addRow("Notes:", self.notes_input)

        save_btn = QPushButton("Save Closing")
        save_btn.setStyleSheet("background-color:#16a34a; color:white; font-weight:bold; padding:8px;")
        save_btn.clicked.connect(self.handle_save_closing)
        closing_form.addRow(save_btn)

        closing_box.setLayout(closing_form)
        root.addWidget(closing_box)

        profit_box = QGroupBox("Profit (this date)")
        profit_form = QFormLayout()
        self.profit_label = QLabel("Rs. 0.00")
        self.profit_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        profit_form.addRow("Net Profit:", self.profit_label)
        profit_box.setLayout(profit_form)
        root.addWidget(profit_box)

        root.addWidget(QLabel("<b>Closing History</b>"))
        self.history_table = QTableWidget()
        self.history_table.setColumnCount(5)
        self.history_table.setHorizontalHeaderLabels(
            ["Date", "Opening", "Computed", "Actual", "Variance"])
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.history_table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.history_table)

        self.refresh_summary()
        self.refresh_history()

    def _selected_date_str(self):
        return self.date_input.date().toString("yyyy-MM-dd")

    def refresh_summary(self):
        date_str = self._selected_date_str()
        s = get_daily_cash_summary(date_str)

        for key in self.summary_labels:
            self.summary_labels[key].setText(rs(s[key]))
        self.card_sales_label.setText(rs(s["card_sales"]))
        self.online_sales_label.setText(rs(s["online_sales"]))
        self.credit_sales_label.setText(rs(s["credit_sales"]))

        self._computed_closing = s["computed_closing_cash"]
        self._opening_cash = s["opening_cash"]

        self.actual_cash_input.blockSignals(True)
        self.actual_cash_input.setValue(s["computed_closing_cash"] / 100)
        self.actual_cash_input.blockSignals(False)

        net_profit = get_net_profit(date_str, date_str)
        self.profit_label.setText(rs(net_profit))
        self.profit_label.setStyleSheet(
            "font-weight: bold; font-size: 14px; color: " + ("#16a34a" if net_profit >= 0 else "#dc2626")
        )

        self.update_variance()

    def update_variance(self):
        actual = int(round(self.actual_cash_input.value() * 100))
        variance = actual - self._computed_closing
        self.variance_label.setText(rs(variance))
        self.variance_label.setStyleSheet("color: " + ("#16a34a" if variance == 0 else "#dc2626"))

    def handle_save_closing(self):
        date_str = self._selected_date_str()
        actual = int(round(self.actual_cash_input.value() * 100))
        save_cash_closing(
            date_str, self._opening_cash, self._computed_closing, actual,
            self.notes_input.text().strip(), self.current_user["id"]
        )
        QMessageBox.information(self, "Closing Saved", f"Cash closing for {date_str} saved.")
        self.notes_input.clear()
        self.refresh_history()

    def refresh_history(self):
        history = get_cash_closing_history()
        self.history_table.setRowCount(len(history))
        for r, h in enumerate(history):
            variance = h["actual_closing_cash"] - h["computed_closing_cash"]
            self.history_table.setItem(r, 0, QTableWidgetItem(h["closing_date"]))
            self.history_table.setItem(r, 1, QTableWidgetItem(rs(h["opening_cash"])))
            self.history_table.setItem(r, 2, QTableWidgetItem(rs(h["computed_closing_cash"])))
            self.history_table.setItem(r, 3, QTableWidgetItem(rs(h["actual_closing_cash"])))
            self.history_table.setItem(r, 4, QTableWidgetItem(rs(variance)))

    def refresh(self):
        self.refresh_summary()
        self.refresh_history()
