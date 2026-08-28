"""
database/schema.py
Creates every table the app needs. Run this once (main.py does it
automatically on first launch) to build pharmacy.db from scratch.

IMPORTANT MONEY-HANDLING DECISION:
All prices/amounts are stored as INTEGER PAISA (1 Rupee = 100 paisa),
never as REAL/float. Floats cannot represent money exactly (0.1 + 0.2
!= 0.3 in floating point), which is exactly the kind of bug that
causes tills not to balance. We store integers and divide by 100 only
when displaying to the user. This satisfies business rule #20
(decimal-safe calculations).
"""
from database.db import get_connection

SCHEMA_SQL = """
-- ============ USERS & ROLES ============
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('ADMIN', 'MANAGER', 'CASHIER')),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============ CATALOG ============
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS companies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    generic_name TEXT,
    company_id INTEGER REFERENCES companies(id),
    category_id INTEGER REFERENCES categories(id),
    dosage_form TEXT,           -- tablet, syrup, injection...
    strength TEXT,              -- e.g. "500mg"
    pack_size TEXT,
    barcode TEXT UNIQUE,
    sku TEXT UNIQUE,
    retail_price INTEGER NOT NULL DEFAULT 0,     -- paisa, current default sale price
    wholesale_price INTEGER NOT NULL DEFAULT 0,  -- paisa
    min_stock_level INTEGER NOT NULL DEFAULT 10,
    prescription_required INTEGER NOT NULL DEFAULT 0,
    restricted INTEGER NOT NULL DEFAULT 0,
    shelf_location TEXT,
    image_path TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Each row = one physical batch of stock for a product.
-- A product can have MANY batch rows -- this is how we support
-- "same medicine, different expiry/cost" (spec section 4).
CREATE TABLE IF NOT EXISTS batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id),
    batch_number TEXT NOT NULL,
    supplier_id INTEGER REFERENCES suppliers(id),
    manufacturing_date TEXT,
    expiry_date TEXT NOT NULL,           -- 'YYYY-MM-DD', used for FEFO + alerts
    purchase_price INTEGER NOT NULL,     -- paisa, cost for THIS batch specifically
    quantity INTEGER NOT NULL DEFAULT 0, -- current stock remaining in this batch
    status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','EXPIRED','DAMAGED','SOLD_OUT')),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(product_id, batch_number)
);

-- ============ PARTIES ============
CREATE TABLE IF NOT EXISTS suppliers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    company TEXT,
    phone TEXT,
    address TEXT,
    email TEXT,
    ntn_strn TEXT,
    opening_balance INTEGER NOT NULL DEFAULT 0,  -- paisa, payable
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT,
    address TEXT,
    opening_balance INTEGER NOT NULL DEFAULT 0,  -- paisa, receivable/credit
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Ad-hoc payments a customer makes against their outstanding credit.
CREATE TABLE IF NOT EXISTS customer_payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    amount INTEGER NOT NULL,  -- paisa
    payment_date TEXT NOT NULL DEFAULT (date('now')),
    note TEXT,
    created_by INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============ SALES ============
CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_number TEXT UNIQUE NOT NULL,
    customer_id INTEGER REFERENCES customers(id),
    cashier_id INTEGER NOT NULL REFERENCES users(id),
    subtotal INTEGER NOT NULL,           -- paisa
    discount INTEGER NOT NULL DEFAULT 0, -- paisa
    total INTEGER NOT NULL,              -- paisa
    amount_received INTEGER NOT NULL DEFAULT 0,
    change_given INTEGER NOT NULL DEFAULT 0,
    payment_method TEXT NOT NULL DEFAULT 'CASH',
    status TEXT NOT NULL DEFAULT 'COMPLETED' CHECK(status IN ('COMPLETED','HELD','VOID')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sale_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id INTEGER NOT NULL REFERENCES sales(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    quantity INTEGER NOT NULL,
    unit_price INTEGER NOT NULL,      -- paisa, price actually sold at
    unit_cost INTEGER NOT NULL,       -- paisa, snapshot of batch purchase_price for profit calc
    line_total INTEGER NOT NULL       -- paisa
);

-- ============ SALES RETURNS ============
CREATE TABLE IF NOT EXISTS sale_returns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id INTEGER NOT NULL REFERENCES sales(id),
    customer_id INTEGER REFERENCES customers(id),
    reason TEXT,
    refund_method TEXT NOT NULL CHECK(refund_method IN ('CASH','CREDIT')),
    refund_amount INTEGER NOT NULL,  -- paisa
    created_by INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sale_return_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_return_id INTEGER NOT NULL REFERENCES sale_returns(id),
    sale_item_id INTEGER NOT NULL REFERENCES sale_items(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    quantity INTEGER NOT NULL,
    unit_price INTEGER NOT NULL,
    line_total INTEGER NOT NULL
);

-- ============ PURCHASES ============
CREATE TABLE IF NOT EXISTS purchases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
    supplier_invoice_number TEXT,
    purchase_date TEXT NOT NULL DEFAULT (date('now')),
    total INTEGER NOT NULL,          -- paisa
    paid_amount INTEGER NOT NULL DEFAULT 0,
    created_by INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS purchase_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_id INTEGER NOT NULL REFERENCES purchases(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    batch_id INTEGER REFERENCES batches(id),
    quantity INTEGER NOT NULL,
    bonus_quantity INTEGER NOT NULL DEFAULT 0,
    purchase_price INTEGER NOT NULL,   -- paisa
    discount INTEGER NOT NULL DEFAULT 0,
    line_total INTEGER NOT NULL
);

-- Ad-hoc payments made to a supplier later (separate from the
-- paid_amount captured at the moment of a purchase).
CREATE TABLE IF NOT EXISTS supplier_payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
    amount INTEGER NOT NULL,   -- paisa
    payment_date TEXT NOT NULL DEFAULT (date('now')),
    note TEXT,
    created_by INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Ad-hoc payments received from a customer (reduces their credit balance).
CREATE TABLE IF NOT EXISTS customer_payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    amount INTEGER NOT NULL,   -- paisa
    payment_date TEXT NOT NULL DEFAULT (date('now')),
    note TEXT,
    created_by INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============ SALE RETURNS ============
CREATE TABLE IF NOT EXISTS sale_returns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id INTEGER NOT NULL REFERENCES sales(id),
    customer_id INTEGER REFERENCES customers(id),
    reason TEXT,
    refund_amount INTEGER NOT NULL,   -- paisa
    refund_method TEXT NOT NULL CHECK(refund_method IN ('CASH','CREDIT')),
    created_by INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sale_return_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_return_id INTEGER NOT NULL REFERENCES sale_returns(id),
    sale_item_id INTEGER NOT NULL REFERENCES sale_items(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    quantity INTEGER NOT NULL,
    unit_price INTEGER NOT NULL,
    line_total INTEGER NOT NULL
);

-- ============ EXPENSES ============
CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    description TEXT,
    amount INTEGER NOT NULL,  -- paisa
    payment_method TEXT DEFAULT 'CASH',
    expense_date TEXT NOT NULL DEFAULT (date('now')),
    created_by INTEGER REFERENCES users(id)
);

-- ============ PURCHASE RETURNS ============
CREATE TABLE IF NOT EXISTS purchase_returns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_id INTEGER REFERENCES purchases(id),
    supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
    reason TEXT,
    refund_amount INTEGER NOT NULL,   -- paisa, credited back against what we owe the supplier
    created_by INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS purchase_return_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_return_id INTEGER NOT NULL REFERENCES purchase_returns(id),
    purchase_item_id INTEGER REFERENCES purchase_items(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    quantity INTEGER NOT NULL,
    purchase_price INTEGER NOT NULL,
    line_total INTEGER NOT NULL
);

-- ============ STOCK ADJUSTMENTS ============
CREATE TABLE IF NOT EXISTS stock_adjustments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL REFERENCES batches(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    adjustment_type TEXT NOT NULL CHECK(adjustment_type IN ('DAMAGED','LOST','FOUND','CORRECTION','EXPIRED_WRITEOFF')),
    quantity_change INTEGER NOT NULL,  -- negative = stock removed, positive = stock added
    reason TEXT,
    created_by INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============ CASH CLOSING ============
CREATE TABLE IF NOT EXISTS cash_closings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    closing_date TEXT UNIQUE NOT NULL,
    opening_cash INTEGER NOT NULL DEFAULT 0,      -- paisa
    computed_closing_cash INTEGER NOT NULL,       -- paisa, what the system calculates it should be
    actual_closing_cash INTEGER NOT NULL,         -- paisa, what was actually counted in the drawer
    notes TEXT,
    created_by INTEGER REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============ SETTINGS (single-row key/value) ============
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);

-- ============ AUDIT LOG ============
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    action TEXT NOT NULL,
    details TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_batches_expiry ON batches(expiry_date);
CREATE INDEX IF NOT EXISTS idx_batches_product ON batches(product_id);
CREATE INDEX IF NOT EXISTS idx_products_barcode ON products(barcode);
CREATE INDEX IF NOT EXISTS idx_sales_date ON sales(created_at);
"""


def initialize_database():
    """Creates every table if it doesn't already exist. Safe to call every launch."""
    conn = get_connection()
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    conn.close()


if __name__ == "__main__":
    initialize_database()
    print("Database schema created at:", __file__)
