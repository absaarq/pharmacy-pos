"""
ui/backup_view.py
Admin-only. Backup writes a timestamped copy of pharmacy.db wherever
the user chooses (a USB drive, cloud-synced folder, etc). Restore
requires typing RESTORE to confirm, since it overwrites live data
(a safety .bak of the current database is still taken automatically
either way -- see database/backup.py).
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFileDialog,
    QMessageBox, QGroupBox, QLineEdit, QFormLayout
)
from database.backup import backup_database, restore_database, suggested_backup_filename


class BackupView(QWidget):
    def __init__(self, current_user: dict):
        super().__init__()
        self.current_user = current_user

        root = QVBoxLayout()
        self.setLayout(root)

        backup_box = QGroupBox("Backup")
        backup_layout = QVBoxLayout()
        backup_layout.addWidget(QLabel(
            "Save a complete copy of the pharmacy database (every sale, product,\n"
            "customer, and setting) to a file you choose -- ideally a USB drive\n"
            "or a cloud-synced folder, not just this computer."
        ))
        backup_btn = QPushButton("Create Backup...")
        backup_btn.setStyleSheet("background-color:#16a34a; color:white; font-weight:bold; padding:8px;")
        backup_btn.clicked.connect(self.handle_backup)
        backup_layout.addWidget(backup_btn)
        backup_box.setLayout(backup_layout)
        root.addWidget(backup_box)

        restore_box = QGroupBox("Restore")
        restore_layout = QVBoxLayout()
        restore_layout.addWidget(QLabel(
            "WARNING: Restoring replaces ALL current data with the backup file.\n"
            "This cannot be casually undone (though a safety copy of the current\n"
            "database is kept automatically). Only do this if you know what you're doing."
        ))
        restore_layout.addWidget(QLabel("Type RESTORE below to confirm, then choose the backup file:"))

        confirm_row = QHBoxLayout()
        self.confirm_input = QLineEdit()
        self.confirm_input.setPlaceholderText("Type RESTORE to enable the button")
        confirm_row.addWidget(self.confirm_input)
        restore_layout.addLayout(confirm_row)

        self.restore_btn = QPushButton("Restore from Backup...")
        self.restore_btn.setStyleSheet("background-color:#dc2626; color:white; font-weight:bold; padding:8px;")
        self.restore_btn.setEnabled(False)
        self.confirm_input.textChanged.connect(
            lambda text: self.restore_btn.setEnabled(text.strip() == "RESTORE"))
        self.restore_btn.clicked.connect(self.handle_restore)
        restore_layout.addWidget(self.restore_btn)

        restore_box.setLayout(restore_layout)
        root.addWidget(restore_box)
        root.addStretch()

    def handle_backup(self):
        default_name = suggested_backup_filename()
        filepath, _ = QFileDialog.getSaveFileName(self, "Save Backup", default_name, "Database Files (*.db)")
        if not filepath:
            return
        try:
            backup_database(filepath, self.current_user["id"])
            QMessageBox.information(self, "Backup Created", f"Backup saved to:\n{filepath}")
        except Exception as e:
            QMessageBox.critical(self, "Backup Failed", str(e))

    def handle_restore(self):
        filepath, _ = QFileDialog.getOpenFileName(self, "Choose Backup File", "", "Database Files (*.db)")
        if not filepath:
            return

        confirm = QMessageBox.question(
            self, "Confirm Restore",
            "This will replace ALL current data with the selected backup.\n\n"
            "Are you absolutely sure?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if confirm != QMessageBox.Yes:
            return

        try:
            restore_database(filepath, self.current_user["id"])
            QMessageBox.information(
                self, "Restore Complete",
                "Database restored successfully.\n\nPlease close and reopen the app now."
            )
            self.confirm_input.clear()
        except Exception as e:
            QMessageBox.critical(self, "Restore Failed", str(e))
