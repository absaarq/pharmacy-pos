"""
ui/users_view.py
Admin-only: create user accounts, deactivate/reactivate them, reset
passwords. A deactivated user can no longer log in (auth.login()
already filters on is_active=1) but their history (sales, purchases
they created) stays intact -- accounts are disabled, never deleted.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QHeaderView, QPushButton, QLabel, QLineEdit, QComboBox, QDialog,
    QFormLayout, QMessageBox, QDialogButtonBox
)
from database.users import get_users, add_user, set_user_active, reset_password, get_audit_log


class AddUserDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add User")
        layout = QFormLayout()

        self.username_input = QLineEdit()
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.full_name_input = QLineEdit()
        self.role_combo = QComboBox()
        self.role_combo.addItems(["CASHIER", "MANAGER", "ADMIN"])

        layout.addRow("Username*:", self.username_input)
        layout.addRow("Password*:", self.password_input)
        layout.addRow("Full Name*:", self.full_name_input)
        layout.addRow("Role:", self.role_combo)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
        self.setLayout(layout)


class ResetPasswordDialog(QDialog):
    def __init__(self, username, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Reset Password - {username}")
        layout = QFormLayout()
        self.new_password_input = QLineEdit()
        self.new_password_input.setEchoMode(QLineEdit.Password)
        layout.addRow("New Password:", self.new_password_input)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
        self.setLayout(layout)


class UsersView(QWidget):
    def __init__(self, current_user: dict):
        super().__init__()
        self.current_user = current_user

        layout = QVBoxLayout()
        header = QHBoxLayout()
        header.addWidget(QLabel("<b>Users</b>"))
        header.addStretch()
        add_btn = QPushButton("+ Add User")
        add_btn.clicked.connect(self.handle_add_user)
        header.addWidget(add_btn)
        layout.addLayout(header)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["Username", "Full Name", "Role", "Status", "", ""])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table)

        self.setLayout(layout)
        self.refresh()

    def refresh(self):
        users = get_users()
        self.table.setRowCount(len(users))
        for r, u in enumerate(users):
            self.table.setItem(r, 0, QTableWidgetItem(u["username"]))
            self.table.setItem(r, 1, QTableWidgetItem(u["full_name"]))
            self.table.setItem(r, 2, QTableWidgetItem(u["role"]))
            self.table.setItem(r, 3, QTableWidgetItem("Active" if u["is_active"] else "Deactivated"))

            reset_btn = QPushButton("Reset Password")
            reset_btn.clicked.connect(lambda checked=False, uid=u["id"], name=u["username"]: self.handle_reset_password(uid, name))
            self.table.setCellWidget(r, 4, reset_btn)

            is_self = u["id"] == self.current_user["id"]
            toggle_btn = QPushButton("Deactivate" if u["is_active"] else "Reactivate")
            toggle_btn.setEnabled(not is_self)  # can't deactivate your own account
            toggle_btn.clicked.connect(
                lambda checked=False, uid=u["id"], active=bool(u["is_active"]): self.handle_toggle_active(uid, active))
            self.table.setCellWidget(r, 5, toggle_btn)

    def handle_add_user(self):
        dlg = AddUserDialog(self)
        if dlg.exec() == QDialog.Accepted:
            username = dlg.username_input.text().strip()
            password = dlg.password_input.text()
            full_name = dlg.full_name_input.text().strip()
            if not username or not password or not full_name:
                QMessageBox.warning(self, "Missing Fields", "Username, password, and full name are required.")
                return
            try:
                add_user(username, password, full_name, dlg.role_combo.currentText(), self.current_user["id"])
            except ValueError as e:
                QMessageBox.critical(self, "Cannot Add User", str(e))
                return
            self.refresh()

    def handle_reset_password(self, user_id, username):
        dlg = ResetPasswordDialog(username, self)
        if dlg.exec() == QDialog.Accepted:
            new_password = dlg.new_password_input.text()
            if len(new_password) < 4:
                QMessageBox.warning(self, "Password Too Short", "Use at least 4 characters.")
                return
            reset_password(user_id, new_password, self.current_user["id"])
            QMessageBox.information(self, "Password Reset", f"Password for {username} has been reset.")

    def handle_toggle_active(self, user_id, currently_active):
        set_user_active(user_id, not currently_active, self.current_user["id"])
        self.refresh()
