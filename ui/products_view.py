"""
ui/products_view.py
Live product+batch list, sorted earliest-expiry-first (FEFO order),
with the color-coded alert badges from spec section 6. Also where
you create brand new products and, if needed, wipe the demo catalog
to start fresh with your own real inventory.
"""
from datetime import date
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QLabel, QHeaderView, QPushButton, QDialog, QMessageBox, QLineEdit
)
from PySide6.QtGui import QColor
from PySide6.QtCore import Qt
from database.db import get_connection


def expiry_bucket(expiry_date_str: str):
    """Returns (label, hex_color) for a given expiry date vs today."""
    days_left = (date.fromisoformat(expiry_date_str) - date.today()).days
    if days_left < 0:
        return "EXPIRED", "#dc2626"
    if days_left <= 30:
        return "CRITICAL (30d)", "#dc2626"
    if days_left <= 60:
        return "HIGH (60d)", "#f97316"
    if days_left <= 90:
        return "WARNING (90d)", "#eab308"
    if days_left <= 180:
        return "NEAR EXPIRY (6mo)", "#facc15"
    return "NORMAL", "#16a34a"


class ProductsView(QWidget):
    def __init__(self, current_user: dict = None):
        super().__init__()
        self.current_user = current_user or {}
        from database.permissions import can_view_purchase_price
        self.show_purchase_price = can_view_purchase_price(self.current_user.get("role", "CASHIER"))

        layout = QVBoxLayout()
        header_row = QHBoxLayout()
        title = QLabel("Products & Batches  (sorted by earliest expiry \u2014 FEFO)")
        title.setStyleSheet("font-size: 16px; font-weight: bold; padding: 6px 0;")
        header_row.addWidget(title)
        header_row.addStretch()

        add_product_btn = QPushButton("+ Add Product")
        add_product_btn.setStyleSheet("background-color:#16a34a; color:white; font-weight:bold; padding:8px;")
        add_product_btn.clicked.connect(self.handle_add_product)
        header_row.addWidget(add_product_btn)

        if self.current_user.get("role") == "ADMIN":
            wipe_btn = QPushButton("Clear All Demo Data...")
            wipe_btn.setStyleSheet("background-color:#dc2626; color:white; padding:8px;")
            wipe_btn.clicked.connect(self.handle_wipe_demo_data)
            header_row.addWidget(wipe_btn)

        layout.addLayout(header_row)

        self.table = QTableWidget()
        if self.show_purchase_price:
            headers = ["Product", "Generic", "Batch #", "Barcode", "Stock",
                       "Purchase Price", "Retail Price", "Expiry Date", "Alert"]
        else:
            headers = ["Product", "Generic", "Batch #", "Barcode", "Stock",
                       "Retail Price", "Expiry Date", "Alert"]
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table)

        self.setLayout(layout)
        self.refresh()

    def refresh(self):
        conn = get_connection()
        rows = conn.execute("""
            SELECT p.name, p.generic_name, b.batch_number, p.barcode, b.quantity,
                   b.purchase_price, p.retail_price, b.expiry_date
            FROM batches b
            JOIN products p ON p.id = b.product_id
            WHERE b.status = 'ACTIVE' OR b.expiry_date < date('now')
            GROUP BY b.id
            ORDER BY b.expiry_date ASC
        """).fetchall()
        conn.close()

        self.table.setRowCount(len(rows))
        alert_col = 8 if self.show_purchase_price else 7
        for r, row in enumerate(rows):
            label, color = expiry_bucket(row["expiry_date"])
            if self.show_purchase_price:
                values = [
                    row["name"], row["generic_name"] or "-", row["batch_number"], row["barcode"] or "-",
                    str(row["quantity"]), f"Rs. {row['purchase_price']/100:.2f}",
                    f"Rs. {row['retail_price']/100:.2f}", row["expiry_date"],
                ]
            else:
                values = [
                    row["name"], row["generic_name"] or "-", row["batch_number"], row["barcode"] or "-",
                    str(row["quantity"]), f"Rs. {row['retail_price']/100:.2f}", row["expiry_date"],
                ]
            for c, val in enumerate(values):
                self.table.setItem(r, c, QTableWidgetItem(val))

            badge = QTableWidgetItem(label)
            badge.setForeground(QColor("white"))
            badge.setBackground(QColor(color))
            badge.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(r, alert_col, badge)

    def handle_add_product(self):
        from ui.add_product_dialog import AddProductDialog
        dlg = AddProductDialog(self)
        if dlg.exec() == QDialog.Accepted:
            QMessageBox.information(self, "Product Added",
                "Product created. Go to Purchases to receive its first batch of stock "
                "(with a batch number and expiry date) before it can be sold.")
            self.refresh()

    def handle_wipe_demo_data(self):
        confirm = QMessageBox.warning(
            self, "Clear All Product & Transaction Data",
            "This permanently deletes EVERY product, batch, sale, purchase, and "
            "return in the database -- including any real data you've already "
            "entered, not just the demo seed data. Suppliers, customers, expenses, "
            "and user accounts are kept.\n\n"
            "This cannot be undone. Consider taking a Backup first (Backup & Restore page).\n\n"
            "Type CLEAR below to confirm you understand, then click OK.",
            QMessageBox.Ok | QMessageBox.Cancel
        )
        if confirm != QMessageBox.Ok:
            return

        from PySide6.QtWidgets import QInputDialog
        text, ok = QInputDialog.getText(self, "Confirm", "Type CLEAR to proceed:")
        if not ok or text.strip() != "CLEAR":
            QMessageBox.information(self, "Cancelled", "No data was changed.")
            return

        from database.products import wipe_demo_data
        wipe_demo_data(self.current_user["id"])
        QMessageBox.information(self, "Done", "All product and transaction data has been cleared. "
                                               "Add your real products using '+ Add Product'.")
        self.refresh()
