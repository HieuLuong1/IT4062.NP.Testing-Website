from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLineEdit, QPushButton

class StyledLineEdit(QLineEdit):
    """Ô nhập dữ liệu bo góc và hiệu ứng focus chuẩn."""
    def __init__(self, placeholder: str = "", is_password: bool = False, parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        if is_password:
            self.setEchoMode(QLineEdit.EchoMode.Password)
        self.setStyleSheet("""
            QLineEdit {
                padding: 10px 12px;
                font-size: 14px;
                border: 1px solid #dcdcdc;
                border-radius: 6px;
                background-color: #fafafa;
            }
            QLineEdit:focus {
                border: 1.5px solid #1e3c72;
                background-color: #ffffff;
            }
        """)

class PrimaryButton(QPushButton):
    """Nút bấm chính màu xanh đậm."""
    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("""
            QPushButton {
                background-color: #1e3c72;
                color: #ffffff;
                font-size: 15px;
                font-weight: bold;
                padding: 11px;
                border-radius: 6px;
                border: none;
            }
            QPushButton:hover { background-color: #2a5298; }
            QPushButton:pressed { background-color: #162d56; }
        """)