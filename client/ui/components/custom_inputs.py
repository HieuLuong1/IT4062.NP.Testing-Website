from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLineEdit, QPushButton
from ui.theme import INPUT_STYLE, PRIMARY_BUTTON_STYLE


class StyledLineEdit(QLineEdit):
    """Ô nhập dùng chung thiết kế của màn hình đăng nhập."""
    def __init__(self, placeholder: str = "", is_password: bool = False, parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        if is_password:
            self.setEchoMode(QLineEdit.EchoMode.Password)
        self.setStyleSheet(INPUT_STYLE)


class PrimaryButton(QPushButton):
    """Nút hành động chính, gồm đầy đủ trạng thái hover/focus/disabled."""
    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(PRIMARY_BUTTON_STYLE)
