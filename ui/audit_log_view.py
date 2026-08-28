"""
ui/audit_log_view.py
Read-only view of everything logged in audit_log -- who did what and
when. Admin-only, since it can reveal who's been doing what across
the whole pharmacy.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView
)
from database.users import get_audit_log


class AuditLogView(QWidget):
    def __init__(self, current_user: dict):
        super().__init__()
        self.current_user = current_user

        layout = QVBoxLayout()
        header = QHBoxLayout()
        header.addWidget(QLabel("<b>Audit Log</b> (most recent 200 actions)"))
        header.addStretch()
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh)
        header.addWidget(refresh_btn)
        layout.addLayout(header)

        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["Date/Time", "User", "Action", "Details"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table)

        self.setLayout(layout)
        self.refresh()

    def refresh(self):
        entries = get_audit_log()
        self.table.setRowCount(len(entries))
        for r, e in enumerate(entries):
            self.table.setItem(r, 0, QTableWidgetItem(e["created_at"]))
            self.table.setItem(r, 1, QTableWidgetItem(e["username"]))
            self.table.setItem(r, 2, QTableWidgetItem(e["action"]))
            self.table.setItem(r, 3, QTableWidgetItem(e["details"] or "-"))
