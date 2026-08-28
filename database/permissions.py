"""
database/permissions.py
One place that defines what each role can see and do. Both the
sidebar (which pages even show up) and individual screens (e.g.
hiding profit numbers from a cashier) read from this same table, so
there's exactly one definition of "what a cashier can do" to keep
consistent -- not scattered role-checks that can drift out of sync.
"""

# Which sidebar pages each role can open at all.
ROLE_PAGE_ACCESS = {
    "ADMIN": {
        "Dashboard", "POS", "Products", "Manage Products", "Inventory", "Expiry Management",
        "Purchases", "Suppliers", "Customers", "Sales Returns",
        "Purchase Returns", "Expenses", "Accounting", "Reports",
        "Users", "Audit Log", "Settings", "Backup & Restore",
    },
    "MANAGER": {
        "Dashboard", "POS", "Products", "Manage Products", "Inventory", "Expiry Management",
        "Purchases", "Suppliers", "Customers", "Sales Returns",
        "Purchase Returns", "Expenses", "Accounting", "Reports",
    },
    "CASHIER": {
        "Dashboard", "POS", "Products", "Customers", "Sales Returns",
    },
}

# Cashiers can still give a discount at the register, but can't
# undercut the pharmacy's margin without a manager's say-so.
CASHIER_MAX_DISCOUNT_PERCENT = 10

# Which roles are allowed to see cost/profit figures (purchase price,
# margins, net profit) -- a cashier ringing up sales doesn't need to
# see what the pharmacy pays for stock.
ROLES_CAN_VIEW_PROFIT = {"ADMIN", "MANAGER"}
ROLES_CAN_VIEW_PURCHASE_PRICE = {"ADMIN", "MANAGER"}

# Only an Admin manages other users' accounts or touches backups.
ROLES_CAN_MANAGE_USERS = {"ADMIN"}
ROLES_CAN_BACKUP_RESTORE = {"ADMIN"}


def can_access_page(role: str, page_name: str) -> bool:
    return page_name in ROLE_PAGE_ACCESS.get(role, set())


def can_view_profit(role: str) -> bool:
    return role in ROLES_CAN_VIEW_PROFIT


def can_view_purchase_price(role: str) -> bool:
    return role in ROLES_CAN_VIEW_PURCHASE_PRICE


def can_manage_users(role: str) -> bool:
    return role in ROLES_CAN_MANAGE_USERS


def can_backup_restore(role: str) -> bool:
    return role in ROLES_CAN_BACKUP_RESTORE


def max_discount_percent(role: str, subtotal_paisa: int) -> int:
    """Returns the maximum discount (in paisa) this role can apply to a sale."""
    if role in ("ADMIN", "MANAGER"):
        return subtotal_paisa  # effectively unlimited
    return int(subtotal_paisa * CASHIER_MAX_DISCOUNT_PERCENT / 100)
