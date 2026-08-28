"""
database/backup.py
Manual backup/restore -- SQLite databases are a single file, so this
is literally just a careful file copy, with a safety copy of the
current database taken automatically before any restore overwrites it.
"""
import shutil
import os
from datetime import datetime
from database.db import DB_PATH
from database.auth import log_action


def suggested_backup_filename() -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"pharmacy_backup_{timestamp}.db"


def backup_database(destination_path: str, user_id: int):
    if not os.path.exists(DB_PATH):
        raise FileNotFoundError("No database found to back up yet.")
    shutil.copy2(DB_PATH, destination_path)
    log_action(user_id, "BACKUP_CREATED", destination_path)
    return destination_path


def restore_database(source_path: str, user_id: int):
    if not os.path.exists(source_path):
        raise FileNotFoundError("Selected backup file does not exist.")

    # Safety net: always keep a copy of what was about to be overwritten,
    # so a bad restore is itself recoverable.
    if os.path.exists(DB_PATH):
        safety_copy = DB_PATH + ".before_restore.bak"
        shutil.copy2(DB_PATH, safety_copy)

    shutil.copy2(source_path, DB_PATH)
    log_action(user_id, "DATABASE_RESTORED", f"from {source_path}")
    return True
