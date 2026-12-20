from pathlib import Path
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLineEdit, QPushButton, QComboBox, QListView, QStyleFactory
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


class TableActionButton(PrimaryButton):
    """Nút gọn trong bảng: chừa đủ chiều rộng chữ và không dùng padding của form."""
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        # Dùng cùng cách vẽ trên macOS/Linux để baseline không theo nút native.
        self._button_style = QStyleFactory.create("Fusion")
        self._button_style.setParent(self)
        self.setStyle(self._button_style)
        self.setStyleSheet("""
            QPushButton { background: #eff6ff; color: #1e3c72; border: 1px solid #bfdbfe;
                border-radius: 5px; padding: 4px 10px; min-height: 0; font-size: 12px; font-weight: 600; }
            QPushButton:hover { background: #dbeafe; border-color: #93c5fd; }
            QPushButton:pressed { background: #bfdbfe; }
            QPushButton:focus { border-color: #1e3c72; }
            QPushButton:disabled { background: #f1f5f9; color: #94a3b8; border-color: #e2e8f0; }
        """)
        self.ensurePolished()
        metrics = self.fontMetrics()
        # Tính cả ascent/descent để giữ trọn nét dưới của g, p, y và dấu tiếng Việt.
        text_height = max(metrics.height(), metrics.ascent() + metrics.descent())
        self.setFixedHeight(max(40, text_height + 20))
        self.setMinimumWidth(metrics.horizontalAdvance(text) + 32)



class SquareComboBox(QComboBox):
    """Dropdown vuông, có danh sách Qt riêng để không dùng popup mặc định của macOS."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        # Fusion bảo đảm danh sách và mũi tên tuân theo stylesheet trên các hệ điều hành.
        self._combo_style = QStyleFactory.create("Fusion")
        self._combo_style.setParent(self)
        self.setStyle(self._combo_style)
        view = QListView(self)
        view.setStyle(self._combo_style)
        view.setSpacing(0)
        self.setView(view)
        arrow = (Path(__file__).parent / "assets" / "chevron-down.svg").as_posix()
        self.setStyleSheet("""
            QComboBox { color: #1f2937; background: #fafafa; border: 1px solid #cbd5e1;
                border-radius: 0px; padding: 10px 44px 10px 12px; min-height: 18px; font-size: 14px; }
            QComboBox:hover, QComboBox:focus { border-color: #1e3c72; }
            QComboBox:disabled { color: #64748b; background: #f1f5f9; }
            QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: top right;
                width: 34px; border-left: 1px solid #cbd5e1; border-radius: 0px; background: #eef2f7; }
            QComboBox::down-arrow { image: url("ARROW_PATH"); width: 16px; height: 16px; }
            QComboBox QAbstractItemView { color: #334155; background: white;
                border: 1px solid #cbd5e1; border-radius: 0px; padding: 4px;
                outline: 0; selection-background-color: #e8eef8; selection-color: #1e3c72; }
            QComboBox QAbstractItemView::item { min-height: 24px; padding: 7px 10px; }
            QComboBox QAbstractItemView::item:selected { color: #1e3c72; background: #e8eef8; }
        """.replace("ARROW_PATH", arrow))
