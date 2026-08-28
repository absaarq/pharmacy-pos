"""
ui/purchase_return_view.py
Pick a supplier, pick one of their past purchases, see each line item
with how much is still returnable, choose quantities and a reason,
and process the return -- stock goes back down and what we owe that
supplier goes down too.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QSpinBox, QLineEdit,
    QMessageBox, QGroupBox, QFormLayout
)
from database.purchases import get_suppliers
from database.purchase_returns import (
    find_purchases_by_supplier, get_purchase_items_with_returns,
    process_purchase_return, get_recent_purchase_returns
)


class PurchaseReturnView(QWidget):
    def __init__(self, current_user: dict, on_return_processed=None):
        super().__init__()
        self.current_user = current_user
        self.on_return_processed = on_return_processed
        self.current_purchase_id = None
        self.current_supplier_id = None
        self.current_items = []
        self.qty_inputs = {}

        root = QVBoxLayout()
        self.setLayout(root)

        selector_row = QHBoxLayout()
        selector_row.addWidget(QLabel("Supplier:"))
        self.supplier_combo = QComboBox()
        self.supplier_combo.currentIndexChanged.connect(self.handle_supplier_changed)
        selector_row.addWidget(self.supplier_combo)

        selector_row.addWidget(QLabel("Purchase:"))
        self.purchase_combo = QComboBox()
        self.purchase_combo.currentIndexChanged.connect(self.handle_purchase_changed)
        selector_row.addWidget(self.purchase_combo)
        root.addLayout(selector_row)

        self.items_table = QTableWidget()
        self.items_table.setColumnCount(6)
        self.items_table.setHorizontalHeaderLabels(
            ["Product", "Batch", "Purchased Qty", "Already Returned", "Unit Price", "Return Qty"])
        self.items_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.items_table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.items_table)

        details_box = QGroupBox("Return Details")
        form = QFormLayout()
        self.reason_input = QLineEdit()
        self.reason_input.setPlaceholderText("e.g. Damaged on arrival, wrong item shipped...")
        form.addRow("Reason:", self.reason_input)
        details_box.setLayout(form)
        root.addWidget(details_box)

        process_btn = QPushButton("Process Purchase Return")
        process_btn.setStyleSheet("background-color:#dc2626; color:white; font-weight:bold; padding:10px;")
        process_btn.clicked.connect(self.handle_process_return)
        root.addWidget(process_btn)

        root.addWidget(QLabel("<b>Recent Purchase Returns</b>"))
        self.recent_table = QTableWidget()
        self.recent_table.setColumnCount(4)
        self.recent_table.setHorizontalHeaderLabels(["Date", "Supplier", "Reason", "Refund Amount"])
        self.recent_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.recent_table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.recent_table)

        self._reload_suppliers()
        self.refresh_recent()

    def _reload_suppliers(self):
        self.supplier_combo.blockSignals(True)
        self.supplier_combo.clear()
        for s in get_suppliers():
            self.supplier_combo.addItem(s["name"], userData=s["id"])
        self.supplier_combo.blockSignals(False)
        if self.supplier_combo.count() > 0:
            self.handle_supplier_changed()

    def handle_supplier_changed(self):
        supplier_id = self.supplier_combo.currentData()
        self.current_supplier_id = supplier_id
        self.purchase_combo.blockSignals(True)
        self.purchase_combo.clear()
        if supplier_id is not None:
            for p in find_purchases_by_supplier(supplier_id):
                label = f"{p['purchase_date']} - {p['supplier_invoice_number'] or ('#' + str(p['id']))} - Rs.{p['total']/100:,.2f}"
                self.purchase_combo.addItem(label, userData=p["id"])
        self.purchase_combo.blockSignals(False)
        self.handle_purchase_changed()

    def handle_purchase_changed(self):
        purchase_id = self.purchase_combo.currentData()
        self.current_purchase_id = purchase_id
        self.qty_inputs = {}

        if purchase_id is None:
            self.items_table.setRowCount(0)
            self.current_items = []
            return

        self.current_items = get_purchase_items_with_returns(purchase_id)
        self.items_table.setRowCount(len(self.current_items))
        for r, item in enumerate(self.current_items):
            self.items_table.setItem(r, 0, QTableWidgetItem(item["product_name"]))
            self.items_table.setItem(r, 1, QTableWidgetItem(item["batch_number"]))
            self.items_table.setItem(r, 2, QTableWidgetItem(str(item["quantity_purchased"])))
            self.items_table.setItem(r, 3, QTableWidgetItem(str(item["quantity_returned"])))
            self.items_table.setItem(r, 4, QTableWidgetItem(f"Rs. {item['purchase_price']/100:.2f}"))

            spin = QSpinBox()
            spin.setRange(0, max(item["max_returnable"], 0))
            spin.setEnabled(item["max_returnable"] > 0)
            self.items_table.setCellWidget(r, 5, spin)
            self.qty_inputs[item["purchase_item_id"]] = spin

    def handle_process_return(self):
        if self.current_purchase_id is None:
            QMessageBox.information(self, "No Purchase Selected", "Select a supplier and purchase first.")
            return

        items_to_return = []
        for item in self.current_items:
            spin = self.qty_inputs[item["purchase_item_id"]]
            qty = spin.value()
            if qty > 0:
                items_to_return.append({
                    "purchase_item_id": item["purchase_item_id"],
                    "product_id": item["product_id"],
                    "batch_id": item["batch_id"],
                    "quantity": qty,
                    "purchase_price": item["purchase_price"],
                })

        if not items_to_return:
            QMessageBox.information(self, "Nothing Selected", "Set a return quantity for at least one item.")
            return

        reason = self.reason_input.text().strip()
        if not reason:
            QMessageBox.warning(self, "Reason Required", "Please enter a reason for the return.")
            return

        try:
            return_id = process_purchase_return(
                self.current_purchase_id, self.current_supplier_id,
                items_to_return, reason, self.current_user["id"]
            )
        except ValueError as e:
            QMessageBox.critical(self, "Return Failed", str(e))
            return

        QMessageBox.information(self, "Return Processed", f"Purchase return #{return_id} saved.")
        self.reason_input.clear()
        self.handle_purchase_changed()  # refresh returnable quantities
        self.refresh_recent()
        if self.on_return_processed:
            self.on_return_processed()

    def refresh_recent(self):
        rows = get_recent_purchase_returns(limit=20)
        self.recent_table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            self.recent_table.setItem(r, 0, QTableWidgetItem(row["created_at"]))
            self.recent_table.setItem(r, 1, QTableWidgetItem(row["supplier_name"]))
            self.recent_table.setItem(r, 2, QTableWidgetItem(row["reason"] or "-"))
            self.recent_table.setItem(r, 3, QTableWidgetItem(f"Rs. {row['refund_amount']/100:,.2f}"))

    def refresh(self):
        self._reload_suppliers()
        self.refresh_recent()
