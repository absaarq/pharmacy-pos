"""
ui/reports_view.py
One screen for every report: pick a report type, set a date range if
it applies, click Run Report, then export what's on screen to PDF or
Excel. Each report type knows its own headers/columns and how to
fetch its rows -- see REPORT_DEFINITIONS below.
"""
from datetime import date
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QDateEdit, QFileDialog,
    QMessageBox
)
from PySide6.QtCore import QDate
from database import reports as R
from database.export_helper import export_to_excel, export_to_pdf


def rs(paisa) -> str:
    return f"Rs. {paisa/100:,.2f}"


# Each entry: (needs_date_range, headers, fetch_fn, row_mapper)
# row_mapper turns one result dict into the list of display strings,
# in the same order as headers (money fields formatted, etc.)
REPORT_DEFINITIONS = {
    "Sales Summary": (
        True, ["Invoice #", "Date", "Customer", "Cashier", "Subtotal", "Discount", "Total", "Payment"],
        R.sales_summary,
        lambda r: [r["invoice_number"], r["created_at"], r["customer_name"], r["cashier_name"],
                   rs(r["subtotal"]), rs(r["discount"]), rs(r["total"]), r["payment_method"]]
    ),
    "Sales by Product": (
        True, ["Product", "Qty Sold", "Revenue", "Profit"],
        R.sales_by_product,
        lambda r: [r["product_name"], str(r["qty_sold"]), rs(r["revenue"]), rs(r["profit"])]
    ),
    "Sales by Payment Method": (
        True, ["Payment Method", "Invoice Count", "Total Amount"],
        R.sales_by_payment_method,
        lambda r: [r["payment_method"], str(r["invoice_count"]), rs(r["total_amount"])]
    ),
    "Sales by Customer": (
        True, ["Customer", "Invoice Count", "Total Amount"],
        R.sales_by_customer,
        lambda r: [r["customer_name"], str(r["invoice_count"]), rs(r["total_amount"])]
    ),
    "Purchases Summary": (
        True, ["Date", "Supplier", "Invoice #", "Total", "Paid", "Balance"],
        R.purchases_summary,
        lambda r: [r["purchase_date"], r["supplier_name"], r["supplier_invoice_number"] or "-",
                   rs(r["total"]), rs(r["paid_amount"]), rs(r["balance"])]
    ),
    "Purchases by Supplier": (
        True, ["Supplier", "Purchase Count", "Total Amount", "Total Paid"],
        R.purchases_by_supplier,
        lambda r: [r["supplier_name"], str(r["purchase_count"]), rs(r["total_amount"]), rs(r["total_paid"])]
    ),
    "Current Stock": (
        False, ["Product", "Batch #", "Qty", "Purchase Price", "Retail Price", "Expiry", "Status"],
        lambda a, b: R.current_stock_report(),
        lambda r: [r["product_name"], r["batch_number"], str(r["quantity"]),
                   rs(r["purchase_price"]), rs(r["retail_price"]), r["expiry_date"], r["status"]]
    ),
    "Low Stock": (
        False, ["Product", "Minimum Level", "Current Stock"],
        lambda a, b: R.low_stock_report(),
        lambda r: [r["product_name"], str(r["min_stock_level"]), str(r["current_stock"])]
    ),
    "Expiry Report (All)": (
        False, ["Product", "Batch #", "Qty", "Cost Value", "Expiry", "Days Left"],
        lambda a, b: R.expiry_report("ALL"),
        lambda r: [r["product_name"], r["batch_number"], str(r["quantity"]),
                   rs(r["quantity"] * r["purchase_price"]), r["expiry_date"], str(int(r["days_left"]))]
    ),
    "Expiry Report (Expired only)": (
        False, ["Product", "Batch #", "Qty", "Cost Value", "Expiry", "Days Overdue"],
        lambda a, b: R.expiry_report("EXPIRED"),
        lambda r: [r["product_name"], r["batch_number"], str(r["quantity"]),
                   rs(r["quantity"] * r["purchase_price"]), r["expiry_date"], str(abs(int(r["days_left"])))]
    ),
    "Stock Valuation": (
        False, ["Product", "Total Qty", "Cost Value", "Retail Value"],
        lambda a, b: R.stock_valuation_report(),
        lambda r: [r["product_name"], str(r["total_qty"]), rs(r["cost_value"]), rs(r["retail_value"])]
    ),
    "Profit by Product": (
        True, ["Product", "Qty Sold", "Revenue", "Profit"],
        R.profit_by_product,
        lambda r: [r["product_name"], str(r["qty_sold"]), rs(r["revenue"]), rs(r["profit"])]
    ),
}


