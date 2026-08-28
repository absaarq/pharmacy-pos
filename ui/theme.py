"""
ui/theme.py
One shared style so the whole app looks like a single modern product
instead of a collection of default-Qt gray forms. Colors are the same
family as the reference dashboard you shared: soft neutral background,
warm accent (amber/lime for the active nav item), and pastel card
tints (peach, lavender, teal) for stat highlights.
"""

APP_STYLESHEET = """
QWidget {
    background-color: #f4f4f6;
    font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif;
    font-size: 13px;
    color: #1f2330;
}

QMainWindow {
    background-color: #f4f4f6;
}

/* ---- Cards / panels (GroupBox used as a card container) ---- */
QGroupBox {
    background-color: #ffffff;
    border: 1px solid #e7e7ec;
    border-radius: 14px;
    margin-top: 14px;
    padding: 14px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #6b6f80;
}

/* ---- Buttons ---- */
QPushButton {
    background-color: #eceef2;
    border: none;
    border-radius: 10px;
    padding: 8px 14px;
    font-weight: 600;
    color: #1f2330;
}
QPushButton:hover {
    background-color: #dfe1e8;
}
QPushButton:pressed {
    background-color: #cfd2db;
}

/* ---- Tables ---- */
QTableWidget {
    background-color: #ffffff;
    border: 1px solid #e7e7ec;
    border-radius: 12px;
    gridline-color: #f0f0f3;
    selection-background-color: #ddf26a;
    selection-color: #1f2330;
}
QHeaderView::section {
    background-color: #fafafc;
    border: none;
    border-bottom: 1px solid #e7e7ec;
    padding: 8px;
    font-weight: 700;
    color: #6b6f80;
}
QTableWidget::item {
    padding: 6px;
}

/* ---- Inputs ---- */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {
    background-color: #ffffff;
    border: 1px solid #e2e2e8;
    border-radius: 8px;
    padding: 6px 10px;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus {
    border: 1px solid #b7e34f;
}

/* ---- Sidebar ---- */
#Sidebar {
    background-color: #1c1f2b;
    border-right: 1px solid #14161f;
}
#SidebarBrand {
    color: #ffffff;
    font-size: 17px;
    font-weight: 800;
    padding: 18px 20px 10px 20px;
}
#SidebarUser {
    color: #9195a6;
    padding: 0 20px 14px 20px;
    font-size: 11px;
}
QPushButton#NavButton {
    background-color: transparent;
    color: #c7cad6;
    text-align: left;
    padding: 10px 18px;
    border-radius: 10px;
    margin: 2px 10px;
    font-weight: 600;
}
QPushButton#NavButton:hover {
    background-color: #262a3a;
    color: #ffffff;
}
QPushButton#NavButtonActive {
    background-color: #d7f24e;
    color: #1c1f2b;
    text-align: left;
    padding: 10px 18px;
    border-radius: 10px;
    margin: 2px 10px;
    font-weight: 800;
}

/* ---- Dashboard header ---- */
#DashboardTitle {
    font-size: 22px;
    font-weight: 800;
    color: #1f2330;
}
#DashboardSubtitle {
    color: #8a8d9c;
    font-size: 13px;
}

QMessageBox, QDialog {
    background-color: #ffffff;
}
"""

# Pastel card tints used for the top KPI cards -- background, accent text color.
CARD_PALETTES = [
    ("#fdeee0", "#e08a2b"),  # peach
    ("#ece4fb", "#7c4fe0"),  # lavender
    ("#dff5f2", "#0f9a86"),  # teal
    ("#fde2ea", "#d1467a"),  # pink
]
