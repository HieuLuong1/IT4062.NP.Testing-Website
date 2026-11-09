from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QStackedWidget, QLabel
from ui.components.navigation_bar import NavigationBar

class AppWindow(QMainWindow):
    logout_requested = pyqtSignal()

    def __init__(self, network=None, user_info=None):
        super().__init__()
        self.network = network
        self.user_info = user_info or {"email": "user@sis.hust.edu.vn", "role": "STUDENT", "name": "Sinh viên"}

        self.setWindowTitle("SOICTest - Hệ thống thi trắc nghiệm")
        self.resize(1000, 680)

        # Container chính
        central_widget = QWidget()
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
        self.student_view = QLabel("Student View: Danh sách phòng thi và làm bài")
        self.student_view.setStyleSheet("font-size: 16px; background-color: #f7f9fa;")

        # Màn hình giảng viên
        self.teacher_view = QLabel("Teacher View: Quản lý ngân hàng câu hỏi & Đề thi")
        self.teacher_view.setStyleSheet("font-size: 16px; background-color: #f7f9fa;")

        # Màn hình admin
        self.admin_view = QLabel("Admin View: Quản trị tài khoản & Xem log hệ thống")
        self.admin_view.setStyleSheet("font-size: 16px; background-color: #f7f9fa;")

        self.content_stack.addWidget(self.student_view)
        self.content_stack.addWidget(self.teacher_view)
        self.content_stack.addWidget(self.admin_view)

        # Điều hướng theo Role
        role = self.user_info.get("role", "STUDENT").upper()
        if "TEACHER" in role:
            self.content_stack.setCurrentWidget(self.teacher_view)
        elif "ADMIN" in role:
            self.content_stack.setCurrentWidget(self.admin_view)
        else:
            self.content_stack.setCurrentWidget(self.student_view)

    def _on_navigation_change(self, target: str):
        if target == "MY_EXAMS":
            print("[Nav Event] Người dùng chọn: Phòng thi của bạn")
        elif target == "PRACTICE":
            print("[Nav Event] Người dùng chọn: Phòng luyện tập chung")