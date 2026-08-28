"""
ui/expiry_view.py
Dedicated expiry dashboard: summary tiles per alert bucket, a
filterable/sortable table, and export -- separate from the Products
page (which shows everything) so staff can quickly triage just what
needs attention.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox,
    QFrame
)
from PySide6.QtGui import QColor
from PySide6.QtCore import Qt
from database.expiry import get_expiry_list, get_expiry_counts
from database.export_helper import export_to_pdf, export_to_excel


def rs(paisa: int) -> str:
    return f"Rs. {paisa/100:,.2f}"


class TileLabel(QFrame):
    def __init__(self, title, count, value, color):
        super().__init__()
        self.setStyleSheet(f"QFrame {{ background-color: white; border-left: 4px solid {color}; border-radius: 4px; padding: 8px; }}")
        layout = QVBoxLayout()
        count_lbl = QLabel(str(count))
        count_lbl.setStyleSheet("font-size: 18px; font-weight: bold; border: none;")
        title_lbl = QLabel(title)
        title_lbl.setStyleSheet("color: #555; font-size: 11px; border: none;")
        value_lbl = QLabel(rs(value))
        value_lbl.setStyleSheet("color: #888; font-size: 11px; border: none;")
        layout.addWidget(count_lbl)
        layout.addWidget(title_lbl)
        layout.addWidget(value_lbl)
        self.setLayout(layout)


class ExpiryView(QWidget):
    def __init__(self, current_user: dict = None):
        super().__init__()
        self.current_user = current_user or {}
        self.current_filter = None
        self.current_rows = []

        root = QVBoxLayout()
        self.setLayout(root)

        root.addWidget(QLabel("<b>Expiry Management</b>"))

        self.tiles_layout = QHBoxLayout()
        root.addLayout(self.tiles_layout)

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("Filter:"))
        self.filter_combo = QComboBox()
        self.filter_combo.addItems([
            "All", "Expired", "Within 30 Days", "Within 60 Days",
            "Within 90 Days", "Within 6 Months",
        ])
        self.filter_combo.currentIndexChanged.connect(self.apply_filter)
        filter_row.addWidget(self.filter_combo)
        filter_row.addStretch()

        export_pdf_btn = QPushButton("Export to PDF")
        export_pdf_btn.clicked.connect(self.handle_export_pdf)
        filter_row.addWidget(export_pdf_btn)
        export_excel_btn = QPushButton("Export to Excel")
        export_excel_btn.clicked.connect(self.handle_export_excel)
        filter_row.addWidget(export_excel_btn)
        root.addLayout(filter_row)

        self.table = QTableWidget()
        headers = ["Product", "Generic", "Batch #", "Qty", "Stock Value",
                   "Expiry Date", "Days Left", "Supplier", "Alert"]
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.table)

        self.refresh()

    def refresh(self):
        counts, values = get_expiry_counts()
        while self.tiles_layout.count():
            item = self.tiles_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        tiles = [
            ("Expired", counts["EXPIRED"], values["EXPIRED"], "#dc2626"),
            ("Within 30 Days", counts["30"], values["30"], "#dc2626"),
            ("Within 60 Days", counts["60"], values["60"], "#f97316"),
            ("Within 90 Days", counts["90"], values["90"], "#eab308"),
            ("Within 6 Months", counts["180"], values["180"], "#facc15"),
        ]
        for title, count, value, color in tiles:
            self.tiles_layout.addWidget(TileLabel(title, count, value, color))

        self.apply_filter()

    def apply_filter(self):
        filter_map = {
            "All": None, "Expired": "EXPIRED", "Within 30 Days": "30",
            "Within 60 Days": "60", "Within 90 Days": "90", "Within 6 Months": "180",
        }
        self.current_filter = filter_map[self.filter_combo.currentText()]
        self.current_rows = get_expiry_list(self.current_filter)

        self.table.setRowCount(len(self.current_rows))
        for r, row in enumerate(self.current_rows):
            values = [
                row["product_name"], row["generic_name"] or "-", row["batch_number"],
                str(row["quantity"]), rs(row["stock_value"]), row["expiry_date"],
                str(row["days_left"]), row["supplier_name"] or "-",
            ]
            for c, val in enumerate(values):
                self.table.setItem(r, c, QTableWidgetItem(val))

            badge = QTableWidgetItem(row["alert_label"])
            badge.setForeground(QColor("white"))
            badge.setBackground(QColor(row["alert_color"]))
            badge.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(r, 8, badge)

    def _current_export_data(self):
        headers = ["Product", "Generic", "Batch #", "Qty", "Stock Value",
                   "Expiry Date", "Days Left", "Supplier", "Alert"]
        rows = []
        for row in self.current_rows:
            rows.append([
                row["product_name"], row["generic_name"] or "-", row["batch_number"],
                str(row["quantity"]), rs(row["stock_value"]), row["expiry_date"],
                str(row["days_left"]), row["supplier_name"] or "-", row["alert_label"],
            ])
        return headers, rows

    def handle_export_pdf(self):
        if not self.current_rows:
            QMessageBox.information(self, "No Data", "Nothing to export.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save PDF", "expiry_report.pdf", "PDF Files (*.pdf)")
        if not path:
            return
        headers, rows = self._current_export_data()
        export_to_pdf(path, "Expiry Report", headers, rows)
        QMessageBox.information(self, "Exported", f"Saved to {path}")

    def handle_export_excel(self):
        if not self.current_rows:
            QMessageBox.information(self, "No Data", "Nothing to export.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save Excel", "expiry_report.xlsx", "Excel Files (*.xlsx)")
        if not path:
            return
        headers, rows = self._current_export_data()
        export_to_excel(path, "Expiry Report", headers, rows)
        QMessageBox.information(self, "Exported", f"Saved to {path}")
