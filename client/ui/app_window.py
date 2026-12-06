from ui.theme import apply_theme
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QStackedWidget, QLabel
from ui.components.navigation_bar import NavigationBar
from ui.teacher_view import TeacherView
from ui.admin_view import AdminView
from ui.student_view import StudentView


class AppWindow(QMainWindow):
    logout_requested = pyqtSignal()

    def __init__(self, network=None, user_info=None, w: int = 1080, h: int = 700):
        """Dựng cửa sổ chung và truyền phiên đăng nhập vào các trang theo vai trò."""
        super().__init__()
        apply_theme(self)
        self.network = network
        self.user_info = user_info or {"email": "user@sis.hust.edu.vn", "role": "STUDENT", "name": "Sinh viên"}

        self.setWindowTitle("SOICTest - Hệ thống thi trắc nghiệm")
        self.resize(w, h)
        self.setMinimumSize(960, 640)

        # Container chính
        central_widget = QWidget()
        central_widget.setObjectName("appSurface")
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 1. Nhúng Component NavigationBar dùng chung
        self.nav_bar = NavigationBar(user_info=self.user_info)
        self.nav_bar.logout_clicked.connect(self.logout_requested.emit)
        self.nav_bar.navigation_selected.connect(self._on_navigation_change)
        layout.addWidget(self.nav_bar)

        # 2. Vùng hiển thị màn hình con theo vai trò
        self.content_stack = QStackedWidget()
        self._init_views()
        layout.addWidget(self.content_stack)

        self.setCentralWidget(central_widget)

    def _init_views(self):
        # Màn hình sinh viên
        """Ghép các trang vào QStackedWidget và chọn trang theo vai trò.

        TeacherView nhận cùng network đã truyền vào cửa sổ chính để tạo phòng
        trên phiên đăng nhập hiện tại. Chọn trang chỉ phục vụ hiển thị; server
        vẫn kiểm tra quyền. Returns: None."""
        role = self.user_info.get("role", "STUDENT").upper()
        self.student_view = StudentView(self.network, auto_load=(role == "STUDENT"))

        # Màn hình giảng viên
        self.teacher_view = TeacherView(self.network, auto_load=(role == "TEACHER"))

        # Màn hình admin
        self.admin_view = AdminView(self.network, self.user_info)

        self.content_stack.addWidget(self.student_view)
        self.content_stack.addWidget(self.teacher_view)
        self.content_stack.addWidget(self.admin_view)

        # Điều hướng theo Role
        role = self.user_info.get("role", "STUDENT").upper()
        if "TEACHER" in role:
            self.content_stack.setCurrentWidget(self.teacher_view)  # Chỉ chọn trang; quyền tạo phòng vẫn do server kiểm tra.
        elif "ADMIN" in role:
            self.content_stack.setCurrentWidget(self.admin_view)
            self.admin_view.load_users()
        else:
            self.content_stack.setCurrentWidget(self.student_view)

    def _on_navigation_change(self, target: str):
        """Chuyển danh mục phòng theo lựa chọn điều hướng và vai trò hiện tại."""
        if self.user_info.get("role", "STUDENT").upper() == "STUDENT":
            self.student_view.show_category(target)  # Cả menu chung và tab trang đều dùng một luồng tải.
            return
        if self.user_info.get("role", "STUDENT").upper() == "TEACHER" and target == "MY_EXAMS":
            self.teacher_view.tabs.setCurrentIndex(0)
            self.teacher_view.browser.activate()
            return
        if target == "MY_EXAMS":
            print("[Nav Event] Người dùng chọn: Phòng thi của bạn")
        elif target == "PRACTICE":
            print("[Nav Event] Người dùng chọn: Phòng luyện tập chung")

    def closeEvent(self, event):
        """Kết thúc các worker nền trước khi giải phóng cửa sổ."""
        self.student_view.wait_for_request()
        self.teacher_view.wait_for_request()
        self.admin_view.wait_for_request()
        super().closeEvent(event)
