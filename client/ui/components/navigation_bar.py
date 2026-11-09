from PyQt6.QtCore import Qt, QPoint, pyqtSignal
from PyQt6.QtGui import QFont, QColor, QPainter, QPen, QBrush
from PyQt6.QtWidgets import (
    QWidget, QLabel, QPushButton, QVBoxLayout, 
    QHBoxLayout, QMenu, QMessageBox
)

# --- ICON COMPONENTS (VẼ BẰNG QPAINTER) ---

class _TopBarIconButton(QPushButton):
    def __init__(self, size: int = 34, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border-radius: 17px;
                border: none;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.15);
            }
            QPushButton:pressed {
                background-color: rgba(255, 255, 255, 0.25);
            }
        """)

class _AvatarButton(_TopBarIconButton):
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#ffffff"), 1.8)
        painter.setPen(pen)
        painter.setBrush(QBrush(QColor(255, 255, 255, 40)))
        painter.drawEllipse(11, 6, 12, 12)
        painter.drawArc(6, 18, 22, 16, 0, 180 * 16)

class _BellButton(_TopBarIconButton):
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#ffffff"), 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawArc(9, 9, 16, 14, 0, 180 * 16)
        painter.drawLine(9, 16, 7, 21)
        painter.drawLine(25, 16, 27, 21)
        painter.drawLine(7, 21, 27, 21)
        painter.drawArc(15, 21, 4, 3, 0, -180 * 16)
        # Chấm đỏ thông báo
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#ff4757"))
        painter.drawEllipse(21, 6, 6, 6)

class _LogoutButton(_TopBarIconButton):
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#ffffff"), 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(15, 8, 8, 8)
        painter.drawLine(8, 8, 8, 26)
        painter.drawLine(8, 26, 15, 26)
        painter.drawLine(13, 17, 25, 17)
        painter.drawLine(21, 13, 25, 17)
        painter.drawLine(21, 21, 25, 17)

class _HamburgerButton(QPushButton):
    room_selected = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(36, 30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border-radius: 4px;
                border: none;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.18);
            }
        """)
        self.menu = QMenu(self)
        self.menu.setStyleSheet("""
            QMenu {
                background-color: #ffffff;
                border: 1px solid #dcdcdc;
                border-radius: 8px;
                padding: 6px;
                font-family: 'Segoe UI';
                font-size: 13px;
            }
            QMenu::item {
                padding: 8px 24px;
                border-radius: 4px;
                color: #2c3e50;
            }
            QMenu::item:selected {
                background-color: #f0f4fa;
                color: #1e3c72;
                font-weight: 600;
            }
        """)
        act_my_room = self.menu.addAction("Phòng thi của bạn")
        act_practice = self.menu.addAction("Phòng luyện tập chung")
        act_my_room.triggered.connect(lambda: self.room_selected.emit("MY_EXAMS"))
        act_practice.triggered.connect(lambda: self.room_selected.emit("PRACTICE"))

    def enterEvent(self, event):
        pos = self.mapToGlobal(QPoint(0, self.height() + 2))
        self.menu.exec(pos)
        super().enterEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#ffffff"), 2.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(9, 8, 27, 8)
        painter.drawLine(9, 15, 27, 15)
        painter.drawLine(9, 22, 27, 22)


# --- COMPONENT CHÍNH DÙNG CHUNG ---

class NavigationBar(QWidget):
    """
    Component thanh điều hướng kép (Top Bar + Sub Bar) dùng chung cho mọi màn hình.
    """
    logout_clicked = pyqtSignal()
    profile_clicked = pyqtSignal()
    notification_clicked = pyqtSignal()
    navigation_selected = pyqtSignal(str) # "MY_EXAMS" hoặc "PRACTICE"

    def __init__(self, user_info=None, parent=None):
        super().__init__(parent)
        self.user_info = user_info or {"name": "User", "email": "user@sis.hust.edu.vn", "role": "STUDENT"}
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 1. Top Bar (Màu xanh thương hiệu #1e3c72)
        top_bar = QWidget()
        top_bar.setFixedHeight(54)
        top_bar.setStyleSheet("background-color: #1e3c72;")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(18, 0, 18, 0)
        top_layout.setSpacing(12)

        lbl_logo = QLabel("SOICTest")
        lbl_logo.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        lbl_logo.setStyleSheet("color: #ffffff; letter-spacing: 0.5px;")
        top_layout.addWidget(lbl_logo)
        top_layout.addStretch()

        self.btn_avatar = _AvatarButton()
        self.btn_avatar.setToolTip(f"{self.user_info.get('name')}\n{self.user_info.get('email')}")
        self.btn_avatar.clicked.connect(self._on_profile)

        self.btn_bell = _BellButton()
        self.btn_bell.setToolTip("Thông báo")
        self.btn_bell.clicked.connect(self.notification_clicked.emit)

        self.btn_logout = _LogoutButton()
        self.btn_logout.setToolTip("Đăng xuất")
        self.btn_logout.clicked.connect(self._on_logout)

        top_layout.addWidget(self.btn_avatar)
        top_layout.addWidget(self.btn_bell)
        top_layout.addWidget(self.btn_logout)
        layout.addWidget(top_bar)

        # 2. Sub Bar (Màu xanh nhạt hơn #2a5298)
        sub_bar = QWidget()
        sub_bar.setFixedHeight(38)
        sub_bar.setStyleSheet("background-color: #2a5298;")
        sub_layout = QHBoxLayout(sub_bar)
        sub_layout.setContentsMargins(14, 0, 14, 0)
        sub_layout.setSpacing(10)

        self.btn_hamburger = _HamburgerButton()
        self.btn_hamburger.room_selected.connect(self.navigation_selected.emit)
        sub_layout.addWidget(self.btn_hamburger)

        lbl_hint = QLabel("Danh mục phòng")
        lbl_hint.setFont(QFont("Segoe UI", 10))
        lbl_hint.setStyleSheet("color: #d8e3f0;")
        sub_layout.addWidget(lbl_hint)
        sub_layout.addStretch()

        self.lbl_role = QLabel(f"Vai trò: {self.user_info.get('role', 'STUDENT')}")
        self.lbl_role.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        self.lbl_role.setStyleSheet("color: #cbdcf7; padding-right: 4px;")
        sub_layout.addWidget(self.lbl_role)
        layout.addWidget(sub_bar)

    def set_user_info(self, user_info: dict):
        """Cập nhật lại thông tin user hiển thị khi cần."""
        self.user_info = user_info
        self.lbl_role.setText(f"Vai trò: {self.user_info.get('role', 'STUDENT')}")
        self.btn_avatar.setToolTip(f"{self.user_info.get('name')}\n{self.user_info.get('email')}")

    def _on_profile(self):
        self.profile_clicked.emit()
        QMessageBox.information(
            self, "Thông tin cá nhân",
            f"Họ tên: {self.user_info.get('name', 'N/A')}\n"
            f"Email: {self.user_info.get('email', 'N/A')}\n"
            f"Vai trò: {self.user_info.get('role', 'N/A')}"
        )

    def _on_logout(self):
        confirm = QMessageBox.question(
            self, "Xác nhận", "Bạn có chắc chắn muốn đăng xuất?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if confirm == QMessageBox.StandardButton.Yes:
            self.logout_clicked.emit()