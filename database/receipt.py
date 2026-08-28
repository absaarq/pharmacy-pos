"""
database/receipt.py
Generates a real, printable receipt PDF for a completed sale --
invoice number, date, cashier, customer name, every item with its
batch, quantities, prices, subtotal/discount/total, payment method,
and change. Sized like a standard 80mm thermal receipt printer roll,
so it prints correctly on real pharmacy POS printers, but also opens
and reads fine as a normal PDF if you're just saving/emailing it.
"""
from datetime import datetime
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from database.db import get_connection
from database.settings import get_pharmacy_info

RECEIPT_WIDTH = 80 * mm


def get_sale_receipt_data(invoice_number: str):
    """Pulls everything needed to print a receipt for one invoice."""
    conn = get_connection()
    sale = conn.execute("""
        SELECT s.*, COALESCE(c.name, 'Walk-in Customer') AS customer_name,
               u.full_name AS cashier_name
        FROM sales s
        LEFT JOIN customers c ON c.id = s.customer_id
        JOIN users u ON u.id = s.cashier_id
        WHERE s.invoice_number = ?
    """, (invoice_number,)).fetchone()

    if sale is None:
        conn.close()
        return None

    items = conn.execute("""
        SELECT p.name AS product_name, b.batch_number, si.quantity,
               si.unit_price, si.line_total
        FROM sale_items si
        JOIN products p ON p.id = si.product_id
        JOIN batches b ON b.id = si.batch_id
        WHERE si.sale_id = ?
        ORDER BY si.id
    """, (sale["id"],)).fetchall()
    conn.close()

    return {
        "invoice_number": sale["invoice_number"],
        "created_at": sale["created_at"],
        "customer_name": sale["customer_name"],
        "cashier_name": sale["cashier_name"],
        "payment_method": sale["payment_method"],
        "subtotal": sale["subtotal"],
        "discount": sale["discount"],
        "total": sale["total"],
        "amount_received": sale["amount_received"],
        "change_given": sale["change_given"],
        "items": [dict(i) for i in items],
    }


def generate_receipt_pdf(invoice_number: str, output_path: str) -> str:
    data = get_sale_receipt_data(invoice_number)
    if data is None:
        raise ValueError(f"No sale found with invoice number '{invoice_number}'.")

    pharmacy = get_pharmacy_info()

    # Height grows with the number of line items so nothing gets cut off,
    # the same way a real thermal printer keeps printing until it's done.
    base_height = 95 * mm
    per_item_height = 10 * mm
    height = base_height + per_item_height * len(data["items"])

    c = canvas.Canvas(output_path, pagesize=(RECEIPT_WIDTH, height))
    x_margin = 4 * mm
    width = RECEIPT_WIDTH
    y = height - 8 * mm

    def line(dash=False):
        nonlocal y
        c.setLineWidth(0.5)
        if dash:
            c.setDash(1, 2)
        else:
            c.setDash()
        c.line(x_margin, y, width - x_margin, y)
        c.setDash()
        y -= 4 * mm

    def text(s, size=8, bold=False, center=False):
        nonlocal y
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        if center:
            c.drawCentredString(width / 2, y, s)
        else:
            c.drawString(x_margin, y, s)
        y -= (size + 3)

    def two_col(left, right, size=8, bold=False):
        nonlocal y
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawString(x_margin, y, left)
        c.drawRightString(width - x_margin, y, right)
        y -= (size + 3)

    # ---- Header ----
    text(pharmacy["name"], size=13, bold=True, center=True)
    if pharmacy["address"]:
        text(pharmacy["address"], size=7, center=True)
    if pharmacy["phone"]:
        text(f"Tel: {pharmacy['phone']}", size=7, center=True)
    y -= 2
    line()

    # ---- Invoice meta ----
    two_col("Invoice #:", data["invoice_number"], bold=True)
    dt = datetime.fromisoformat(data["created_at"])
    two_col("Date:", dt.strftime("%d-%b-%Y %I:%M %p"))
    two_col("Customer:", data["customer_name"])
    two_col("Cashier:", data["cashier_name"])
    line(dash=True)

    # ---- Items ----
    for item in data["items"]:
        text(f"{item['product_name']}  (Batch {item['batch_number']})", size=7.5)
        two_col(
            f"  {item['quantity']} x Rs.{item['unit_price']/100:,.2f}",
            f"Rs.{item['line_total']/100:,.2f}",
            size=7.5
        )

    line(dash=True)

    # ---- Totals ----
    two_col("Subtotal:", f"Rs. {data['subtotal']/100:,.2f}")
    if data["discount"] > 0:
        two_col("Discount:", f"- Rs. {data['discount']/100:,.2f}")
    line()
    two_col("TOTAL:", f"Rs. {data['total']/100:,.2f}", size=11, bold=True)
    line()
    two_col("Payment Method:", data["payment_method"])
    if data["payment_method"] != "CREDIT":
        two_col("Amount Received:", f"Rs. {data['amount_received']/100:,.2f}")
        two_col("Change:", f"Rs. {data['change_given']/100:,.2f}")
    y -= 3

    # ---- Footer ----
    line(dash=True)
    if pharmacy["receipt_footer"]:
        text(pharmacy["receipt_footer"], size=8, center=True, bold=True)

    c.showPage()
    c.save()
    return output_path
