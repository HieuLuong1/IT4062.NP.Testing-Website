"""Bộ giao diện chung, lấy màn hình đăng nhập làm chuẩn cho toàn ứng dụng."""
from PyQt6.QtGui import QColor, QFont, QPalette

PRIMARY = "#1e3c72"
HOVER = "#2a5298"
BACKGROUND = "#f7f9fa"
SURFACE = "#ffffff"
TEXT = "#334155"
MUTED = "#64748b"
BORDER = "#e2e8f0"

INPUT_STYLE = """
QLineEdit, QComboBox, QDateTimeEdit, QSpinBox {
    color: #1f2937; background-color: #fafafa; border: 1px solid #dcdcdc;
    border-radius: 6px; padding: 10px 12px; font-size: 14px; min-height: 18px;
    selection-background-color: #1e3c72; selection-color: white;
}
QLineEdit:focus, QComboBox:focus, QDateTimeEdit:focus {
    border: 1px solid #1e3c72; background-color: white;
}
QLineEdit:disabled, QComboBox:disabled { color: #64748b; background: #f1f5f9; }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox QAbstractItemView { color: #334155; background: white;
    selection-background-color: #1e3c72; selection-color: white; padding: 4px; }
"""
PRIMARY_BUTTON_STYLE = """
QPushButton {
    color: white; background-color: #1e3c72; border: 1px solid #1e3c72;
    border-radius: 6px; padding: 10px 16px; font-size: 14px; font-weight: 600; min-height: 18px;
}
QPushButton:hover { background-color: #2a5298; border-color: #2a5298; }
QPushButton:pressed { background-color: #162d56; }
QPushButton:focus { border: 1px solid #2a5298; }
QPushButton:disabled { color: #64748b; background-color: #e2e8f0; border-color: #e2e8f0; }
"""
BASE_STYLE = """
QWidget { font-size: 13px; color: #334155; }
QWidget#authView, QWidget#studentView, QWidget#teacherView, QWidget#adminView,
QWidget#appSurface { background-color: #f7f9fa; }
QLabel { background: transparent; }
QPushButton {
    color: #1e3c72; background-color: white; border: 1px solid #dcdcdc;
    border-radius: 6px; padding: 8px 14px; min-height: 18px; font-weight: 600;
}
QPushButton:hover { background-color: #e8eef8; border-color: #b8c6da; }
QPushButton:pressed { background-color: #dce5f3; }
QPushButton:disabled { color: #64748b; background-color: #f1f5f9; border-color: #e2e8f0; }
QPushButton:focus { border-color: #1e3c72; }
QPushButton#enterSessionButton { color: white; background: #1e3c72; border-color: #1e3c72; }
QPushButton#enterSessionButton:hover { background: #2a5298; }
QPushButton#enterSessionButton:disabled { color: #64748b; background: #e2e8f0; border-color: #e2e8f0; }
QFrame#authCard, QFrame#roomForm, QFrame#joinRoomForm, QFrame#adminCard,
QFrame#adminTableCard { background: white; border: 1px solid #e2e8f0; border-radius: 12px; }
QTabWidget::pane { background: white; border: 1px solid #e2e8f0; border-radius: 8px; }
QTabBar::tab { color: #64748b; background: #f1f5f9; padding: 10px 16px;
    border: 1px solid #e2e8f0; margin-right: 4px; border-top-left-radius: 6px;
    border-top-right-radius: 6px; font-weight: 600; }
QTabBar::tab:selected { color: #1e3c72; background: white; border-bottom-color: white; }
QTabBar::tab:hover { color: #1e3c72; background: #e8eef8; }
QTableWidget { color: #334155; background: white; alternate-background-color: #f7f9fa;
    border: 1px solid #e2e8f0; border-radius: 8px; gridline-color: #e2e8f0;
    selection-background-color: #e8eef8; selection-color: #1e3c72; }
QTableWidget::item { padding: 8px; border: none; }
QTableWidget::item:selected { background: #e8eef8; color: #1e3c72; }
QHeaderView::section { color: #1e3c72; background: #e8eef8; border: none;
    border-bottom: 1px solid #e2e8f0; padding: 10px 8px; font-weight: 600; }
QTableCornerButton::section { background: #e8eef8; border: none; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: #f7f9fa; }
QScrollBar:vertical { background: #f1f5f9; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #b8c6da; min-height: 30px; border-radius: 5px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QGroupBox { color: #1e3c72; background: white; border: 1px solid #e2e8f0;
    border-radius: 12px; margin-top: 12px; padding: 14px; }
QMenu { color: #334155; background: white; border: 1px solid #e2e8f0; padding: 6px; }
QMenu::item { padding: 8px 18px; }
QMenu::item:selected { background: #e8eef8; color: #1e3c72; }
QToolTip { color: #334155; background: white; border: 1px solid #e2e8f0; padding: 6px; }
QMessageBox { background: #ffffff; }
QMessageBox QLabel#qt_msgbox_label {
    color: #1f2937;
    font-size: 13px;
    qproperty-wordWrap: true;
}
QMessageBox QLabel#qt_msgboxex_icon_label {
    padding-right: 6px;
}
QMessageBox QPushButton {
    min-width: 84px;
    min-height: 30px;
    max-height: 30px;
    padding: 0px 14px;
    border-radius: 6px;
    font-size: 13px;
    font-weight: 600;
}
QDialog#joinRoomDialog { background: #f7f9fa; }
QWidget#roomNavigation { background: white; border-bottom: 1px solid #e2e8f0; }
QMenu#roomCategoryMenu { background: white; border: 1px solid #e2e8f0;
    border-radius: 8px; padding: 6px; }
QMenu#roomCategoryMenu::item { color: #334155; padding: 10px 20px; border-radius: 6px; }
QMenu#roomCategoryMenu::item:selected { background: #e8eef8; color: #1e3c72; }
""" + INPUT_STYLE


def apply_theme(widget):
    """Đặt cả palette và stylesheet để không phụ thuộc light/dark mode của hệ điều hành."""
    palette = QPalette()
    colors = {QPalette.ColorRole.Window: BACKGROUND, QPalette.ColorRole.WindowText: TEXT,
              QPalette.ColorRole.Base: SURFACE, QPalette.ColorRole.AlternateBase: BACKGROUND,
              QPalette.ColorRole.Text: TEXT, QPalette.ColorRole.Button: SURFACE,
              QPalette.ColorRole.ButtonText: PRIMARY, QPalette.ColorRole.Highlight: PRIMARY,
              QPalette.ColorRole.HighlightedText: SURFACE, QPalette.ColorRole.ToolTipBase: SURFACE,
              QPalette.ColorRole.ToolTipText: TEXT, QPalette.ColorRole.PlaceholderText: MUTED}
    for role, color in colors.items():
        palette.setColor(role, QColor(color))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(MUTED))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(MUTED))
    widget.setPalette(palette)
    font = QFont()
    font.setFamilies(["Segoe UI", "Arial", "DejaVu Sans"])
    font.setPointSize(10)
    widget.setFont(font)
    widget.setStyleSheet(BASE_STYLE)
