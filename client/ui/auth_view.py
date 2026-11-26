from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QFrame, QLabel, QVBoxLayout, QHBoxLayout,
    QPushButton, QMessageBox, QStackedWidget
)
from ui.components.custom_inputs import StyledLineEdit, PrimaryButton


TAB_ACTIVE_STYLE = """
    QPushButton {
        background-color: #1e3c72;
        color: #ffffff;
        font-size: 13px;
        font-weight: 600;
        padding: 9px 14px;
        border-radius: 6px;
        border: none;
    }
"""

TAB_INACTIVE_STYLE = """
    QPushButton {
        background-color: #f1f5f9;
        color: #475569;
        font-size: 13px;
        font-weight: 600;
        padding: 9px 14px;
        border-radius: 6px;
        border: 1px solid #e2e8f0;
    }
    QPushButton:hover {
        background-color: #e2e8f0;
        color: #1e3c72;
    }
"""


class LoginForm(QFrame):
    """Component Form đăng nhập theo phong cách card đồng bộ với RoomForm."""
    submit_login = pyqtSignal(str, str)
    go_register = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("authCard")
        self.setFixedWidth(440)
        self.setStyleSheet("""
            QFrame#authCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 12px;
            }
            QFrame#authCard QLabel { color: #334155; font-size: 13px; }
            QFrame#authCard QLineEdit { color: #1f2937; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 28, 30, 26)
        layout.setSpacing(12)

        brand = QLabel("SOICTest")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand.setStyleSheet("font-size: 13px; font-weight: bold; color: #2a5298; letter-spacing: 1px;")

        title = QLabel("ĐĂNG NHẬP")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 25px; font-weight: bold; color: #1e3c72;")

        subtitle = QLabel("Sử dụng email HUST đã được phê duyệt để vào hệ thống.")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color: #64748b; font-size: 13px; margin-bottom: 6px;")

        self.txt_email = StyledLineEdit("Email (@sis.hust.edu.vn hoặc @hust.edu.vn)")
        self.txt_pwd = StyledLineEdit("Mật khẩu", is_password=True)
        self.txt_email.returnPressed.connect(self._on_submit)
        self.txt_pwd.returnPressed.connect(self._on_submit)

        btn_submit = PrimaryButton("Đăng nhập")
        btn_submit.clicked.connect(self._on_submit)

        btn_switch = QPushButton("Chưa có tài khoản? Đăng ký ngay")
        btn_switch.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_switch.setStyleSheet("""
            QPushButton {
                color: #2a5298; background: transparent; border: none;
                font-size: 13px; font-weight: 600; padding: 6px;
            }
            QPushButton:hover { color: #1e3c72; text-decoration: underline; }
        """)
        btn_switch.clicked.connect(self.go_register.emit)

        layout.addWidget(brand)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(QLabel("Email trường"))
        layout.addWidget(self.txt_email)
        layout.addWidget(QLabel("Mật khẩu"))
        layout.addWidget(self.txt_pwd)
        layout.addSpacing(4)
        layout.addWidget(btn_submit)
        layout.addWidget(btn_switch)

    def _on_submit(self):
        email = self.txt_email.text().strip()
        pwd = self.txt_pwd.text().strip()
        if not email or not pwd:
            QMessageBox.warning(self, "Lỗi", "Vui lòng nhập đủ Email và Mật khẩu!")
            return
        self.submit_login.emit(email, pwd)


class RegisterForm(QFrame):
    """Component Form đăng ký với 2 tab chọn nhanh Sinh viên / Giảng viên."""
    submit_register = pyqtSignal(str, str, str, str)
    go_login = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._selected_role = "student"
        self.setObjectName("authCard")
        self.setFixedWidth(440)
        self.setStyleSheet("""
            QFrame#authCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 12px;
            }
            QFrame#authCard QLabel { color: #334155; font-size: 13px; }
            QFrame#authCard QLineEdit { color: #1f2937; }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 26, 30, 24)
        layout.setSpacing(10)

        brand = QLabel("SOICTest")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand.setStyleSheet("font-size: 13px; font-weight: bold; color: #2a5298; letter-spacing: 1px;")

        title = QLabel("ĐĂNG KÝ TÀI KHOẢN")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 23px; font-weight: bold; color: #1e3c72;")

        subtitle = QLabel("Chọn đối tượng đăng ký. Tài khoản mới sẽ chờ Admin phê duyệt.")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color: #64748b; font-size: 12px; margin-bottom: 4px;")

        # 2 tab chọn vai trò: người dùng bấm tab, không cần nhập tay role
        role_tabs = QHBoxLayout()
        role_tabs.setSpacing(8)
        self.btn_tab_student = QPushButton("Sinh viên")
        self.btn_tab_teacher = QPushButton("Giảng viên")
        self.btn_tab_student.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_tab_teacher.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_tab_student.clicked.connect(lambda: self._select_role("student"))
        self.btn_tab_teacher.clicked.connect(lambda: self._select_role("teacher"))
        role_tabs.addWidget(self.btn_tab_student)
        role_tabs.addWidget(self.btn_tab_teacher)

        self.txt_email = StyledLineEdit("Email sinh viên (@sis.hust.edu.vn)")
        self.txt_name = StyledLineEdit("Họ và tên đầy đủ")
        self.txt_pwd = StyledLineEdit("Mật khẩu", is_password=True)
        self.txt_email.returnPressed.connect(self._on_submit)
        self.txt_name.returnPressed.connect(self._on_submit)
        self.txt_pwd.returnPressed.connect(self._on_submit)

        self.lbl_hint = QLabel("Sinh viên bắt buộc dùng email đuôi @sis.hust.edu.vn")
        self.lbl_hint.setStyleSheet("color: #64748b; font-size: 12px;")

        btn_submit = PrimaryButton("Tạo tài khoản")
        btn_submit.clicked.connect(self._on_submit)

        btn_switch = QPushButton("Đã có tài khoản? Quay lại Đăng nhập")
        btn_switch.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_switch.setStyleSheet("""
            QPushButton {
                color: #2a5298; background: transparent; border: none;
                font-size: 13px; font-weight: 600; padding: 6px;
            }
            QPushButton:hover { color: #1e3c72; text-decoration: underline; }
        """)
        btn_switch.clicked.connect(self.go_login.emit)

        layout.addWidget(brand)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addLayout(role_tabs)
        layout.addWidget(QLabel("Email trường"))
        layout.addWidget(self.txt_email)
        layout.addWidget(QLabel("Họ và tên"))
        layout.addWidget(self.txt_name)
        layout.addWidget(QLabel("Mật khẩu"))
        layout.addWidget(self.txt_pwd)
        layout.addWidget(self.lbl_hint)
        layout.addSpacing(2)
        layout.addWidget(btn_submit)
        layout.addWidget(btn_switch)

        self._select_role("student")

    def _select_role(self, role: str):
        self._selected_role = role
        if role == "student":
            self.btn_tab_student.setStyleSheet(TAB_ACTIVE_STYLE)
            self.btn_tab_teacher.setStyleSheet(TAB_INACTIVE_STYLE)
            self.txt_email.setPlaceholderText("Email sinh viên (@sis.hust.edu.vn)")
            self.lbl_hint.setText("Sinh viên bắt buộc dùng email đuôi @sis.hust.edu.vn")
        else:
            self.btn_tab_student.setStyleSheet(TAB_INACTIVE_STYLE)
            self.btn_tab_teacher.setStyleSheet(TAB_ACTIVE_STYLE)
            self.txt_email.setPlaceholderText("Email giảng viên (@hust.edu.vn)")
            self.lbl_hint.setText("Giảng viên dùng email đuôi @hust.edu.vn hoặc @soict.hust.edu.vn")

    def clear_inputs(self):
        self.txt_email.clear()
        self.txt_name.clear()
        self.txt_pwd.clear()

    def _on_submit(self):
        email = self.txt_email.text().strip()
        name = self.txt_name.text().strip()
        pwd = self.txt_pwd.text().strip()

        if not email or not name or not pwd:
            QMessageBox.warning(self, "Lỗi", "Vui lòng điền đủ tất cả các trường!")
            return
        self.submit_register.emit(email, pwd, name, self._selected_role)


class AuthView(QWidget):
    """Cửa sổ bao bọc chứa 2 form điều hướng."""
    login_requested = pyqtSignal(str, str)
    register_requested = pyqtSignal(str, str, str, str)

    def __init__(self, w: int = 1080, h: int = 700):
        super().__init__()
        self.setWindowTitle("SOICTest - Xác thực tài khoản")
        self.resize(w, h)
        self.setMinimumSize(960, 640)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("authView")
        self.setStyleSheet("QWidget#authView { background-color: #f7f9fa; }")

        self.stack = QStackedWidget(self)
        self.login_form = LoginForm()
        self.register_form = RegisterForm()

        self.stack.addWidget(self.login_form)
        self.stack.addWidget(self.register_form)

        self.login_form.go_register.connect(lambda: self.stack.setCurrentIndex(1))
        self.register_form.go_login.connect(lambda: self.stack.setCurrentIndex(0))

        self.login_form.submit_login.connect(self.login_requested.emit)
        self.register_form.submit_register.connect(self.register_requested.emit)

        layout = QHBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()
        layout.addWidget(self.stack, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()
