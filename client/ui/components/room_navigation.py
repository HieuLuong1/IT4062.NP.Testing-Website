"""Thanh danh mục bên dưới top bar; dùng menu hiện tại, không tạo sidebar mới."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QWidget, QLabel, QHBoxLayout
from ui.components.room_menu import RoomMenuButton
from ui.theme import apply_theme


class RoomNavigation(QWidget):
    navigation_selected = pyqtSignal(str)  # MY_EXAMS hoặc PRACTICE.

    def __init__(self, user_info=None, parent=None):
        """Dựng thanh danh mục phòng và nhãn vai trò.

        user_info là dictionary tài khoản, parent là widget cha. Sự kiện chọn
        menu được chuyển lên navigation_selected. Returns: None."""
        super().__init__(parent)
        self.user_info = user_info or {}
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)  # QWidget con cần bật vẽ nền stylesheet.
        self.setObjectName("roomNavigation")
        apply_theme(self)
        self.setFixedHeight(56)
        sub_layout = QHBoxLayout(self)
        sub_layout.setContentsMargins(14, 8, 14, 8)
        sub_layout.setSpacing(10)

        self.btn_hamburger = RoomMenuButton()
        self.btn_hamburger.room_selected.connect(self.navigation_selected.emit)  # Giữ nguyên mã MY_EXAMS/PRACTICE.
        sub_layout.addWidget(self.btn_hamburger)

        lbl_hint = QLabel("Danh mục phòng")
        lbl_hint.setFont(QFont("Segoe UI", 10))
        lbl_hint.setStyleSheet("color: #1e3c72; font-weight: 600;")
        sub_layout.addWidget(lbl_hint)
        sub_layout.addStretch()  # Đẩy nhãn vai trò về mép phải của thanh.

        self.lbl_role = QLabel(f"Vai trò: {self._role_label(self.user_info)}")
        self.lbl_role.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        self.lbl_role.setStyleSheet("color: #64748b; background: #f1f5f9; border: 1px solid #e2e8f0; border-radius: 6px; padding: 5px 10px;")
        self.lbl_role.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_role.setFixedHeight(32)
        sub_layout.addWidget(self.lbl_role, 0, Qt.AlignmentFlag.AlignVCenter)

    def set_user_info(self, user_info):
        """Cập nhật dictionary tài khoản và dòng chữ vai trò.

        Quyền thật được kiểm tra tại server, không dựa vào nhãn này. Returns: None."""
        self.user_info = user_info
        self.lbl_role.setText(f"Vai trò: {self._role_label(user_info)}")

    @staticmethod
    def _role_label(user_info):
        role = str(user_info.get("role", "student")).lower()
        return {"student": "Sinh viên", "teacher": "Giảng viên", "admin": "Quản trị viên"}.get(role, role)