class ReportsView(QWidget):
    def __init__(self, current_user: dict):
        super().__init__()
        self.current_user = current_user
        self.current_headers = []
        self.current_rows_raw = []  # raw dicts, for export
        self.current_display_rows = []

        root = QVBoxLayout()
        self.setLayout(root)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Report:"))
        self.report_combo = QComboBox()
        self.report_combo.addItems(list(REPORT_DEFINITIONS.keys()))
        self.report_combo.currentTextChanged.connect(self.on_report_type_changed)
        controls.addWidget(self.report_combo)

        controls.addWidget(QLabel("From:"))
        self.date_from_input = QDateEdit()
        self.date_from_input.setCalendarPopup(True)
        self.date_from_input.setDate(QDate.currentDate().addMonths(-1))
        controls.addWidget(self.date_from_input)

        controls.addWidget(QLabel("To:"))
        self.date_to_input = QDateEdit()
        self.date_to_input.setCalendarPopup(True)
        self.date_to_input.setDate(QDate.currentDate())
        controls.addWidget(self.date_to_input)

        run_btn = QPushButton("Run Report")
        run_btn.setStyleSheet("font-weight: bold;")
        run_btn.clicked.connect(self.run_report)
        controls.addWidget(run_btn)
        controls.addStretch()
        root.addLayout(controls)

        self.summary_label = QLabel("")
        self.summary_label.setStyleSheet("font-weight: bold; padding: 4px 0;")
        root.addWidget(self.summary_label)

        self.table = QTableWidget()
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.table)

        export_row = QHBoxLayout()
        export_pdf_btn = QPushButton("Export to PDF")
        export_pdf_btn.clicked.connect(self.handle_export_pdf)
        export_row.addWidget(export_pdf_btn)
        export_excel_btn = QPushButton("Export to Excel")
        export_excel_btn.clicked.connect(self.handle_export_excel)
        export_row.addWidget(export_excel_btn)
        export_row.addStretch()
        root.addLayout(export_row)

        self.on_report_type_changed(self.report_combo.currentText())

    def on_report_type_changed(self, report_name):
        needs_range, *_ = REPORT_DEFINITIONS[report_name]
        self.date_from_input.setEnabled(needs_range)
        self.date_to_input.setEnabled(needs_range)

    def run_report(self):
        report_name = self.report_combo.currentText()
        needs_range, headers, fetch_fn, row_mapper = REPORT_DEFINITIONS[report_name]

        date_from = self.date_from_input.date().toString("yyyy-MM-dd")
        date_to = self.date_to_input.date().toString("yyyy-MM-dd")

        rows = fetch_fn(date_from, date_to)
        self.current_headers = headers
        self.current_rows_raw = rows
        self.current_display_rows = [row_mapper(r) for r in rows]

        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setRowCount(len(self.current_display_rows))
        for r, row in enumerate(self.current_display_rows):
            for c, val in enumerate(row):
                self.table.setItem(r, c, QTableWidgetItem(str(val)))

        if needs_range:
            self.summary_label.setText(f"{report_name}: {date_from} to {date_to} \u2014 {len(rows)} record(s)")
        else:
            self.summary_label.setText(f"{report_name} \u2014 {len(rows)} record(s), as of today")

    def handle_export_pdf(self):
        if not self.current_display_rows:
            QMessageBox.information(self, "No Data", "Run a report first.")
            return
        report_name = self.report_combo.currentText()
        default_name = f"{report_name.replace(' ', '_')}.pdf"
        filepath, _ = QFileDialog.getSaveFileName(self, "Save PDF Report", default_name, "PDF Files (*.pdf)")
        if not filepath:
            return
        try:
            export_to_pdf(filepath, report_name, self.current_headers, self.current_display_rows)
            QMessageBox.information(self, "Exported", f"Report saved to:\n{filepath}")
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))

    def handle_export_excel(self):
        if not self.current_display_rows:
            QMessageBox.information(self, "No Data", "Run a report first.")
            return
        report_name = self.report_combo.currentText()
        default_name = f"{report_name.replace(' ', '_')}.xlsx"
        filepath, _ = QFileDialog.getSaveFileName(self, "Save Excel Report", default_name, "Excel Files (*.xlsx)")
        if not filepath:
            return
        try:
            export_to_excel(filepath, report_name, self.current_headers, self.current_display_rows)
            QMessageBox.information(self, "Exported", f"Report saved to:\n{filepath}")
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))

    def refresh(self):
        """Called when navigating to this page. Reports are run on-demand
        via the button, so nothing to auto-refresh here."""
        pass
