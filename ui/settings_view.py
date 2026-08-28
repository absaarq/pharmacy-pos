"""
ui/settings_view.py
Right now this covers pharmacy identity (name, address, phone, receipt
footer message) -- the details that print on every receipt. More
settings (tax, default discount caps, expiry alert day thresholds)
can be added here the same way as the app grows.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QLineEdit, QPushButton,
    QGroupBox, QMessageBox, QLabel
)
from database.settings import get_setting, set_setting


class SettingsView(QWidget):
    def __init__(self, current_user: dict):
        super().__init__()
        self.current_user = current_user

        root = QVBoxLayout()
        self.setLayout(root)

        box = QGroupBox("Pharmacy Details (shown on every printed receipt)")
        form = QFormLayout()

        self.name_input = QLineEdit()
        form.addRow("Pharmacy Name:", self.name_input)

        self.address_input = QLineEdit()
        form.addRow("Address:", self.address_input)

        self.phone_input = QLineEdit()
        form.addRow("Phone:", self.phone_input)

        self.footer_input = QLineEdit()
        form.addRow("Receipt Footer Message:", self.footer_input)

        save_btn = QPushButton("Save Settings")
        save_btn.setStyleSheet("background-color:#16a34a; color:white; font-weight:bold; padding:8px;")
        save_btn.clicked.connect(self.handle_save)
        form.addRow(save_btn)

        box.setLayout(form)
        root.addWidget(box)
        root.addWidget(QLabel(
            "More settings (tax rate, default discount limits, expiry alert "
            "thresholds) will be added here in a future update."
        ))
        root.addStretch()

        self.refresh()

    def refresh(self):
        self.name_input.setText(get_setting("pharmacy_name"))
        self.address_input.setText(get_setting("pharmacy_address"))
        self.phone_input.setText(get_setting("pharmacy_phone"))
        self.footer_input.setText(get_setting("receipt_footer"))

    def handle_save(self):
        set_setting("pharmacy_name", self.name_input.text().strip() or "Your Pharmacy")
        set_setting("pharmacy_address", self.address_input.text().strip())
        set_setting("pharmacy_phone", self.phone_input.text().strip())
        set_setting("receipt_footer", self.footer_input.text().strip())
        QMessageBox.information(self, "Saved", "Settings saved. New receipts will use these details.")
