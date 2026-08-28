"""
ui/main_window.py
The shell of the whole app: sidebar on the left, page content on the
right (QStackedWidget). The sidebar only shows pages the logged-in
user's role is allowed to open (see database/permissions.py) --
everything else is simply absent, not just disabled.
"""
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QPushButton,
    QStackedWidget, QLabel
)
from PySide6.QtCore import Qt
from ui.dashboard import DashboardWidget
from ui.products_view import ProductsView
from ui.pos_view import POSView
from ui.suppliers_view import SuppliersView
from ui.purchase_entry_view import PurchaseEntryView
from ui.customers_view import CustomersView
from ui.sales_return_view import SalesReturnView
from ui.expenses_view import ExpensesView
from ui.accounting_view import AccountingView
from ui.reports_view import ReportsView
from ui.users_view import UsersView
from ui.audit_log_view import AuditLogView
from ui.backup_view import BackupView
from ui.inventory_view import InventoryView
from ui.expiry_view import ExpiryView
from ui.purchase_return_view import PurchaseReturnView
from ui.product_management_view import ProductManagementView
from ui.settings_view import SettingsView
from database.permissions import ROLE_PAGE_ACCESS
from database.auth import log_action

NAV_ITEMS = [
    "Dashboard", "POS", "Products", "Manage Products", "Inventory", "Expiry Management",
    "Purchases", "Suppliers", "Customers", "Sales Returns",
    "Purchase Returns", "Expenses", "Accounting", "Reports",
    "Users", "Audit Log", "Settings", "Backup & Restore",
]

NAV_ICONS = {
    "Dashboard": "\U0001F4CA", "POS": "\U0001F6D2", "Products": "\U0001F48A",
    "Inventory": "\U0001F4E6", "Expiry Management": "\u23F3", "Purchases": "\U0001F69A",
    "Suppliers": "\U0001F3E2", "Customers": "\U0001F465", "Sales Returns": "\u21A9\uFE0F",
    "Purchase Returns": "\u21A9\uFE0F", "Expenses": "\U0001F4B8", "Accounting": "\U0001F4D2",
    "Reports": "\U0001F4C8", "Users": "\U0001F464", "Audit Log": "\U0001F4CB",
    "Settings": "\u2699\uFE0F", "Backup & Restore": "\U0001F4BE",
}


class PlaceholderPage(QWidget):
    """Shown for modules not built yet, so nothing in the nav is a dead click."""
    def __init__(self, name):
        super().__init__()
        layout = QVBoxLayout()
        label = QLabel(f"{name}\n\nThis module is planned but not built yet \u2014 next phase.")
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet("font-size: 16px; color: #888;")
        layout.addWidget(label)
        self.setLayout(layout)


