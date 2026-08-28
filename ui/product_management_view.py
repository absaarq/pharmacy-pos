"""
ui/product_management_view.py
Where you actually create a new medicine record (barcode, generic
name, category, company, pricing, min stock level). Once a product
exists here, you receive its first batch through the Purchases page --
that's what puts real, sellable stock behind it.

Also where you deactivate old/discontinued products and, if you want
a completely clean start, wipe all demo data in one confirmed action.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLineEdit, QComboBox,
    QPushButton, QLabel, QTableWidget, QTableWidgetItem, QHeaderView,
    QDoubleSpinBox, QSpinBox, QCheckBox, QMessageBox, QGroupBox, QInputDialog
)
from database.products import (
    create_product, deactivate_product, reactivate_product,
    get_all_products_full, wipe_demo_data
)
from database.db import get_connection


class ProductManagementView(QWidget):
    def __init__(self, current_user: dict, on_product_changed=None):
        super().__init__()
        self.current_user = current_user
        self.on_product_changed = on_product_changed
        self.products = []

        root = QVBoxLayout()
        self.setLayout(root)

        form_box = QGroupBox("Add New Product")
        form = QFormLayout()

        self.name_input = QLineEdit()
        form.addRow("Product Name*:", self.name_input)

        self.generic_input = QLineEdit()
        form.addRow("Generic Name:", self.generic_input)

        self.category_combo = QComboBox()
        self.category_combo.setEditable(True)
        form.addRow("Category:", self.category_combo)

        self.company_combo = QComboBox()
        self.company_combo.setEditable(True)
        form.addRow("Company/Brand:", self.company_combo)

        self.dosage_form_input = QLineEdit()
        self.dosage_form_input.setPlaceholderText("Tablet, Syrup, Injection, Capsule...")
        form.addRow("Dosage Form:", self.dosage_form_input)

        self.strength_input = QLineEdit()
        self.strength_input.setPlaceholderText("e.g. 500mg")
        form.addRow("Strength:", self.strength_input)

        self.pack_size_input = QLineEdit()
        form.addRow("Pack Size:", self.pack_size_input)

        self.barcode_input = QLineEdit()
        self.barcode_input.setPlaceholderText("Scan or type barcode -- leave blank if none")
        form.addRow("Barcode:", self.barcode_input)

        self.sku_input = QLineEdit()
        form.addRow("SKU:", self.sku_input)

        self.retail_price_input = QDoubleSpinBox()
        self.retail_price_input.setPrefix("Rs. ")
        self.retail_price_input.setMaximum(1_000_000)
        form.addRow("Retail Price:", self.retail_price_input)

        self.wholesale_price_input = QDoubleSpinBox()
        self.wholesale_price_input.setPrefix("Rs. ")
        self.wholesale_price_input.setMaximum(1_000_000)
        form.addRow("Wholesale Price:", self.wholesale_price_input)

        self.min_stock_input = QSpinBox()
        self.min_stock_input.setRange(0, 1_000_000)
        self.min_stock_input.setValue(10)
        form.addRow("Minimum Stock Level (for low-stock alerts):", self.min_stock_input)

        self.shelf_input = QLineEdit()
        form.addRow("Shelf/Location:", self.shelf_input)

        checks_row = QHBoxLayout()
        self.prescription_check = QCheckBox("Prescription Required")
        self.restricted_check = QCheckBox("Restricted/Sensitive Medicine")
        checks_row.addWidget(self.prescription_check)
        checks_row.addWidget(self.restricted_check)
        form.addRow(checks_row)

        save_btn = QPushButton("Save Product")
        save_btn.setStyleSheet("background-color:#16a34a; color:white; font-weight:bold; padding:8px;")
        save_btn.clicked.connect(self.handle_save)
        form.addRow(save_btn)

        form_box.setLayout(form)
        root.addWidget(form_box)

        root.addWidget(QLabel(
            "<b>Note:</b> creating a product here does NOT add stock. "
            "After saving, go to <b>Purchases</b> to receive its first batch (with quantity, "
            "batch number, expiry date, and cost) -- that's what makes it sellable."
        ))

        list_header = QHBoxLayout()
        list_header.addWidget(QLabel("<b>All Products</b>"))
        list_header.addStretch()
        wipe_btn = QPushButton("Wipe All Demo Data...")
        wipe_btn.setStyleSheet("background-color:#dc2626; color:white; font-weight:bold; padding:6px;")
        wipe_btn.clicked.connect(self.handle_wipe_demo_data)
        list_header.addWidget(wipe_btn)
        root.addLayout(list_header)

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(
            ["Name", "Generic", "Company", "Barcode", "Stock", "Active", ""])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.table)

        self._reload_dropdowns()
        self.refresh()

    def _reload_dropdowns(self):
        conn = get_connection()
        categories = [r["name"] for r in conn.execute("SELECT name FROM categories ORDER BY name")]
        companies = [r["name"] for r in conn.execute("SELECT name FROM companies ORDER BY name")]
        conn.close()

        self.category_combo.clear()
        self.category_combo.addItems([""] + categories)
        self.company_combo.clear()
        self.company_combo.addItems([""] + companies)

    def handle_save(self):
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing Name", "Product name is required.")
            return

        try:
            create_product(
                name=name,
                generic_name=self.generic_input.text(),
                company_name=self.company_combo.currentText(),
                category_name=self.category_combo.currentText(),
                dosage_form=self.dosage_form_input.text(),
                strength=self.strength_input.text(),
                pack_size=self.pack_size_input.text(),
                barcode=self.barcode_input.text(),
                sku=self.sku_input.text(),
                retail_price_paisa=int(round(self.retail_price_input.value() * 100)),
                wholesale_price_paisa=int(round(self.wholesale_price_input.value() * 100)),
                min_stock_level=self.min_stock_input.value(),
                prescription_required=self.prescription_check.isChecked(),
                restricted=self.restricted_check.isChecked(),
                shelf_location=self.shelf_input.text(),
            )
        except ValueError as e:
            QMessageBox.critical(self, "Could Not Save Product", str(e))
            return

        QMessageBox.information(self, "Product Saved",
            f"'{name}' created. Go to Purchases to receive its first batch of stock.")

        for field in [self.name_input, self.generic_input, self.dosage_form_input,
                      self.strength_input, self.pack_size_input, self.barcode_input, self.sku_input,
                      self.shelf_input]:
            field.clear()
        self.retail_price_input.setValue(0)
        self.wholesale_price_input.setValue(0)
        self.min_stock_input.setValue(10)
        self.prescription_check.setChecked(False)
        self.restricted_check.setChecked(False)

        self._reload_dropdowns()
        self.refresh()
        if self.on_product_changed:
            self.on_product_changed()

    def refresh(self):
        self.products = get_all_products_full(include_inactive=True)
        self.table.setRowCount(len(self.products))
        for r, p in enumerate(self.products):
            self.table.setItem(r, 0, QTableWidgetItem(p["name"]))
            self.table.setItem(r, 1, QTableWidgetItem(p["generic_name"] or "-"))
            self.table.setItem(r, 2, QTableWidgetItem(p["company_name"] or "-"))
            self.table.setItem(r, 3, QTableWidgetItem(p["barcode"] or "-"))
            self.table.setItem(r, 4, QTableWidgetItem(str(p["total_stock"])))
            self.table.setItem(r, 5, QTableWidgetItem("Yes" if p["is_active"] else "No"))

            btn = QPushButton("Deactivate" if p["is_active"] else "Reactivate")
            btn.clicked.connect(
                lambda checked=False, pid=p["id"], active=bool(p["is_active"]): self.handle_toggle_active(pid, active))
            self.table.setCellWidget(r, 6, btn)

    def handle_toggle_active(self, product_id, currently_active):
        if currently_active:
            deactivate_product(product_id)
        else:
            reactivate_product(product_id)
        self.refresh()
        if self.on_product_changed:
            self.on_product_changed()

    def handle_wipe_demo_data(self):
        confirm_text, ok = QInputDialog.getText(
            self, "Confirm Wipe",
            "This permanently deletes ALL products, batches, sales, purchases, and returns "
            "so you can start fresh with your own pharmacy's data.\n\n"
            "Suppliers, customers, expenses, and user accounts are kept.\n\n"
            "This CANNOT be undone. Type WIPE to confirm:"
        )
        if not ok:
            return
        if confirm_text.strip() != "WIPE":
            QMessageBox.information(self, "Cancelled", "You must type WIPE exactly to confirm. Nothing was changed.")
            return

        wipe_demo_data(self.current_user["id"])
        QMessageBox.information(self, "Done", "All demo product/inventory/transaction data has been wiped.")
        self._reload_dropdowns()
        self.refresh()
        if self.on_product_changed:
            self.on_product_changed()
