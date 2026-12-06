"""Ghép top bar và thanh danh mục dùng chung cho các màn hình sau đăng nhập."""
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QMessageBox
from ui.components.top_bar import TopBar
from ui.components.room_navigation import RoomNavigation


class NavigationBar(QWidget):
    """Giữ API cũ; các thành phần con chỉ phát tín hiệu lên đây."""
    logout_clicked = pyqtSignal()
    profile_clicked = pyqtSignal()
    notification_clicked = pyqtSignal()
    navigation_selected = pyqtSignal(str)

    def __init__(self, user_info=None, parent=None):
        """Ghép TopBar và RoomNavigation, nối các signal ra cửa sổ chính.

        user_info là dictionary thông tin hiển thị; parent là widget cha.
        Giữ alias các nút cũ để code tích hợp không cần thay đổi. Returns: None."""
        super().__init__(parent)
        self.user_info = user_info or {"name": "User", "email": "user@sis.hust.edu.vn", "role": "STUDENT"}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)  # Hai thanh nằm sát nhau, không có khe trống.
        self.top_bar = TopBar(self.user_info)
        self.room_navigation = RoomNavigation(self.user_info)
        layout.addWidget(self.top_bar)
        layout.addWidget(self.room_navigation)

        # Tín hiệu từ component con được xử lý/chuyển tiếp lên cửa sổ dùng NavigationBar.
        self.top_bar.profile_clicked.connect(self._on_profile)
        self.top_bar.logout_clicked.connect(self._on_logout)
        self.top_bar.notification_clicked.connect(self.notification_clicked.emit)
        self.room_navigation.navigation_selected.connect(self.navigation_selected.emit)

        # Giữ tên thuộc tính cũ để code tích hợp hiện có không cần sửa.
        self.btn_avatar = self.top_bar.btn_avatar
        self.btn_bell = self.top_bar.btn_bell
        self.btn_logout = self.top_bar.btn_logout
        self.btn_hamburger = self.room_navigation.btn_hamburger
        self.lbl_role = self.room_navigation.lbl_role

    def set_user_info(self, user_info):
        """Đồng bộ thông tin mới cho cả top bar và thanh danh mục.

        Args: user_info là dictionary tên, email, role. Returns: None."""
        self.user_info = user_info
        self.top_bar.set_user_info(user_info)
        self.room_navigation.set_user_info(user_info)

    def _on_profile(self):
        """Phát sự kiện hồ sơ và mở hộp thoại thông tin tài khoản hiện tại.

        Không truy vấn DB; dữ liệu lấy từ self.user_info. Returns: None."""
        self.profile_clicked.emit()
        QMessageBox.information(
            self, "Thông tin cá nhân",
            f"Họ tên: {self.user_info.get('name', 'N/A')}\n"
            f"Email: {self.user_info.get('email', 'N/A')}\n"
            f"Vai trò: {self.user_info.get('role', 'N/A')}"
        )

    def _on_logout(self):
        """Hỏi xác nhận rồi phát logout_clicked nếu người dùng chọn Yes.

        Cửa sổ/controller nhận signal mới quyết định bước tiếp theo. Hàm này
        không tự gửi LOGOUT qua TCP. Returns: None."""
        confirm = QMessageBox.question(
            self, "Xác nhận", "Bạn có chắc chắn muốn đăng xuất?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if confirm == QMessageBox.StandardButton.Yes:  # No hoặc đóng hộp thoại thì không phát yêu cầu đăng xuất.
            self.logout_clicked.emit()
