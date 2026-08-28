"""
ui/sales_return_view.py
Look up an original invoice by number, see its items (with how much is
still returnable), pick what's being returned and why, choose cash
refund or store credit, and process it -- stock goes back to its
batch and, if store credit, the customer's balance owed goes down.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QSpinBox, QComboBox,
    QMessageBox, QGroupBox, QFormLayout
)
from database.returns import find_sale_by_invoice, get_sale_items_with_returns, process_sale_return


class SalesReturnView(QWidget):
    def __init__(self, current_user: dict, on_return_processed=None):
        super().__init__()
        self.current_user = current_user
        self.on_return_processed = on_return_processed
        self.current_sale = None
        self.current_items = []  # from get_sale_items_with_returns
        self.return_qty_inputs = {}  # sale_item_id -> QSpinBox

        root = QVBoxLayout()
        self.setLayout(root)

        search_row = QHBoxLayout()
        self.invoice_input = QLineEdit()
        self.invoice_input.setPlaceholderText("Enter invoice number, e.g. INV-20260822-0001")
        self.invoice_input.returnPressed.connect(self.handle_search)
        search_row.addWidget(self.invoice_input)
        search_btn = QPushButton("Find Invoice")
        search_btn.clicked.connect(self.handle_search)
        search_row.addWidget(search_btn)
        root.addLayout(search_row)

        self.sale_info_label = QLabel("")
        root.addWidget(self.sale_info_label)

        self.items_table = QTableWidget()
        self.items_table.setColumnCount(6)
        self.items_table.setHorizontalHeaderLabels(
            ["Product", "Batch", "Sold Qty", "Already Returned", "Unit Price", "Return Qty"])
        self.items_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.items_table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.items_table)

        details_box = QGroupBox("Return Details")
        form = QFormLayout()
        self.reason_input = QLineEdit()
        self.reason_input.setPlaceholderText("e.g. Wrong item, customer changed mind, damaged...")
        form.addRow("Reason:", self.reason_input)

        self.refund_method_combo = QComboBox()
        self.refund_method_combo.addItems(["CASH", "CREDIT"])
        self.refund_method_combo.setToolTip(
            "CASH: money handed back at the counter. CREDIT: reduces what the customer owes instead.")
        form.addRow("Refund Method:", self.refund_method_combo)

        details_box.setLayout(form)
        root.addWidget(details_box)

        process_btn = QPushButton("Process Return")
        process_btn.setStyleSheet(
            "background-color:#dc2626; color:white; font-weight:bold; padding:10px;")
        process_btn.clicked.connect(self.handle_process_return)
        root.addWidget(process_btn)

    def handle_search(self):
        invoice_number = self.invoice_input.text().strip()
        if not invoice_number:
            return

        sale = find_sale_by_invoice(invoice_number)
        if sale is None:
            QMessageBox.warning(self, "Not Found", f"No invoice found matching '{invoice_number}'.")
            self.sale_info_label.setText("")
            self.items_table.setRowCount(0)
            self.current_sale = None
            return

        self.current_sale = sale
        self.sale_info_label.setText(
            f"Invoice {sale['invoice_number']} \u2014 Date: {sale['created_at']} \u2014 "
            f"Total: Rs. {sale['total']/100:,.2f} \u2014 Payment: {sale['payment_method']}"
        )

        self.current_items = get_sale_items_with_returns(sale["id"])
        self.items_table.setRowCount(len(self.current_items))
        self.return_qty_inputs = {}

        for r, item in enumerate(self.current_items):
            returnable = item["quantity_sold"] - item["quantity_returned"]
            self.items_table.setItem(r, 0, QTableWidgetItem(item["product_name"]))
            self.items_table.setItem(r, 1, QTableWidgetItem(item["batch_number"]))
            self.items_table.setItem(r, 2, QTableWidgetItem(str(item["quantity_sold"])))
            self.items_table.setItem(r, 3, QTableWidgetItem(str(item["quantity_returned"])))
            self.items_table.setItem(r, 4, QTableWidgetItem(f"Rs. {item['unit_price']/100:.2f}"))

            spin = QSpinBox()
            spin.setRange(0, max(returnable, 0))
            spin.setEnabled(returnable > 0)
            self.items_table.setCellWidget(r, 5, spin)
            self.return_qty_inputs[item["sale_item_id"]] = spin

    def handle_process_return(self):
        if self.current_sale is None:
            QMessageBox.information(self, "No Invoice", "Find an invoice first.")
            return

        items_to_return = []
        for item in self.current_items:
            spin = self.return_qty_inputs[item["sale_item_id"]]
            qty = spin.value()
            if qty > 0:
                items_to_return.append({
                    "sale_item_id": item["sale_item_id"],
                    "product_id": item["product_id"],
                    "batch_id": item["batch_id"],
                    "quantity": qty,
                    "unit_price": item["unit_price"],
                })

        if not items_to_return:
            QMessageBox.information(self, "Nothing Selected", "Set a return quantity for at least one item.")
            return

        reason = self.reason_input.text().strip()
        if not reason:
            QMessageBox.warning(self, "Reason Required", "Please enter a reason for the return.")
            return

        refund_method = self.refund_method_combo.currentText()

        try:
            return_id = process_sale_return(
                sale_id=self.current_sale["id"],
                customer_id=self.current_sale["customer_id"],
                items=items_to_return,
                reason=reason,
                refund_method=refund_method,
                created_by=self.current_user["id"],
            )
        except ValueError as e:
            QMessageBox.critical(self, "Return Failed", str(e))
            return

        # Note: customer credit adjustment for CREDIT refunds is already
        # handled inside get_customer_balance() by reading sale_returns
        # directly -- no separate customer_payments entry needed here
        # (that would double-count it).

        QMessageBox.information(self, "Return Processed", f"Return #{return_id} saved. Stock has been restored.")
        self.reason_input.clear()
        self.handle_search()  # refresh the table to show updated "already returned" counts
        if self.on_return_processed:
            self.on_return_processed()
