"""
database/db.py
Central place that opens the SQLite connection every other file uses.
Using one function like this means if we ever need to change the DB
filename/location, we change it in exactly one place.
"""
import sqlite3
import os

# The .db file lives next to this project. On a real deployment this
# will sit inside the installed app's folder (e.g. next to the .exe).
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pharmacy.db")


def get_connection():
    """
    Returns a new SQLite connection with foreign keys enforced
    (SQLite disables foreign key constraints by default -- easy to forget).
    """
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row  # lets us access columns by name: row["price"]
    return conn
