# Pharmacy POS - Phase 1 Foundation

## What's working right now
- Full SQLite database schema (14 tables: users, products, batches, sales,
  purchases, suppliers, customers, expenses, audit log, settings, etc.)
- Money stored as integer paisa (decimal-safe, no float rounding bugs)
- Login screen with bcrypt-hashed passwords
- Live Dashboard: today's sales, inventory value, low stock, expiry alert
  counts (30/90/180 day buckets), customer credit -- all real SQL queries
- Products & Batches view: sorted earliest-expiry-first (FEFO), with
  color-coded expiry badges (red=expired/critical, orange=60d,
  yellow=90d/6mo, green=normal)
- Demo data: 8 medicines with batches deliberately dated into every
  expiry bucket so you can see the alert system working immediately
- Sidebar navigation with all 16 planned modules (unbuilt ones show a
  clear "not built yet" placeholder instead of a dead click)

## What's NOT built yet (next phases)
POS/billing screen, inventory stock-in/out, purchases, sales & purchase
returns, expenses entry, accounting/cash closing, reports, barcode
scanning wiring, receipt printing, user permission enforcement, backup/
restore, and the offline licensing system. We'll build these one at a
time in follow-up prompts.

## How to run on your Mac

1. Open Terminal, go to this folder:
   cd path/to/pharmacy_pos

2. Create and activate a virtual environment (first time only):
   python3 -m venv venv
   source venv/bin/activate

3. Install dependencies:
   pip install -r requirements.txt

4. Run the app:
   python3 main.py

On first launch it automatically creates pharmacy.db and loads demo data.

## Demo login
username: admin
password: admin123

(A cashier account also exists: cashier1 / cashier123 -- role-based
permission restrictions aren't enforced yet, that's a later phase.)

## Project structure
```
pharmacy_pos/
├── main.py                  <- run this
├── requirements.txt
├── pharmacy.db               (created automatically on first run)
├── database/
│   ├── db.py                 connection helper
│   ├── schema.py              creates all tables
│   ├── auth.py                 password hashing + login
│   └── seed_demo_data.py       demo medicines/batches/users
└── ui/
    ├── login_window.py
    ├── main_window.py          sidebar + page switching
    ├── dashboard.py             live stats
    └── products_view.py        batch list with expiry badges
```

## Resetting the database
Delete pharmacy.db and run main.py again -- it will rebuild and reseed
automatically.
