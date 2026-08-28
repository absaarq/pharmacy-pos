"""
ui/purchase_entry_view.py
Record a purchase from a supplier: pick the supplier, add one row per
product/batch received, then Save Purchase -- this creates the batch(es)
in inventory (or tops up existing ones) and updates what's owed to the
supplier, all in one atomic transaction.
"""
from datetime import date
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox, QLineEdit,
    QPushButton, QLabel, QTableWidget, QTableWidgetItem, QHeaderView,
    QSpinBox, QDoubleSpinBox, QDateEdit, QMessageBox, QGroupBox
)
from PySide6.QtCore import QDate
from database.purchases import (
    get_suppliers, get_products_for_dropdown, record_purchase, get_recent_purchases
)


class PurchaseEntryView(QWidget):
    def __init__(self, current_user: dict, on_purchase_saved=None):
        super().__init__()
        self.current_user = current_user
        self.on_purchase_saved = on_purchase_saved
        self.items = []  # pending line items for this purchase

        root = QVBoxLayout()
        self.setLayout(root)

        # ---- Supplier + invoice number ----
        top_box = QGroupBox("Purchase Details")
        top_form = QFormLayout()
        self.supplier_combo = QComboBox()
        self._reload_suppliers()
        top_form.addRow("Supplier:", self.supplier_combo)

        self.invoice_number_input = QLineEdit()
        self.invoice_number_input.setPlaceholderText("Supplier's invoice number (optional)")
        top_form.addRow("Supplier Invoice #:", self.invoice_number_input)
        top_box.setLayout(top_form)
        root.addWidget(top_box)

        # ---- Add item row ----
        item_box = QGroupBox("Add Item")
        item_form = QFormLayout()

        self.product_combo = QComboBox()
        self._reload_products()
        item_form.addRow("Product:", self.product_combo)

        self.batch_number_input = QLineEdit()
        item_form.addRow("Batch Number:", self.batch_number_input)

        self.expiry_date_input = QDateEdit()
        self.expiry_date_input.setCalendarPopup(True)
        self.expiry_date_input.setDate(QDate.currentDate().addYears(2))
        item_form.addRow("Expiry Date:", self.expiry_date_input)

        self.mfg_date_input = QDateEdit()
        self.mfg_date_input.setCalendarPopup(True)
        self.mfg_date_input.setDate(QDate.currentDate())
        item_form.addRow("Manufacturing Date:", self.mfg_date_input)

        qty_row = QHBoxLayout()
        self.quantity_input = QSpinBox()
        self.quantity_input.setRange(1, 1_000_000)
        self.bonus_input = QSpinBox()
        self.bonus_input.setRange(0, 1_000_000)
        qty_row.addWidget(QLabel("Qty:"))
        qty_row.addWidget(self.quantity_input)
        qty_row.addWidget(QLabel("Bonus Qty:"))
        qty_row.addWidget(self.bonus_input)
        item_form.addRow(qty_row)

        self.purchase_price_input = QDoubleSpinBox()
        self.purchase_price_input.setPrefix("Rs. ")
        self.purchase_price_input.setMaximum(1_000_000)
        item_form.addRow("Purchase Price (per unit):", self.purchase_price_input)

        self.item_discount_input = QDoubleSpinBox()
        self.item_discount_input.setPrefix("Rs. ")
        self.item_discount_input.setMaximum(1_000_000)
        item_form.addRow("Discount (this item):", self.item_discount_input)

        add_item_btn = QPushButton("Add Item to Purchase")
        add_item_btn.clicked.connect(self.handle_add_item)
        item_form.addRow(add_item_btn)

        item_box.setLayout(item_form)
        root.addWidget(item_box)

        # ---- Items table ----
        root.addWidget(QLabel("<b>Items in this Purchase</b>"))
        self.items_table = QTableWidget()
        self.items_table.setColumnCount(7)
        self.items_table.setHorizontalHeaderLabels(
            ["Product", "Batch #", "Expiry", "Qty", "Bonus", "Unit Price", "Line Total"])
        self.items_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.items_table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.items_table)

        # ---- Payment + save ----
        bottom_box = QGroupBox("Payment")
        bottom_form = QFormLayout()
        self.total_label = QLabel("Total: Rs. 0.00")
        self.total_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        bottom_form.addRow(self.total_label)

        self.paid_amount_input = QDoubleSpinBox()
        self.paid_amount_input.setPrefix("Rs. ")
        self.paid_amount_input.setMaximum(100_000_000)
        bottom_form.addRow("Paid Now:", self.paid_amount_input)

        save_btn = QPushButton("Save Purchase")
        save_btn.setStyleSheet("background-color:#16a34a; color:white; font-weight:bold; padding:8px;")
        save_btn.clicked.connect(self.handle_save_purchase)
        bottom_form.addRow(save_btn)

        bottom_box.setLayout(bottom_form)
        root.addWidget(bottom_box)

        # ---- Recent purchases ----
        root.addWidget(QLabel("<b>Recent Purchases</b>"))
        self.recent_table = QTableWidget()
        self.recent_table.setColumnCount(5)
        self.recent_table.setHorizontalHeaderLabels(["Date", "Supplier", "Invoice #", "Total", "Paid"])
        self.recent_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.recent_table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.recent_table)

        self.refresh_recent()

    def _reload_suppliers(self):
        self.supplier_combo.clear()
        for s in get_suppliers():
            self.supplier_combo.addItem(s["name"], userData=s["id"])

    def _reload_products(self):
        self.product_combo.clear()
        for p in get_products_for_dropdown():
            self.product_combo.addItem(p["name"], userData=p["id"])

    def handle_add_item(self):
        if self.product_combo.count() == 0:
            QMessageBox.warning(self, "No Products", "Add a product in Product Management first.")
            return
        if not self.batch_number_input.text().strip():
            QMessageBox.warning(self, "Missing Batch Number", "Batch number is required.")
            return

        item = {
            "product_id": self.product_combo.currentData(),
            "product_name": self.product_combo.currentText(),
            "batch_number": self.batch_number_input.text().strip(),
            "manufacturing_date": self.mfg_date_input.date().toString("yyyy-MM-dd"),
            "expiry_date": self.expiry_date_input.date().toString("yyyy-MM-dd"),
            "quantity": self.quantity_input.value(),
            "bonus_quantity": self.bonus_input.value(),
            "purchase_price": int(round(self.purchase_price_input.value() * 100)),
            "discount": int(round(self.item_discount_input.value() * 100)),
        }
        self.items.append(item)
        self.refresh_items_table()

        # reset the item-entry fields for the next row
        self.batch_number_input.clear()
        self.quantity_input.setValue(1)
        self.bonus_input.setValue(0)
        self.purchase_price_input.setValue(0)
        self.item_discount_input.setValue(0)

    def refresh_items_table(self):
        self.items_table.setRowCount(len(self.items))
        total = 0
        for r, item in enumerate(self.items):
            line_total = (item["quantity"] * item["purchase_price"]) - item["discount"]
            total += line_total
            values = [
                item["product_name"], item["batch_number"], item["expiry_date"],
                str(item["quantity"]), str(item["bonus_quantity"]),
                f"Rs. {item['purchase_price']/100:.2f}", f"Rs. {line_total/100:.2f}",
            ]
            for c, val in enumerate(values):
                self.items_table.setItem(r, c, QTableWidgetItem(val))
        self.total_label.setText(f"Total: Rs. {total/100:,.2f}")
        return total

    def handle_save_purchase(self):
        if not self.items:
            QMessageBox.information(self, "No Items", "Add at least one item before saving.")
            return
        if self.supplier_combo.count() == 0:
            QMessageBox.warning(self, "No Supplier", "Add a supplier first (Suppliers page).")
            return

        supplier_id = self.supplier_combo.currentData()
        invoice_number = self.invoice_number_input.text().strip() or None
        paid_amount_paisa = int(round(self.paid_amount_input.value() * 100))

        try:
            purchase_id = record_purchase(
                supplier_id=supplier_id,
                supplier_invoice_number=invoice_number,
                items=self.items,
                paid_amount_paisa=paid_amount_paisa,
                created_by=self.current_user["id"],
            )
        except ValueError as e:
            QMessageBox.critical(self, "Purchase Failed", str(e))
            return

        QMessageBox.information(self, "Purchase Saved", f"Purchase #{purchase_id} saved. Stock has been updated.")
        self.items = []
        self.refresh_items_table()
        self.invoice_number_input.clear()
        self.paid_amount_input.setValue(0)
        self.refresh_recent()
        if self.on_purchase_saved:
            self.on_purchase_saved()

    def refresh_recent(self):
        rows = get_recent_purchases(limit=20)
        self.recent_table.setRowCount(len(rows))
        for r, p in enumerate(rows):
            self.recent_table.setItem(r, 0, QTableWidgetItem(p["purchase_date"]))
            self.recent_table.setItem(r, 1, QTableWidgetItem(p["supplier_name"]))
            self.recent_table.setItem(r, 2, QTableWidgetItem(p["supplier_invoice_number"] or "-"))
            self.recent_table.setItem(r, 3, QTableWidgetItem(f"Rs. {p['total']/100:,.2f}"))
            self.recent_table.setItem(r, 4, QTableWidgetItem(f"Rs. {p['paid_amount']/100:,.2f}"))

    def refresh(self):
        """Called when navigating to this page -- keep dropdowns current."""
        self._reload_suppliers()
        self._reload_products()
        self.refresh_recent()