class MainWindow(QMainWindow):
    def __init__(self, current_user: dict):
        super().__init__()
        self.current_user = current_user
        self.allowed_pages = ROLE_PAGE_ACCESS.get(current_user["role"], set())
        self.setWindowTitle(f"Pharmacy POS \u2014 Logged in as {current_user['full_name']} ({current_user['role']})")
        self.resize(1100, 700)

        log_action(current_user["id"], "LOGIN", f"role={current_user['role']}")

        central = QWidget()
        root_layout = QHBoxLayout()
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        central.setLayout(root_layout)
        self.setCentralWidget(central)

        # ---- Sidebar ----
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)
        sidebar_layout = QVBoxLayout()
        sidebar_layout.setContentsMargins(0, 10, 0, 10)
        sidebar_layout.setSpacing(2)
        sidebar.setLayout(sidebar_layout)

        brand_label = QLabel("\U0001F48A  Pharmacy POS")
        brand_label.setObjectName("SidebarBrand")
        sidebar_layout.addWidget(brand_label)

        role_label = QLabel(f"{current_user['full_name']}\n{current_user['role']}")
        role_label.setObjectName("SidebarUser")
        sidebar_layout.addWidget(role_label)

        self.stack = QStackedWidget()
        self.dashboard_widget = DashboardWidget(current_user)
        self.products_widget = ProductsView(current_user)
        self.pos_widget = POSView(current_user, on_sale_completed=self._on_sale_completed)
        self.suppliers_widget = SuppliersView(current_user)
        self.purchase_entry_widget = PurchaseEntryView(current_user, on_purchase_saved=self._on_purchase_saved)
        self.customers_widget = CustomersView(current_user)
        self.sales_return_widget = SalesReturnView(current_user, on_return_processed=self._on_return_processed)
        self.expenses_widget = ExpensesView(current_user, on_expense_saved=self._on_expense_saved)
        self.accounting_widget = AccountingView(current_user)
        self.reports_widget = ReportsView(current_user)
        self.users_widget = UsersView(current_user)
        self.audit_log_widget = AuditLogView(current_user)
        self.backup_widget = BackupView(current_user)
        self.inventory_widget = InventoryView(current_user, on_stock_changed=self._on_stock_changed)
        self.expiry_widget = ExpiryView(current_user)
        self.purchase_return_widget = PurchaseReturnView(current_user, on_return_processed=self._on_purchase_return_processed)
        self.product_management_widget = ProductManagementView(current_user, on_product_changed=self._on_product_changed)
        self.settings_widget = SettingsView(current_user)

        self.pages = {
            "Dashboard": self.dashboard_widget,
            "Products": self.products_widget,
            "Manage Products": self.product_management_widget,
            "Settings": self.settings_widget,
            "POS": self.pos_widget,
            "Suppliers": self.suppliers_widget,
            "Purchases": self.purchase_entry_widget,
            "Customers": self.customers_widget,
            "Sales Returns": self.sales_return_widget,
            "Expenses": self.expenses_widget,
            "Accounting": self.accounting_widget,
            "Reports": self.reports_widget,
            "Users": self.users_widget,
            "Audit Log": self.audit_log_widget,
            "Backup & Restore": self.backup_widget,
            "Inventory": self.inventory_widget,
            "Expiry Management": self.expiry_widget,
            "Purchase Returns": self.purchase_return_widget,
        }
        for name in NAV_ITEMS:
            if name not in self.pages:
                self.pages[name] = PlaceholderPage(name)

        # Only build a sidebar button for pages this role is allowed to open.
        self.visible_nav_items = [n for n in NAV_ITEMS if n in self.allowed_pages]
        self.nav_buttons = {}
        for name in self.visible_nav_items:
            icon = NAV_ICONS.get(name, "\u2022")
            btn = QPushButton(f"{icon}   {name}")
            btn.setObjectName("NavButton")
            btn.clicked.connect(lambda checked=False, n=name: self.switch_page(n))
            sidebar_layout.addWidget(btn)
            self.nav_buttons[name] = btn
        sidebar_layout.addStretch()

        for page in self.pages.values():
            self.stack.addWidget(page)

        root_layout.addWidget(sidebar)
        root_layout.addWidget(self.stack, stretch=1)

        self.switch_page("Dashboard")

    def switch_page(self, name):
        # Defensive check: even if something tried to navigate to a page
        # this role can't see, refuse silently rather than showing it.
        if name not in self.allowed_pages:
            return

        for btn_name, btn in self.nav_buttons.items():
            btn.setObjectName("NavButtonActive" if btn_name == name else "NavButton")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        page = self.pages[name]
        self.stack.setCurrentWidget(page)
        # Refresh live data whenever the user navigates back to these pages
        if name == "Dashboard":
            self.dashboard_widget.refresh()
        elif name == "Products":
            self.products_widget.refresh()
        elif name == "Suppliers":
            self.suppliers_widget.refresh()
        elif name == "Purchases":
            self.purchase_entry_widget.refresh()
        elif name == "Customers":
            self.customers_widget.refresh()
        elif name == "Expenses":
            self.expenses_widget.refresh()
        elif name == "Accounting":
            self.accounting_widget.refresh()
        elif name == "Users":
            self.users_widget.refresh()
        elif name == "Audit Log":
            self.audit_log_widget.refresh()
        elif name == "Inventory":
            self.inventory_widget.refresh()
        elif name == "Expiry Management":
            self.expiry_widget.refresh()
        elif name == "Purchase Returns":
            self.purchase_return_widget.refresh()
        elif name == "Manage Products":
            self.product_management_widget.refresh()
        elif name == "Settings":
            self.settings_widget.refresh()

    def _on_stock_changed(self):
        """Called by InventoryView after a manual adjustment or write-off."""
        self.dashboard_widget.refresh()
        self.products_widget.refresh()
        self.expiry_widget.refresh()

    def _on_purchase_return_processed(self):
        """Called by PurchaseReturnView after a return to a supplier is saved."""
        self.dashboard_widget.refresh()
        self.products_widget.refresh()
        self.suppliers_widget.refresh()
        self.accounting_widget.refresh()

    def _on_product_changed(self):
        """Called after a product is created, deactivated, or demo data
        is wiped -- refreshes everywhere a product list/dropdown appears."""
        self.dashboard_widget.refresh()
        self.products_widget.refresh()
        self.expiry_widget.refresh()
        self.purchase_entry_widget.refresh()  # reloads its product dropdown

    def _on_expense_saved(self):
        """Expenses affect today's net profit on the dashboard and the
        Accounting page's cash summary -- refresh both."""
        self.dashboard_widget.refresh()
        self.accounting_widget.refresh()

    def _on_sale_completed(self):
        """Called by POSView right after a sale is saved -- keeps the
        dashboard and product/batch stock numbers honest immediately,
        not just next time those pages happen to be opened."""
        self.dashboard_widget.refresh()
        self.products_widget.refresh()
        self.customers_widget.refresh()
        self.accounting_widget.refresh()
        self.expiry_widget.refresh()

    def _on_purchase_saved(self):
        """Called by PurchaseEntryView right after a purchase is saved --
        new/updated batches should show up everywhere immediately."""
        self.dashboard_widget.refresh()
        self.products_widget.refresh()
        self.suppliers_widget.refresh()
        self.accounting_widget.refresh()
        self.expiry_widget.refresh()

    def _on_return_processed(self):
        """Called by SalesReturnView right after a return is saved --
        stock and customer credit both may have changed."""
        self.dashboard_widget.refresh()
        self.products_widget.refresh()
        self.customers_widget.refresh()
        self.accounting_widget.refresh()
