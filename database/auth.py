"""
database/auth.py
Password hashing + login check. Never store plain-text passwords --
bcrypt hashes are one-way, so even if someone opens pharmacy.db
directly they can't read passwords back out.
"""
import bcrypt
from database.db import get_connection


def hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))


def create_user(username: str, plain_password: str, full_name: str, role: str):
    conn = get_connection()
    conn.execute(
        "INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
        (username, hash_password(plain_password), full_name, role),
    )
    conn.commit()
    conn.close()


def login(username: str, plain_password: str):
    """
    Returns the user row (as a dict) if credentials are correct and the
    account is active, otherwise returns None. Never raises on bad
    credentials -- the UI just shows 'Invalid username or password'.
    """
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM users WHERE username = ? AND is_active = 1", (username,)
    ).fetchone()
    conn.close()

    if row is None:
        return None
    if not verify_password(plain_password, row["password_hash"]):
        return None
    return dict(row)


def log_action(user_id: int, action: str, details: str = ""):
    """Writes one line to audit_log. Call this after any sensitive action."""
    conn = get_connection()
    conn.execute(
        "INSERT INTO audit_log (user_id, action, details) VALUES (?, ?, ?)",
        (user_id, action, details),
    )
    conn.commit()
    conn.close()
