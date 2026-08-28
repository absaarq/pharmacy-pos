"""
ui/add_product_dialog.py
The form for creating a brand new medicine in the catalog -- this is
what you use BEFORE you can receive stock for it via Purchases (a
Purchase only adds batches to a product that already exists here).
"""
from PySide6.QtWidgets import (
    QDialog, QFormLayout, QLineEdit, QDoubleSpinBox, QSpinBox,
    QCheckBox, QDialogButtonBox, QMessageBox
)
from database.products import create_product


class AddProductDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add New Product")
        self.setMinimumWidth(420)
        layout = QFormLayout()

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Panadol")
        layout.addRow("Product Name*:", self.name_input)

        self.generic_input = QLineEdit()
        self.generic_input.setPlaceholderText("e.g. Paracetamol")
        layout.addRow("Generic Name:", self.generic_input)

        self.company_input = QLineEdit()
        self.company_input.setPlaceholderText("e.g. GSK")
        layout.addRow("Company/Manufacturer:", self.company_input)

        self.category_input = QLineEdit()
        self.category_input.setPlaceholderText("e.g. Analgesics")
        layout.addRow("Category:", self.category_input)

        self.dosage_form_input = QLineEdit()
        self.dosage_form_input.setPlaceholderText("Tablet / Syrup / Injection / Capsule...")
        layout.addRow("Dosage Form:", self.dosage_form_input)

        self.strength_input = QLineEdit()
        self.strength_input.setPlaceholderText("e.g. 500mg")
        layout.addRow("Strength:", self.strength_input)

        self.pack_size_input = QLineEdit()
        layout.addRow("Pack Size:", self.pack_size_input)

        self.barcode_input = QLineEdit()
        self.barcode_input.setPlaceholderText("Scan or type barcode (optional but recommended)")
        layout.addRow("Barcode:", self.barcode_input)

        self.sku_input = QLineEdit()
        layout.addRow("SKU:", self.sku_input)

        self.retail_price_input = QDoubleSpinBox()
        self.retail_price_input.setPrefix("Rs. ")
        self.retail_price_input.setMaximum(1_000_000)
        layout.addRow("Retail Price (per unit)*:", self.retail_price_input)

        self.wholesale_price_input = QDoubleSpinBox()
        self.wholesale_price_input.setPrefix("Rs. ")
        self.wholesale_price_input.setMaximum(1_000_000)
        layout.addRow("Wholesale Price:", self.wholesale_price_input)

        self.min_stock_input = QSpinBox()
        self.min_stock_input.setRange(0, 100000)
        self.min_stock_input.setValue(10)
        layout.addRow("Minimum Stock Level:", self.min_stock_input)

        self.shelf_input = QLineEdit()
        layout.addRow("Shelf/Location:", self.shelf_input)

        self.prescription_checkbox = QCheckBox("Requires Prescription")
        layout.addRow(self.prescription_checkbox)

        self.restricted_checkbox = QCheckBox("Restricted/Sensitive Medicine")
        layout.addRow(self.restricted_checkbox)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.handle_save)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self.setLayout(layout)

    def handle_save(self):
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Missing Name", "Product name is required.")
            return

        try:
            create_product(
                name=name,
                generic_name=self.generic_input.text(),
                company_name=self.company_input.text(),
                category_name=self.category_input.text(),
                dosage_form=self.dosage_form_input.text(),
                strength=self.strength_input.text(),
                pack_size=self.pack_size_input.text(),
                barcode=self.barcode_input.text(),
                sku=self.sku_input.text(),
                retail_price_paisa=int(round(self.retail_price_input.value() * 100)),
                wholesale_price_paisa=int(round(self.wholesale_price_input.value() * 100)),
                min_stock_level=self.min_stock_input.value(),
                prescription_required=self.prescription_checkbox.isChecked(),
                restricted=self.restricted_checkbox.isChecked(),
                shelf_location=self.shelf_input.text(),
            )
        except ValueError as e:
            QMessageBox.critical(self, "Could Not Save", str(e))
            return

        self.accept()
