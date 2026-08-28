"""
main.py
Run this file to start the app: python3 main.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication
from database.schema import initialize_database
from database.db import DB_PATH
from ui.login_window import LoginWindow
from licensing.license_manager import verify_license_file
from ui.activation_window import ActivationWindow


def main():
    db_existed = os.path.exists(DB_PATH)
    initialize_database()  # safe to call every time -- only creates missing tables

    if not db_existed:
        # First ever launch: load demo data so the app isn't empty.
        from database.seed_demo_data import seed
        seed()

    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    from ui.theme import APP_STYLESHEET
    app.setStyleSheet(APP_STYLESHEET)

    is_valid, info, error = verify_license_file()
    if is_valid:
        window = LoginWindow()
    else:
        window = ActivationWindow()

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
