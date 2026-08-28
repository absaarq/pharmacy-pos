"""
ui/customers_view.py
Mirror of the Suppliers screen, but for customer credit (Udhaar):
list customers with what they owe, add a new customer, view their
ledger, and record a payment from them.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QHeaderView, QPushButton, QLabel, QLineEdit, QDialog, QFormLayout,
    QDoubleSpinBox, QMessageBox, QDialogButtonBox
)
from database.customers import (
    get_customers, create_customer, get_customer_balance,
    get_customer_ledger, record_customer_payment
)


class AddCustomerDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Customer")
        layout = QFormLayout()

        self.name_input = QLineEdit()
        self.phone_input = QLineEdit()
        self.address_input = QLineEdit()
        self.opening_balance_input = QDoubleSpinBox()
        self.opening_balance_input.setPrefix("Rs. ")
        self.opening_balance_input.setMaximum(100_000_000)

        layout.addRow("Name*:", self.name_input)
        layout.addRow("Phone:", self.phone_input)
        layout.addRow("Address:", self.address_input)
        layout.addRow("Opening Credit Owed:", self.opening_balance_input)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
        self.setLayout(layout)


class RecordCustomerPaymentDialog(QDialog):
    def __init__(self, customer_name, current_owed_paisa, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Record Payment - {customer_name}")
        layout = QFormLayout()

        layout.addRow(QLabel(f"Currently owes: Rs. {current_owed_paisa/100:,.2f}"))

        self.amount_input = QDoubleSpinBox()
        self.amount_input.setPrefix("Rs. ")
        self.amount_input.setMaximum(100_000_000)
        layout.addRow("Payment Amount:", self.amount_input)

        self.note_input = QLineEdit()
        layout.addRow("Note:", self.note_input)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
        self.setLayout(layout)


class CustomersView(QWidget):
    def __init__(self, current_user: dict):
        super().__init__()
        self.current_user = current_user

        layout = QVBoxLayout()
        header = QHBoxLayout()
        header.addWidget(QLabel("<b>Customers</b>"))
        header.addStretch()
        add_btn = QPushButton("+ Add Customer")
        add_btn.clicked.connect(self.handle_add_customer)
        header.addWidget(add_btn)
        layout.addLayout(header)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Name", "Phone", "Address", "Owes", ""])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table)

        layout.addWidget(QLabel("<b>Ledger</b> (click View Ledger on a customer above)"))
        self.ledger_table = QTableWidget()
        self.ledger_table.setColumnCount(4)
        self.ledger_table.setHorizontalHeaderLabels(["Date", "Type", "Reference", "Amount"])
        self.ledger_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.ledger_table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.ledger_table)

        self.setLayout(layout)
        self.refresh()

    def refresh(self):
        customers = get_customers()
        self.table.setRowCount(len(customers))
        for r, c in enumerate(customers):
            owed = get_customer_balance(c["id"])
            self.table.setItem(r, 0, QTableWidgetItem(c["name"]))
            self.table.setItem(r, 1, QTableWidgetItem(c["phone"] or "-"))
            self.table.setItem(r, 2, QTableWidgetItem(c["address"] or "-"))
            self.table.setItem(r, 3, QTableWidgetItem(f"Rs. {owed/100:,.2f}"))

            btn_widget = QWidget()
            btn_layout = QHBoxLayout()
            btn_layout.setContentsMargins(0, 0, 0, 0)
            view_btn = QPushButton("View Ledger")
            view_btn.clicked.connect(lambda checked=False, cid=c["id"]: self.show_ledger(cid))
            pay_btn = QPushButton("Record Payment")
            pay_btn.clicked.connect(lambda checked=False, cid=c["id"], name=c["name"]: self.handle_payment(cid, name))
            btn_layout.addWidget(view_btn)
            btn_layout.addWidget(pay_btn)
            btn_widget.setLayout(btn_layout)
            self.table.setCellWidget(r, 4, btn_widget)

    def show_ledger(self, customer_id):
        ledger = get_customer_ledger(customer_id)
        self.ledger_table.setRowCount(len(ledger))
        for r, entry in enumerate(ledger):
            amount = entry["debit"] if entry["type"] == "SALE" else entry["credit"]
            sign = "+" if entry["type"] == "SALE" else "-"
            self.ledger_table.setItem(r, 0, QTableWidgetItem(entry["date"]))
            self.ledger_table.setItem(r, 1, QTableWidgetItem(entry["type"]))
            self.ledger_table.setItem(r, 2, QTableWidgetItem(entry["reference"]))
            self.ledger_table.setItem(r, 3, QTableWidgetItem(f"{sign} Rs. {amount/100:,.2f}"))

    def handle_add_customer(self):
        dlg = AddCustomerDialog(self)
        if dlg.exec() == QDialog.Accepted:
            name = dlg.name_input.text().strip()
            if not name:
                QMessageBox.warning(self, "Missing Name", "Customer name is required.")
                return
            create_customer(
                name=name,
                phone=dlg.phone_input.text().strip(),
                address=dlg.address_input.text().strip(),
                opening_balance_paisa=int(round(dlg.opening_balance_input.value() * 100)),
            )
            self.refresh()

    def handle_payment(self, customer_id, customer_name):
        owed = get_customer_balance(customer_id)
        dlg = RecordCustomerPaymentDialog(customer_name, owed, self)
        if dlg.exec() == QDialog.Accepted:
            amount_paisa = int(round(dlg.amount_input.value() * 100))
            if amount_paisa <= 0:
                QMessageBox.warning(self, "Invalid Amount", "Enter a payment amount greater than zero.")
                return
            record_customer_payment(customer_id, amount_paisa, dlg.note_input.text().strip(), self.current_user["id"])
            self.refresh()
            self.show_ledger(customer_id)
