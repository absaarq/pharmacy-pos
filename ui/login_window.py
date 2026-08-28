"""
ui/login_window.py
The very first screen the user sees. On success it opens MainWindow
and closes itself.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLineEdit, QPushButton, QLabel, QMessageBox
)
from PySide6.QtCore import Qt
from database.auth import login


class LoginWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pharmacy POS - Login")
        self.setFixedSize(360, 300)
        self.main_window = None  # keep a reference so it isn't garbage-collected

        layout = QVBoxLayout()
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(14)

        title = QLabel("Pharmacy POS")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 22px; font-weight: bold;")
        layout.addWidget(title)

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Username")
        layout.addWidget(self.username_input)

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Password")
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.returnPressed.connect(self.attempt_login)
        layout.addWidget(self.password_input)

        login_btn = QPushButton("Log In")
        login_btn.setStyleSheet("padding: 8px; font-weight: bold;")
        login_btn.clicked.connect(self.attempt_login)
        layout.addWidget(login_btn)

        hint = QLabel("Demo login: admin / admin123")
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet("color: gray; font-size: 11px;")
        layout.addWidget(hint)

        self.setLayout(layout)

    def attempt_login(self):
        username = self.username_input.text().strip()
        password = self.password_input.text()

        user = login(username, password)
        if user is None:
            QMessageBox.warning(self, "Login Failed", "Invalid username or password.")
            self.password_input.clear()
            return

        # Import here (not at top) to avoid a circular import between
        # login_window and main_window.
        from ui.main_window import MainWindow
        self.main_window = MainWindow(user)
        self.main_window.show()
        self.close()
