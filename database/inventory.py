"""
database/inventory.py
Stock movements that aren't a sale or a purchase: correcting a
miscount, writing off damaged or lost stock, crediting found stock
back in, or formally writing off an expired batch. Every change goes
through record_stock_adjustment() so there's always a logged reason
-- nothing silently edits a quantity number.
"""
from database.db import get_connection


def get_all_batches_for_inventory():
    conn = get_connection()
    rows = conn.execute("""
        SELECT b.id AS batch_id, p.name AS product_name, b.batch_number,
               b.quantity, b.expiry_date, b.status, b.purchase_price
        FROM batches b JOIN products p ON p.id = b.product_id
        WHERE b.quantity > 0 OR b.status = 'ACTIVE'
        ORDER BY p.name, b.expiry_date
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def record_stock_adjustment(batch_id, adjustment_type, quantity_change, reason, created_by):
    """
    quantity_change: negative to remove stock (DAMAGED/LOST/EXPIRED_WRITEOFF),
    positive to add it back (FOUND/CORRECTION). Never allows a batch to
    go below zero.
    """
    if quantity_change == 0:
        raise ValueError("Adjustment quantity cannot be zero.")

    conn = get_connection()
    try:
        batch = conn.execute(
            "SELECT quantity, product_id, status FROM batches WHERE id=?", (batch_id,)
        ).fetchone()
        if batch is None:
            raise ValueError("Batch not found.")

        new_qty = batch["quantity"] + quantity_change
        if new_qty < 0:
            raise ValueError(
                f"This would take stock below zero (current: {batch['quantity']}, "
                f"requested change: {quantity_change})."
            )

        conn.execute("""
            INSERT INTO stock_adjustments (batch_id, product_id, adjustment_type,
                                            quantity_change, reason, created_by)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (batch_id, batch["product_id"], adjustment_type, quantity_change, reason, created_by))

        # Don't let a routine adjustment silently re-activate a batch
        # that's specifically marked EXPIRED -- only its quantity changes.
        if batch["status"] == "EXPIRED":
            conn.execute("UPDATE batches SET quantity=? WHERE id=?", (new_qty, batch_id))
        else:
            new_status = "SOLD_OUT" if new_qty == 0 else "ACTIVE"
            conn.execute("UPDATE batches SET quantity=?, status=? WHERE id=?",
                         (new_qty, new_status, batch_id))

        conn.commit()

        from database.auth import log_action
        log_action(created_by, "STOCK_ADJUSTED",
                   f"batch_id={batch_id} type={adjustment_type} change={quantity_change} reason={reason}")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def write_off_expired_batch(batch_id, created_by, reason="Expired stock write-off"):
    """One-click convenience: zero out an expired batch's remaining
    quantity (logged as a proper adjustment) and mark it EXPIRED so
    it's excluded from sellable inventory everywhere in the app."""
    conn = get_connection()
    batch = conn.execute("SELECT quantity FROM batches WHERE id=?", (batch_id,)).fetchone()
    conn.close()
    if batch is None:
        raise ValueError("Batch not found.")

    if batch["quantity"] > 0:
        record_stock_adjustment(batch_id, "EXPIRED_WRITEOFF", -batch["quantity"], reason, created_by)

    conn2 = get_connection()
    conn2.execute("UPDATE batches SET status='EXPIRED' WHERE id=?", (batch_id,))
    conn2.commit()
    conn2.close()


def get_adjustment_history(limit=100):
    conn = get_connection()
    rows = conn.execute("""
        SELECT sa.created_at, p.name AS product_name, b.batch_number, sa.adjustment_type,
               sa.quantity_change, sa.reason, u.full_name AS created_by_name
        FROM stock_adjustments sa
        JOIN products p ON p.id = sa.product_id
        JOIN batches b ON b.id = sa.batch_id
        LEFT JOIN users u ON u.id = sa.created_by
        ORDER BY sa.id DESC LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]
