"""
database/expiry.py
The dedicated Expiry Management page's data layer: every active batch
with quantity remaining, categorized into the same alert buckets used
on the Dashboard and Products page, with filtering and the financial
value at risk in each bucket.
"""
from datetime import date
from database.db import get_connection


def expiry_bucket(expiry_date_str: str):
    """Returns (label, hex_color, days_left) for a given expiry date vs today."""
    days_left = (date.fromisoformat(expiry_date_str) - date.today()).days
    if days_left < 0:
        return "EXPIRED", "#dc2626", days_left
    if days_left <= 30:
        return "CRITICAL (30d)", "#dc2626", days_left
    if days_left <= 60:
        return "HIGH (60d)", "#f97316", days_left
    if days_left <= 90:
        return "WARNING (90d)", "#eab308", days_left
    if days_left <= 180:
        return "NEAR EXPIRY (6mo)", "#facc15", days_left
    return "NORMAL", "#16a34a", days_left


def get_expiry_list(bucket_filter: str = None):
    """
    bucket_filter: None (all), 'EXPIRED', '30', '60', '90', '180'
    ('30'/'60'/'90'/'180' are cumulative -- "within 30 days" etc.)
    """
    conn = get_connection()
    rows = conn.execute("""
        SELECT b.id AS batch_id, p.name AS product_name, p.generic_name, b.batch_number,
               b.quantity, b.purchase_price, b.expiry_date, s.name AS supplier_name
        FROM batches b
        JOIN products p ON p.id = b.product_id
        LEFT JOIN suppliers s ON s.id = b.supplier_id
        WHERE b.quantity > 0 AND b.status IN ('ACTIVE', 'EXPIRED')
        ORDER BY b.expiry_date ASC
    """).fetchall()
    conn.close()

    results = []
    for r in rows:
        label, color, days_left = expiry_bucket(r["expiry_date"])
        if bucket_filter == "EXPIRED" and days_left >= 0:
            continue
        if bucket_filter == "30" and not (0 <= days_left <= 30):
            continue
        if bucket_filter == "60" and not (0 <= days_left <= 60):
            continue
        if bucket_filter == "90" and not (0 <= days_left <= 90):
            continue
        if bucket_filter == "180" and not (0 <= days_left <= 180):
            continue

        d = dict(r)
        d["days_left"] = days_left
        d["alert_label"] = label
        d["alert_color"] = color
        d["stock_value"] = r["quantity"] * r["purchase_price"]
        results.append(d)
    return results


def get_expiry_counts():
    """Summary counts and value-at-risk for each bucket -- top-of-page tiles."""
    all_items = get_expiry_list()
    counts = {"EXPIRED": 0, "30": 0, "60": 0, "90": 0, "180": 0}
    values = {"EXPIRED": 0, "30": 0, "60": 0, "90": 0, "180": 0}
    for item in all_items:
        d = item["days_left"]
        v = item["stock_value"]
        if d < 0:
            counts["EXPIRED"] += 1
            values["EXPIRED"] += v
        if 0 <= d <= 30:
            counts["30"] += 1
            values["30"] += v
        if 0 <= d <= 60:
            counts["60"] += 1
            values["60"] += v
        if 0 <= d <= 90:
            counts["90"] += 1
            values["90"] += v
        if 0 <= d <= 180:
            counts["180"] += 1
            values["180"] += v
    return counts, values
