"""
ui/activation_window.py
Shown INSTEAD of the login screen whenever there's no valid license
on this PC yet, or the license is invalid/expired/for a different
machine. Nothing here touches the internet -- verification is a local
signature check against the public key baked into the app.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton, QFileDialog,
    QMessageBox, QLineEdit, QHBoxLayout
)
from PySide6.QtGui import QGuiApplication
from licensing.hardware_id import get_hardware_id
from licensing.license_manager import verify_license_file, install_license


class ActivationWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pharmacy POS - Activation Required")
        self.setFixedSize(480, 420)
        self.login_window = None

        layout = QVBoxLayout()
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(14)

        title = QLabel("Activation Required")
        title.setStyleSheet("font-size: 20px; font-weight: bold;")
        layout.addWidget(title)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet("color: #dc2626;")
        layout.addWidget(self.status_label)

        layout.addWidget(QLabel(
            "This computer needs a license file to run Pharmacy POS.\n\n"
            "Send the Hardware ID below to your software provider -- "
            "they will send back a license.lic file for this computer."
        ))

        hw_id = get_hardware_id()
        hw_row = QHBoxLayout()
        self.hw_id_input = QLineEdit(hw_id)
        self.hw_id_input.setReadOnly(True)
        self.hw_id_input.setStyleSheet("font-family: monospace; font-size: 14px; font-weight: bold;")
        hw_row.addWidget(self.hw_id_input)
        copy_btn = QPushButton("Copy")
        copy_btn.clicked.connect(self.copy_hardware_id)
        hw_row.addWidget(copy_btn)
        layout.addLayout(hw_row)

        import_btn = QPushButton("Import License File...")
        import_btn.setStyleSheet(
            "background-color:#16a34a; color:white; font-weight:bold; padding:10px; font-size:14px;")
        import_btn.clicked.connect(self.handle_import_license)
        layout.addWidget(import_btn)

        layout.addStretch()
        self.setLayout(layout)

        self.check_existing_license()

    def check_existing_license(self):
        """If a license file already exists but is invalid (expired, wrong
        PC, tampered), tell the user exactly why instead of a blank screen."""
        is_valid, info, error = verify_license_file()
        if not is_valid and error and "No license file found" not in error:
            self.status_label.setText(error)

    def copy_hardware_id(self):
        QGuiApplication.clipboard().setText(self.hw_id_input.text())
        QMessageBox.information(self, "Copied", "Hardware ID copied to clipboard.")

    def handle_import_license(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select License File", "", "License Files (*.lic);;All Files (*)")
        if not file_path:
            return

        is_valid, info, error = install_license(file_path)
        if not is_valid:
            QMessageBox.critical(self, "Activation Failed", error or "Unknown error.")
            self.status_label.setText(error or "")
            return

        QMessageBox.information(
            self, "Activated",
            f"Pharmacy POS activated successfully for:\n\n"
            f"Pharmacy: {info['pharmacy_name']}\n"
            f"Expiry: {info['expiry_date']}"
        )

        from ui.login_window import LoginWindow
        self.login_window = LoginWindow()
        self.login_window.show()
        self.close()
