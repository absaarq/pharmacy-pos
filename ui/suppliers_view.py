"""
ui/suppliers_view.py
List suppliers with what's owed to each, add a new supplier, and view
a supplier's full ledger (purchases + payments) with the ability to
record a payment against them.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QHeaderView, QPushButton, QLabel, QLineEdit, QDialog, QFormLayout,
    QDoubleSpinBox, QMessageBox, QDialogButtonBox
)
from PySide6.QtCore import Qt
from database.purchases import (
    get_suppliers, create_supplier, get_supplier_payable,
    get_supplier_ledger, record_supplier_payment
)


class AddSupplierDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Supplier")
        layout = QFormLayout()

        self.name_input = QLineEdit()
        self.company_input = QLineEdit()
        self.phone_input = QLineEdit()
        self.address_input = QLineEdit()
        self.opening_balance_input = QDoubleSpinBox()
        self.opening_balance_input.setPrefix("Rs. ")
        self.opening_balance_input.setMaximum(100_000_000)

        layout.addRow("Name*:", self.name_input)
        layout.addRow("Company:", self.company_input)
        layout.addRow("Phone:", self.phone_input)
        layout.addRow("Address:", self.address_input)
        layout.addRow("Opening Payable:", self.opening_balance_input)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
        self.setLayout(layout)


class RecordPaymentDialog(QDialog):
    def __init__(self, supplier_name, current_payable_paisa, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Record Payment - {supplier_name}")
        layout = QFormLayout()

        layout.addRow(QLabel(f"Currently owed: Rs. {current_payable_paisa/100:,.2f}"))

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


class SuppliersView(QWidget):
    def __init__(self, current_user: dict):
        super().__init__()
        self.current_user = current_user
        self.suppliers = []

        layout = QVBoxLayout()
        header = QHBoxLayout()
        header.addWidget(QLabel("<b>Suppliers</b>"))
        header.addStretch()
        add_btn = QPushButton("+ Add Supplier")
        add_btn.clicked.connect(self.handle_add_supplier)
        header.addWidget(add_btn)
        layout.addLayout(header)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Name", "Company", "Phone", "Payable", ""])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table)

        layout.addWidget(QLabel("<b>Ledger</b> (select a supplier above, or click View Ledger)"))
        self.ledger_table = QTableWidget()
        self.ledger_table.setColumnCount(4)
        self.ledger_table.setHorizontalHeaderLabels(["Date", "Type", "Reference", "Amount"])
        self.ledger_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.ledger_table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.ledger_table)

        self.setLayout(layout)
        self.refresh()

    def refresh(self):
        self.suppliers = get_suppliers()
        self.table.setRowCount(len(self.suppliers))
        for r, s in enumerate(self.suppliers):
            payable = get_supplier_payable(s["id"])
            self.table.setItem(r, 0, QTableWidgetItem(s["name"]))
            self.table.setItem(r, 1, QTableWidgetItem(s["company"] or "-"))
            self.table.setItem(r, 2, QTableWidgetItem(s["phone"] or "-"))
            self.table.setItem(r, 3, QTableWidgetItem(f"Rs. {payable/100:,.2f}"))

            btn_widget = QWidget()
            btn_layout = QHBoxLayout()
            btn_layout.setContentsMargins(0, 0, 0, 0)
            view_btn = QPushButton("View Ledger")
            view_btn.clicked.connect(lambda checked=False, sid=s["id"]: self.show_ledger(sid))
            pay_btn = QPushButton("Record Payment")
            pay_btn.clicked.connect(lambda checked=False, sid=s["id"], name=s["name"]: self.handle_payment(sid, name))
            btn_layout.addWidget(view_btn)
            btn_layout.addWidget(pay_btn)
            btn_widget.setLayout(btn_layout)
            self.table.setCellWidget(r, 4, btn_widget)

    def show_ledger(self, supplier_id):
        ledger = get_supplier_ledger(supplier_id)
        self.ledger_table.setRowCount(len(ledger))
        for r, entry in enumerate(ledger):
            amount = entry["debit"] if entry["type"] == "PURCHASE" else entry["credit"]
            sign = "+" if entry["type"] == "PURCHASE" else "-"
            self.ledger_table.setItem(r, 0, QTableWidgetItem(entry["date"]))
            self.ledger_table.setItem(r, 1, QTableWidgetItem(entry["type"]))
            self.ledger_table.setItem(r, 2, QTableWidgetItem(entry["reference"]))
            self.ledger_table.setItem(r, 3, QTableWidgetItem(f"{sign} Rs. {amount/100:,.2f}"))

    def handle_add_supplier(self):
        dlg = AddSupplierDialog(self)
        if dlg.exec() == QDialog.Accepted:
            name = dlg.name_input.text().strip()
            if not name:
                QMessageBox.warning(self, "Missing Name", "Supplier name is required.")
                return
            create_supplier(
                name=name,
                company=dlg.company_input.text().strip(),
                phone=dlg.phone_input.text().strip(),
                address=dlg.address_input.text().strip(),
                opening_balance_paisa=int(round(dlg.opening_balance_input.value() * 100)),
            )
            self.refresh()

    def handle_payment(self, supplier_id, supplier_name):
        payable = get_supplier_payable(supplier_id)
        dlg = RecordPaymentDialog(supplier_name, payable, self)
        if dlg.exec() == QDialog.Accepted:
            amount_paisa = int(round(dlg.amount_input.value() * 100))
            if amount_paisa <= 0:
                QMessageBox.warning(self, "Invalid Amount", "Enter a payment amount greater than zero.")
                return
            record_supplier_payment(supplier_id, amount_paisa, dlg.note_input.text().strip(), self.current_user["id"])
            self.refresh()
            self.show_ledger(supplier_id)
