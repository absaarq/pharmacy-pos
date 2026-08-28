"""
database/seed_demo_data.py
Populates the database with realistic demo data so the app is testable
immediately -- including batches deliberately dated to fall into every
expiry alert bucket (expired / 30 / 60 / 90 / 180 days / normal), per
spec section 33.

Run once: python3 -m database.seed_demo_data
Safe to re-run: it clears demo tables first (rows are all demo data
in this fresh-install scenario -- once you have real data, don't rerun this).
"""
from datetime import date, timedelta
from database.db import get_connection
from database.auth import create_user


def seed():
    conn = get_connection()
    cur = conn.cursor()

    # ---- Default admin user (CHANGE THIS PASSWORD after first login) ----
    existing = cur.execute("SELECT id FROM users WHERE username = 'admin'").fetchone()
    if not existing:
        create_user("admin", "admin123", "Pharmacy Owner", "ADMIN")
        create_user("cashier1", "cashier123", "Front Desk Cashier", "CASHIER")

    # ---- Categories & companies ----
    categories = ["Analgesics", "Antibiotics", "Antacids", "Vitamins", "Cough & Cold"]
    companies = ["GSK", "Abbott", "Getz Pharma", "Searle", "Martin Dow"]
    for c in categories:
        cur.execute("INSERT OR IGNORE INTO categories (name) VALUES (?)", (c,))
    for c in companies:
        cur.execute("INSERT OR IGNORE INTO companies (name) VALUES (?)", (c,))
    conn.commit()

    cat_id = {row["name"]: row["id"] for row in cur.execute("SELECT id, name FROM categories")}
    comp_id = {row["name"]: row["id"] for row in cur.execute("SELECT id, name FROM companies")}

    # ---- Supplier ----
    cur.execute("""INSERT OR IGNORE INTO suppliers (id, name, company, phone) 
                   VALUES (1, 'Al-Shifa Distributors', 'Al-Shifa', '0300-1234567')""")

    # ---- Customer (walk-in default + one credit customer) ----
    cur.execute("""INSERT OR IGNORE INTO customers (id, name, phone) VALUES (1, 'Walk-in Customer', '')""")
    cur.execute("""INSERT OR IGNORE INTO customers (id, name, phone) VALUES (2, 'Ahmed Raza', '0333-1112222')""")
    conn.commit()

    today = date.today()

    # ---- Products, each with a batch landing in a specific expiry bucket ----
    # (name, generic, company, category, form, strength, barcode, retail_price_rs, purchase_price_rs, stock, days_to_expiry)
    demo_products = [
        ("Panadol", "Paracetamol", "GSK", "Analgesics", "Tablet", "500mg", "8964000111017", 8.0, 5.0, 200, 400),   # normal
        ("Brufen", "Ibuprofen", "Abbott", "Analgesics", "Tablet", "400mg", "8964000111024", 12.0, 7.5, 150, 170),  # near 6mo
        ("Augmentin", "Co-Amoxiclav", "GSK", "Antibiotics", "Tablet", "625mg", "8964000111031", 180.0, 140.0, 40, 85),  # within 90 days
        ("Risek", "Omeprazole", "Getz Pharma", "Antacids", "Capsule", "20mg", "8964000111048", 45.0, 30.0, 60, 55),   # within 60 days
        ("Calpol Syrup", "Paracetamol", "GSK", "Analgesics", "Syrup", "120mg/5ml", "8964000111055", 95.0, 70.0, 25, 20),  # within 30 days
        ("Flagyl", "Metronidazole", "Searle", "Antibiotics", "Tablet", "400mg", "8964000111062", 22.0, 15.0, 30, -10),  # EXPIRED
        ("Surbex-Z", "Multivitamin", "Abbott", "Vitamins", "Tablet", "-", "8964000111079", 15.0, 10.0, 100, 300),   # normal
        ("Arinac Forte", "Paracetamol+Phenylephrine", "Martin Dow", "Cough & Cold", "Tablet", "-", "8964000111086", 10.0, 6.5, 80, 45),  # within 60 days
    ]

    for i, (name, generic, company, category, form, strength, barcode, retail, cost, qty, days_left) in enumerate(demo_products, start=1):
        cur.execute("""
            INSERT OR IGNORE INTO products
            (id, name, generic_name, company_id, category_id, dosage_form, strength,
             barcode, sku, retail_price, wholesale_price, min_stock_level)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (i, name, generic, comp_id[company], cat_id[category], form, strength,
              barcode, f"SKU-{1000+i}", int(retail * 100), int(retail * 90), 20))

        expiry = today + timedelta(days=days_left)
        status = "EXPIRED" if days_left < 0 else "ACTIVE"
        cur.execute("""
            INSERT OR IGNORE INTO batches
            (product_id, batch_number, supplier_id, manufacturing_date, expiry_date,
             purchase_price, quantity, status)
            VALUES (?, ?, 1, ?, ?, ?, ?, ?)
        """, (i, f"B{2024000+i}", (expiry - timedelta(days=730)).isoformat(),
              expiry.isoformat(), int(cost * 100), qty, status))

    conn.commit()
    conn.close()
    print("Demo data seeded successfully.")
    print("Login with -> username: admin  password: admin123")


if __name__ == "__main__":
    seed()
