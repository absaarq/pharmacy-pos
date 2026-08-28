"""
ui/expenses_view.py
Record daily overhead expenses and see a running list with a total.
"""
from datetime import date
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox, QLineEdit,
    QPushButton, QLabel, QTableWidget, QTableWidgetItem, QHeaderView,
    QDoubleSpinBox, QDateEdit, QGroupBox, QMessageBox
)
from PySide6.QtCore import QDate
from database.expenses import EXPENSE_CATEGORIES, create_expense, get_expenses, get_expenses_total


class ExpensesView(QWidget):
    def __init__(self, current_user: dict, on_expense_saved=None):
        super().__init__()
        self.current_user = current_user
        self.on_expense_saved = on_expense_saved

        root = QVBoxLayout()
        self.setLayout(root)

        entry_box = QGroupBox("Add Expense")
        form = QFormLayout()

        self.category_combo = QComboBox()
        self.category_combo.addItems(EXPENSE_CATEGORIES)
        form.addRow("Category:", self.category_combo)

        self.description_input = QLineEdit()
        form.addRow("Description:", self.description_input)

        self.amount_input = QDoubleSpinBox()
        self.amount_input.setPrefix("Rs. ")
        self.amount_input.setMaximum(10_000_000)
        form.addRow("Amount:", self.amount_input)

        self.payment_method_combo = QComboBox()
        self.payment_method_combo.addItems(["CASH", "BANK TRANSFER", "CARD"])
        form.addRow("Payment Method:", self.payment_method_combo)

        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDate(QDate.currentDate())
        form.addRow("Date:", self.date_input)

        save_btn = QPushButton("Save Expense")
        save_btn.setStyleSheet("background-color:#16a34a; color:white; font-weight:bold; padding:8px;")
        save_btn.clicked.connect(self.handle_save)
        form.addRow(save_btn)

        entry_box.setLayout(form)
        root.addWidget(entry_box)

        root.addWidget(QLabel("<b>Expenses</b>"))
        self.total_label = QLabel("Total: Rs. 0.00")
        self.total_label.setStyleSheet("font-weight: bold;")
        root.addWidget(self.total_label)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Date", "Category", "Description", "Payment", "Amount"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.table)

        self.refresh()

    def handle_save(self):
        amount_paisa = int(round(self.amount_input.value() * 100))
        if amount_paisa <= 0:
            QMessageBox.warning(self, "Invalid Amount", "Enter an amount greater than zero.")
            return

        create_expense(
            category=self.category_combo.currentText(),
            description=self.description_input.text().strip(),
            amount_paisa=amount_paisa,
            payment_method=self.payment_method_combo.currentText(),
            expense_date=self.date_input.date().toString("yyyy-MM-dd"),
            created_by=self.current_user["id"],
        )
        self.description_input.clear()
        self.amount_input.setValue(0)
        self.refresh()
        if self.on_expense_saved:
            self.on_expense_saved()

    def refresh(self):
        expenses = get_expenses()
        self.table.setRowCount(len(expenses))
        for r, e in enumerate(expenses):
            self.table.setItem(r, 0, QTableWidgetItem(e["expense_date"]))
            self.table.setItem(r, 1, QTableWidgetItem(e["category"]))
            self.table.setItem(r, 2, QTableWidgetItem(e["description"] or "-"))
            self.table.setItem(r, 3, QTableWidgetItem(e["payment_method"]))
            self.table.setItem(r, 4, QTableWidgetItem(f"Rs. {e['amount']/100:,.2f}"))

        total = get_expenses_total()
        self.total_label.setText(f"Total (all time): Rs. {total/100:,.2f}")
