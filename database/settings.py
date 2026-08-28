"""
database/settings.py
Simple key-value storage for pharmacy-wide settings (name, address,
phone -- used on receipts, plus anything else added later). Backed by
the single 'settings' table already in the schema.
"""
from database.db import get_connection

DEFAULTS = {
    "pharmacy_name": "Your Pharmacy",
    "pharmacy_address": "",
    "pharmacy_phone": "",
    "receipt_footer": "Thank you for choosing us. Get well soon!",
}


def get_setting(key: str, default=None):
    conn = get_connection()
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    conn.close()
    if row is not None:
        return row["value"]
    return DEFAULTS.get(key, default)


def set_setting(key: str, value: str):
    conn = get_connection()
    conn.execute("""
        INSERT INTO settings (key, value) VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
    """, (key, value))
    conn.commit()
    conn.close()


def get_pharmacy_info():
    return {
        "name": get_setting("pharmacy_name"),
        "address": get_setting("pharmacy_address"),
        "phone": get_setting("pharmacy_phone"),
        "receipt_footer": get_setting("receipt_footer"),
    }
