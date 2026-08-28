"""
database/products.py
Creating and managing the product catalog itself -- this is the piece
that was missing before: Purchases can only add STOCK to a product
that already exists, so you need this to create the product record
itself first (e.g. "Panadol 500mg Tablet") before you can ever
receive a batch of it.
"""
from database.db import get_connection


def get_or_create_category(name: str) -> int:
    if not name.strip():
        return None
    conn = get_connection()
    conn.execute("INSERT OR IGNORE INTO categories (name) VALUES (?)", (name.strip(),))
    conn.commit()
    row = conn.execute("SELECT id FROM categories WHERE name=?", (name.strip(),)).fetchone()
    conn.close()
    return row["id"] if row else None


def get_or_create_company(name: str) -> int:
    if not name.strip():
        return None
    conn = get_connection()
    conn.execute("INSERT OR IGNORE INTO companies (name) VALUES (?)", (name.strip(),))
    conn.commit()
    row = conn.execute("SELECT id FROM companies WHERE name=?", (name.strip(),)).fetchone()
    conn.close()
    return row["id"] if row else None


def create_product(name, generic_name="", company_name="", category_name="",
                    dosage_form="", strength="", pack_size="", barcode="", sku="",
                    retail_price_paisa=0, wholesale_price_paisa=0, min_stock_level=10,
                    prescription_required=False, restricted=False, shelf_location=""):
    if not name.strip():
        raise ValueError("Product name is required.")

    company_id = get_or_create_company(company_name) if company_name.strip() else None
    category_id = get_or_create_category(category_name) if category_name.strip() else None

    conn = get_connection()
    try:
        # UNIQUE constraints on barcode/sku -- empty string would collide
        # across products, so store NULL instead when left blank.
        cur = conn.execute("""
            INSERT INTO products (name, generic_name, company_id, category_id, dosage_form,
                                   strength, pack_size, barcode, sku, retail_price,
                                   wholesale_price, min_stock_level, prescription_required,
                                   restricted, shelf_location)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (name.strip(), generic_name.strip() or None, company_id, category_id,
              dosage_form.strip() or None, strength.strip() or None, pack_size.strip() or None,
              barcode.strip() or None, sku.strip() or None, retail_price_paisa, wholesale_price_paisa,
              min_stock_level, int(prescription_required), int(restricted), shelf_location.strip() or None))
        conn.commit()
        return cur.lastrowid
    except Exception as e:
        conn.rollback()
        if "UNIQUE constraint failed: products.barcode" in str(e):
            raise ValueError(f"Barcode '{barcode}' is already used by another product.")
        if "UNIQUE constraint failed: products.sku" in str(e):
            raise ValueError(f"SKU '{sku}' is already used by another product.")
        raise
    finally:
        conn.close()


def deactivate_product(product_id: int):
    """Soft delete -- keeps all historical sales/purchase records intact
    (business rule: never permanently delete financial history), just
    hides it from new sales/purchases going forward."""
    conn = get_connection()
    conn.execute("UPDATE products SET is_active=0 WHERE id=?", (product_id,))
    conn.commit()
    conn.close()


def reactivate_product(product_id: int):
    conn = get_connection()
    conn.execute("UPDATE products SET is_active=1 WHERE id=?", (product_id,))
    conn.commit()
    conn.close()


def get_all_products_full(include_inactive=True):
    conn = get_connection()
    query = """
        SELECT p.*, c.name AS company_name, cat.name AS category_name,
               COALESCE(SUM(b.quantity), 0) AS total_stock
        FROM products p
        LEFT JOIN companies c ON c.id = p.company_id
        LEFT JOIN categories cat ON cat.id = p.category_id
        LEFT JOIN batches b ON b.product_id = p.id AND b.status = 'ACTIVE'
    """
    if not include_inactive:
        query += " WHERE p.is_active = 1"
    query += " GROUP BY p.id ORDER BY p.name"
    rows = conn.execute(query).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def wipe_demo_data(created_by: int):
    """
    Removes ALL products, batches, and every transaction that touches
    them (sales, purchases, returns, adjustments) so you can start with
    a completely clean product catalog of your own. Suppliers,
    customers, expenses, and cash closings are left alone since those
    aren't demo-specific. User accounts are never touched.

    This does NOT touch license.lic, users, or app settings -- only
    the product/inventory/transaction data.
    """
    conn = get_connection()
    try:
        # Children first, to satisfy foreign key relationships.
        for table in [
            "sale_return_items", "sale_returns",
            "purchase_return_items", "purchase_returns",
            "sale_items", "sales",
            "purchase_items", "purchases",
            "stock_adjustments",
            "batches",
            "products",
        ]:
            conn.execute(f"DELETE FROM {table}")
        conn.commit()

        from database.auth import log_action
        log_action(created_by, "DEMO_DATA_WIPED", "All products/batches/sales/purchases cleared.")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
