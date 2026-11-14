"""Top bar dùng chung: logo, tài khoản, thông báo và nút đăng xuất."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QWidget, QLabel, QHBoxLayout
from ui.components.icon_buttons import AvatarButton, BellButton, LogoutButton


class TopBar(QWidget):
    """Chỉ hiển thị và phát sự kiện; cửa sổ cha quyết định xử lý sự kiện."""
    profile_clicked = pyqtSignal()
    notification_clicked = pyqtSignal()
    logout_clicked = pyqtSignal()

    def __init__(self, user_info=None, parent=None):
        super().__init__(parent)
        self.user_info = user_info or {}
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)  # QWidget con cần bật vẽ nền stylesheet.
        self.setFixedHeight(54)
        self.setStyleSheet("background-color: #1e3c72;")
        top_layout = QHBoxLayout(self)
        top_layout.setContentsMargins(18, 0, 18, 0)
        top_layout.setSpacing(12)

        lbl_logo = QLabel("SOICTest")
        lbl_logo.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        lbl_logo.setStyleSheet("color: #ffffff; letter-spacing: 0.5px;")
        top_layout.addWidget(lbl_logo)
        top_layout.addStretch()

        self.btn_avatar = AvatarButton()
        self.btn_avatar.setToolTip(f"{self.user_info.get('name')}\n{self.user_info.get('email')}")
        self.btn_avatar.clicked.connect(self.profile_clicked.emit)

        self.btn_bell = BellButton()
        self.btn_bell.setToolTip("Thông báo")
        self.btn_bell.clicked.connect(self.notification_clicked.emit)

        self.btn_logout = LogoutButton()
        self.btn_logout.setToolTip("Đăng xuất")
        self.btn_logout.clicked.connect(self.logout_clicked.emit)

        top_layout.addWidget(self.btn_avatar)
        top_layout.addWidget(self.btn_bell)
        top_layout.addWidget(self.btn_logout)

    def set_user_info(self, user_info):
        """Cập nhật tooltip khi thông tin tài khoản thay đổi."""
        self.user_info = user_info
        self.btn_avatar.setToolTip(f"{user_info.get('name')}\n{user_info.get('email')}")
