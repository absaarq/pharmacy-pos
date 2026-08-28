"""
ui/pos_view.py
The POS/billing screen. Type a product name or scan/type a barcode +
Enter -> results appear -> set quantity -> Add to Cart (stock is
auto-allocated earliest-expiry-first) -> set discount/payment ->
Complete Sale.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QSpinBox, QComboBox,
    QMessageBox, QDoubleSpinBox, QGroupBox, QFormLayout, QFileDialog
)
from PySide6.QtCore import Qt
from database.sales import (
    search_products, get_available_stock, allocate_fefo,
    get_customers, complete_sale
)


class POSView(QWidget):
    def __init__(self, current_user: dict, on_sale_completed=None):
        super().__init__()
        self.current_user = current_user
        self.on_sale_completed = on_sale_completed  # callback to refresh dashboard
        self.search_results = []   # last search_products() result
        self.cart = []             # list of dicts: product_id, name, batch_id, batch_number, qty, unit_price, unit_cost

        root = QHBoxLayout()
        self.setLayout(root)

        # ---------------- LEFT: search + results ----------------
        left = QVBoxLayout()
        search_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Scan barcode or type product name, then Enter...")
        self.search_input.returnPressed.connect(self.do_search)
        search_row.addWidget(self.search_input)
        search_btn = QPushButton("Search")
        search_btn.clicked.connect(self.do_search)
        search_row.addWidget(search_btn)
        left.addLayout(search_row)

        self.results_table = QTableWidget()
        self.results_table.setColumnCount(4)
        self.results_table.setHorizontalHeaderLabels(["Product", "Generic", "Barcode", "Price"])
        self.results_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.results_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.results_table.setEditTriggers(QTableWidget.NoEditTriggers)
        left.addWidget(self.results_table)

        add_row = QHBoxLayout()
        add_row.addWidget(QLabel("Qty:"))
        self.qty_input = QSpinBox()
        self.qty_input.setMinimum(1)
        self.qty_input.setMaximum(100000)
        add_row.addWidget(self.qty_input)
        add_btn = QPushButton("Add to Cart")
        add_btn.setStyleSheet("font-weight: bold;")
        add_btn.clicked.connect(self.add_selected_to_cart)
        add_row.addWidget(add_btn)
        left.addLayout(add_row)

        root.addLayout(left, stretch=3)

        # ---------------- RIGHT: cart + checkout ----------------
        right = QVBoxLayout()
        right.addWidget(QLabel("<b>Cart</b>"))

        self.cart_table = QTableWidget()
        self.cart_table.setColumnCount(6)
        self.cart_table.setHorizontalHeaderLabels(
            ["Product", "Batch", "Qty", "Unit Price", "Line Total", ""])
        self.cart_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.cart_table.setEditTriggers(QTableWidget.NoEditTriggers)
        right.addWidget(self.cart_table)

        # Customer + discount + payment
        form_box = QGroupBox("Checkout")
        form = QFormLayout()

        self.customer_combo = QComboBox()
        self._reload_customers()
        form.addRow("Customer:", self.customer_combo)

        self.discount_input = QDoubleSpinBox()
        self.discount_input.setPrefix("Rs. ")
        self.discount_input.setMaximum(10_000_000)
        self.discount_input.valueChanged.connect(self.recalculate_totals)
        form.addRow("Discount:", self.discount_input)

        self.payment_combo = QComboBox()
        self.payment_combo.addItems(
            ["CASH", "CARD", "BANK TRANSFER", "JAZZCASH", "EASYPAISA", "CREDIT"])
        form.addRow("Payment Method:", self.payment_combo)

        self.received_input = QDoubleSpinBox()
        self.received_input.setPrefix("Rs. ")
        self.received_input.setMaximum(10_000_000)
        self.received_input.valueChanged.connect(self.recalculate_totals)
        form.addRow("Amount Received:", self.received_input)

        form_box.setLayout(form)
        right.addWidget(form_box)

        # Totals display
        totals_box = QGroupBox("Totals")
        totals_layout = QVBoxLayout()
        self.subtotal_label = QLabel("Subtotal: Rs. 0.00")
        self.total_label = QLabel("Total: Rs. 0.00")
        self.total_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        self.change_label = QLabel("Change: Rs. 0.00")
        totals_layout.addWidget(self.subtotal_label)
        totals_layout.addWidget(self.total_label)
        totals_layout.addWidget(self.change_label)
        totals_box.setLayout(totals_layout)
        right.addWidget(totals_box)

        complete_btn = QPushButton("Complete Sale")
        complete_btn.setStyleSheet(
            "background-color:#16a34a; color:white; font-weight:bold; padding:10px; font-size:14px;")
        complete_btn.clicked.connect(self.handle_complete_sale)
        right.addWidget(complete_btn)

        clear_btn = QPushButton("Clear Cart")
        clear_btn.clicked.connect(self.clear_cart)
        right.addWidget(clear_btn)

        root.addLayout(right, stretch=2)

    # ---------------- search ----------------
    def do_search(self):
        query = self.search_input.text().strip()
        if not query:
            return
        self.search_results = search_products(query)
        self.results_table.setRowCount(len(self.search_results))
        for r, p in enumerate(self.search_results):
            self.results_table.setItem(r, 0, QTableWidgetItem(p["name"]))
            self.results_table.setItem(r, 1, QTableWidgetItem(p["generic_name"] or "-"))
            self.results_table.setItem(r, 2, QTableWidgetItem(p["barcode"] or "-"))
            self.results_table.setItem(r, 3, QTableWidgetItem(f"Rs. {p['retail_price']/100:.2f}"))

        # Barcode-scanner behavior: exact single barcode match -> auto add 1 and clear search
        if len(self.search_results) == 1 and self.search_results[0]["barcode"] == query:
            self.results_table.selectRow(0)
            self.qty_input.setValue(1)
            self.add_selected_to_cart()
            self.search_input.clear()

    # ---------------- cart ----------------
    def add_selected_to_cart(self):
        selected = self.results_table.currentRow()
        if selected < 0 or selected >= len(self.search_results):
            QMessageBox.information(self, "Select a product", "Please select a product from the results first.")
            return

        product = self.search_results[selected]
        qty = self.qty_input.value()

        available = get_available_stock(product["id"])
        if available < qty:
            QMessageBox.warning(
                self, "Insufficient Stock",
                f"Only {available} unit(s) of {product['name']} available (non-expired stock)."
            )
            return

        allocation = allocate_fefo(product["id"], qty)
        for alloc in allocation:
            self.cart.append({
                "product_id": product["id"],
                "name": product["name"],
                "batch_id": alloc["batch_id"],
                "batch_number": alloc["batch_number"],
                "quantity": alloc["qty"],
                "unit_price": product["retail_price"],
                "unit_cost": alloc["unit_cost"],
            })

        self.refresh_cart_table()

    def refresh_cart_table(self):
        self.cart_table.setRowCount(len(self.cart))
        for r, item in enumerate(self.cart):
            line_total = item["quantity"] * item["unit_price"]
            self.cart_table.setItem(r, 0, QTableWidgetItem(item["name"]))
            self.cart_table.setItem(r, 1, QTableWidgetItem(item["batch_number"]))
            self.cart_table.setItem(r, 2, QTableWidgetItem(str(item["quantity"])))
            self.cart_table.setItem(r, 3, QTableWidgetItem(f"Rs. {item['unit_price']/100:.2f}"))
            self.cart_table.setItem(r, 4, QTableWidgetItem(f"Rs. {line_total/100:.2f}"))

            remove_btn = QPushButton("Remove")
            remove_btn.clicked.connect(lambda checked=False, idx=r: self.remove_cart_row(idx))
            self.cart_table.setCellWidget(r, 5, remove_btn)

        self.recalculate_totals()

    def remove_cart_row(self, idx):
        del self.cart[idx]
        self.refresh_cart_table()

    def clear_cart(self):
        self.cart = []
        self.discount_input.setValue(0)
        self.received_input.setValue(0)
        self.refresh_cart_table()

    # ---------------- totals ----------------
    def recalculate_totals(self):
        subtotal = sum(item["quantity"] * item["unit_price"] for item in self.cart)
        discount_paisa = int(round(self.discount_input.value() * 100))
        total = max(subtotal - discount_paisa, 0)
        received_paisa = int(round(self.received_input.value() * 100))
        change = max(received_paisa - total, 0)

        self.subtotal_label.setText(f"Subtotal: Rs. {subtotal/100:,.2f}")
        self.total_label.setText(f"Total: Rs. {total/100:,.2f}")
        self.change_label.setText(f"Change: Rs. {change/100:,.2f}")

    def _reload_customers(self):
        self.customer_combo.clear()
        for c in get_customers():
            self.customer_combo.addItem(c["name"], userData=c["id"])

    # ---------------- checkout ----------------
    def handle_complete_sale(self):
        if not self.cart:
            QMessageBox.information(self, "Empty Cart", "Add at least one item before completing the sale.")
            return

        discount_paisa = int(round(self.discount_input.value() * 100))
        total = max(sum(i["quantity"] * i["unit_price"] for i in self.cart) - discount_paisa, 0)
        received_paisa = int(round(self.received_input.value() * 100))
        payment_method = self.payment_combo.currentText()

        from database.permissions import max_discount_percent
        subtotal = sum(i["quantity"] * i["unit_price"] for i in self.cart)
        allowed_discount = max_discount_percent(self.current_user.get("role", "CASHIER"), subtotal)
        if discount_paisa > allowed_discount:
            QMessageBox.warning(
                self, "Discount Too High",
                f"Your role can discount at most Rs. {allowed_discount/100:,.2f} on this sale.\n"
                f"Ask a manager to apply a larger discount."
            )
            return

        if payment_method != "CREDIT" and received_paisa < total:
            QMessageBox.warning(self, "Insufficient Payment",
                                 "Amount received is less than the total due.")
            return

        customer_id = self.customer_combo.currentData()

        try:
            invoice_number = complete_sale(
                cart_items=self.cart,
                customer_id=customer_id,
                cashier_id=self.current_user["id"],
                discount_paisa=discount_paisa,
                payment_method=payment_method,
                amount_received_paisa=received_paisa,
            )
        except ValueError as e:
            QMessageBox.critical(self, "Sale Failed", str(e))
            return

        self.clear_cart()
        if self.on_sale_completed:
            self.on_sale_completed()

        self.offer_receipt(invoice_number, total)

    def offer_receipt(self, invoice_number, total):
        box = QMessageBox(self)
        box.setWindowTitle("Sale Completed")
        box.setText(f"Invoice {invoice_number} saved successfully.\nTotal: Rs. {total/100:,.2f}")
        print_btn = box.addButton("Print / Save Receipt", QMessageBox.AcceptRole)
        box.addButton("Close", QMessageBox.RejectRole)
        box.exec()

        if box.clickedButton() == print_btn:
            self.save_and_open_receipt(invoice_number)

    def save_and_open_receipt(self, invoice_number):
        from database.receipt import generate_receipt_pdf
        default_name = f"{invoice_number}.pdf"
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save Receipt", default_name, "PDF Files (*.pdf)")
        if not file_path:
            return
        try:
            generate_receipt_pdf(invoice_number, file_path)
        except Exception as e:
            QMessageBox.critical(self, "Could Not Generate Receipt", str(e))
            return

        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(file_path))
