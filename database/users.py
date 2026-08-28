"""
database/users.py
Admin-only user account management, built on top of the hashing
functions already in auth.py.
"""
from database.db import get_connection
from database.auth import hash_password, create_user, log_action


def get_users():
    conn = get_connection()
    rows = conn.execute("SELECT id, username, full_name, role, is_active, created_at FROM users ORDER BY username").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def username_exists(username: str) -> bool:
    conn = get_connection()
    row = conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    return row is not None


def add_user(username, password, full_name, role, created_by_id):
    if username_exists(username):
        raise ValueError(f"Username '{username}' is already taken.")
    create_user(username, password, full_name, role)
    log_action(created_by_id, "USER_CREATED", f"Created user '{username}' with role {role}")


def set_user_active(user_id: int, is_active: bool, changed_by_id: int):
    conn = get_connection()
    conn.execute("UPDATE users SET is_active = ? WHERE id = ?", (1 if is_active else 0, user_id))
    conn.commit()
    conn.close()
    log_action(changed_by_id, "USER_STATUS_CHANGED", f"user_id={user_id} is_active={is_active}")


def reset_password(user_id: int, new_password: str, changed_by_id: int):
    conn = get_connection()
    conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new_password), user_id))
    conn.commit()
    conn.close()
    log_action(changed_by_id, "PASSWORD_RESET", f"user_id={user_id}")


def get_audit_log(limit: int = 200):
    conn = get_connection()
    rows = conn.execute("""
        SELECT a.created_at, COALESCE(u.username, 'system') AS username, a.action, a.details
        FROM audit_log a LEFT JOIN users u ON u.id = a.user_id
        ORDER BY a.id DESC LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]
