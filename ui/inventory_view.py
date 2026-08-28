"""
ui/inventory_view.py
See every batch's current stock, and adjust it with a logged reason --
damaged, lost, found, manual correction, or writing off expired stock.
Every change is auditable via database/inventory.py's adjustment log.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QHeaderView, QPushButton, QLabel, QDialog, QFormLayout, QComboBox,
    QSpinBox, QLineEdit, QMessageBox, QDialogButtonBox
)
from PySide6.QtGui import QColor
from database.inventory import (
    get_all_batches_for_inventory, record_stock_adjustment,
    write_off_expired_batch, get_adjustment_history
)

ADJUSTMENT_TYPES = ["DAMAGED", "LOST", "FOUND", "CORRECTION"]


class AdjustStockDialog(QDialog):
    def __init__(self, product_name, batch_number, current_qty, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Adjust Stock - {product_name} ({batch_number})")
        layout = QFormLayout()

        layout.addRow(QLabel(f"Current stock: {current_qty}"))

        self.type_combo = QComboBox()
        self.type_combo.addItems(ADJUSTMENT_TYPES)
        self.type_combo.currentTextChanged.connect(self._update_direction_hint)
        layout.addRow("Adjustment Type:", self.type_combo)

        self.direction_label = QLabel("This will REMOVE stock")
        self.direction_label.setStyleSheet("color: #dc2626; font-weight: bold;")
        layout.addRow(self.direction_label)

        self.quantity_input = QSpinBox()
        self.quantity_input.setRange(1, 1_000_000)
        layout.addRow("Quantity:", self.quantity_input)

        self.reason_input = QLineEdit()
        self.reason_input.setPlaceholderText("Required -- e.g. 'Dropped and broken', 'Annual stock count correction'")
        layout.addRow("Reason:", self.reason_input)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
        self.setLayout(layout)

    def _update_direction_hint(self, adj_type):
        if adj_type in ("DAMAGED", "LOST"):
            self.direction_label.setText("This will REMOVE stock")
            self.direction_label.setStyleSheet("color: #dc2626; font-weight: bold;")
        else:
            self.direction_label.setText("This will ADD stock")
            self.direction_label.setStyleSheet("color: #16a34a; font-weight: bold;")

    def get_signed_quantity(self):
        qty = self.quantity_input.value()
        if self.type_combo.currentText() in ("DAMAGED", "LOST"):
            return -qty
        return qty


class InventoryView(QWidget):
    def __init__(self, current_user: dict, on_stock_changed=None):
        super().__init__()
        self.current_user = current_user
        self.on_stock_changed = on_stock_changed
        self.batches = []

        layout = QVBoxLayout()
        layout.addWidget(QLabel("<b>Inventory \u2014 All Batches</b>"))

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels(
            ["Product", "Batch #", "Stock", "Expiry", "Status", "Cost Value", ""])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table)

        layout.addWidget(QLabel("<b>Adjustment History</b> (most recent 100)"))
        self.history_table = QTableWidget()
        self.history_table.setColumnCount(6)
        self.history_table.setHorizontalHeaderLabels(
            ["Date", "Product", "Batch #", "Type", "Change", "Reason"])
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.history_table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.history_table)

        self.setLayout(layout)
        self.refresh()

    def refresh(self):
        self.batches = get_all_batches_for_inventory()
        self.table.setRowCount(len(self.batches))
        for r, b in enumerate(self.batches):
            self.table.setItem(r, 0, QTableWidgetItem(b["product_name"]))
            self.table.setItem(r, 1, QTableWidgetItem(b["batch_number"]))
            self.table.setItem(r, 2, QTableWidgetItem(str(b["quantity"])))
            self.table.setItem(r, 3, QTableWidgetItem(b["expiry_date"]))

            status_item = QTableWidgetItem(b["status"])
            colors = {"ACTIVE": "#16a34a", "EXPIRED": "#dc2626", "DAMAGED": "#f97316", "SOLD_OUT": "#6b7280"}
            status_item.setForeground(QColor("white"))
            status_item.setBackground(QColor(colors.get(b["status"], "#6b7280")))
            self.table.setItem(r, 4, status_item)

            cost_value = b["quantity"] * b["purchase_price"]
            self.table.setItem(r, 5, QTableWidgetItem(f"Rs. {cost_value/100:,.2f}"))

            btn_widget = QWidget()
            btn_layout = QHBoxLayout()
            btn_layout.setContentsMargins(0, 0, 0, 0)
            adjust_btn = QPushButton("Adjust")
            adjust_btn.clicked.connect(lambda checked=False, idx=r: self.handle_adjust(idx))
            btn_layout.addWidget(adjust_btn)

            if b["status"] == "EXPIRED" and b["quantity"] > 0:
                writeoff_btn = QPushButton("Write Off")
                writeoff_btn.setStyleSheet("background-color:#dc2626; color:white;")
                writeoff_btn.clicked.connect(lambda checked=False, idx=r: self.handle_writeoff(idx))
                btn_layout.addWidget(writeoff_btn)

            btn_widget.setLayout(btn_layout)
            self.table.setCellWidget(r, 6, btn_widget)

        history = get_adjustment_history()
        self.history_table.setRowCount(len(history))
        for r, h in enumerate(history):
            sign = "+" if h["quantity_change"] > 0 else ""
            self.history_table.setItem(r, 0, QTableWidgetItem(h["created_at"]))
            self.history_table.setItem(r, 1, QTableWidgetItem(h["product_name"]))
            self.history_table.setItem(r, 2, QTableWidgetItem(h["batch_number"]))
            self.history_table.setItem(r, 3, QTableWidgetItem(h["adjustment_type"]))
            self.history_table.setItem(r, 4, QTableWidgetItem(f"{sign}{h['quantity_change']}"))
            self.history_table.setItem(r, 5, QTableWidgetItem(h["reason"] or "-"))

    def handle_adjust(self, idx):
        b = self.batches[idx]
        dlg = AdjustStockDialog(b["product_name"], b["batch_number"], b["quantity"], self)
        if dlg.exec() == QDialog.Accepted:
            reason = dlg.reason_input.text().strip()
            if not reason:
                QMessageBox.warning(self, "Reason Required", "Please enter a reason for this adjustment.")
                return
            try:
                record_stock_adjustment(
                    b["batch_id"], dlg.type_combo.currentText(),
                    dlg.get_signed_quantity(), reason, self.current_user["id"]
                )
            except ValueError as e:
                QMessageBox.critical(self, "Adjustment Failed", str(e))
                return
            self.refresh()
            if self.on_stock_changed:
                self.on_stock_changed()

    def handle_writeoff(self, idx):
        b = self.batches[idx]
        confirm = QMessageBox.question(
            self, "Confirm Write-Off",
            f"Write off all {b['quantity']} remaining units of {b['product_name']} "
            f"(batch {b['batch_number']})? This removes it from inventory value permanently."
        )
        if confirm == QMessageBox.Yes:
            write_off_expired_batch(b["batch_id"], self.current_user["id"])
            self.refresh()
            if self.on_stock_changed:
                self.on_stock_changed()
