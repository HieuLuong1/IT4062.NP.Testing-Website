from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout,
    QComboBox, QMessageBox, QStackedWidget
)
from ui.components.custom_inputs import StyledLineEdit, PrimaryButton


class LoginForm(QWidget):
    """Component Form đăng nhập."""
    submit_login = pyqtSignal(str, str)
    go_register = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(16)

        title = QLabel("ĐĂNG NHẬP")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 26px; font-weight: bold; color: #1e3c72; margin-bottom: 10px;")

        self.txt_email = StyledLineEdit("Email (@sis.hust.edu.vn)")
        self.txt_pwd = StyledLineEdit("Mật khẩu", is_password=True)

        btn_submit = PrimaryButton("Đăng nhập")
        btn_submit.clicked.connect(self._on_submit)

        btn_switch = PrimaryButton("Chưa có tài khoản? Đăng ký ngay")
        btn_switch.setStyleSheet("color: #2a5298; background: transparent; border: none; font-size: 13px;")
        btn_switch.clicked.connect(self.go_register.emit)

        layout.addWidget(title)
        layout.addWidget(self.txt_email)
        layout.addWidget(self.txt_pwd)
        layout.addWidget(btn_submit)
        layout.addWidget(btn_switch)

    def _on_submit(self):
        email = self.txt_email.text().strip()
        pwd = self.txt_pwd.text().strip()
        if not email or not pwd:
            QMessageBox.warning(self, "Lỗi", "Vui lòng nhập đủ Email và Mật khẩu!")
            return
        self.submit_login.emit(email, pwd)


class RegisterForm(QWidget):
    """Component Form đăng ký."""
    submit_register = pyqtSignal(str, str, str, str)
    go_login = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(14)

        title = QLabel("ĐĂNG KÝ TÀI KHOẢN")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 24px; font-weight: bold; color: #1e3c72; margin-bottom: 8px;")

        self.txt_email = StyledLineEdit("Email")
        self.txt_name = StyledLineEdit("Họ và tên")
        self.txt_pwd = StyledLineEdit("Mật khẩu", is_password=True)

        self.cb_role = QComboBox()
        self.cb_role.addItems(["Sinh viên (student)", "Giảng viên (teacher)"])
        self.cb_role.setStyleSheet("""
            QComboBox {
                padding: 10px; font-size: 14px;
                border: 1px solid #dcdcdc; border-radius: 6px; background-color: #fafafa;
            }
        """)

        btn_submit = PrimaryButton("Tạo tài khoản")
        btn_submit.clicked.connect(self._on_submit)

        btn_switch = PrimaryButton("Đã có tài khoản? Quay lại Đăng nhập")
        btn_switch.setStyleSheet("color: #2a5298; background: transparent; border: none; font-size: 13px;")
        btn_switch.clicked.connect(self.go_login.emit)

        layout.addWidget(title)
        layout.addWidget(self.txt_email)
        layout.addWidget(self.txt_name)
        layout.addWidget(self.txt_pwd)
        layout.addWidget(self.cb_role)
        layout.addWidget(btn_submit)
        layout.addWidget(btn_switch)

    def _on_submit(self):
        email = self.txt_email.text().strip()
        name = self.txt_name.text().strip()
        pwd = self.txt_pwd.text().strip()
        role = "student" if "student" in self.cb_role.currentText() else "teacher"

        if not email or not name or not pwd:
            QMessageBox.warning(self, "Lỗi", "Vui lòng điền đủ tất cả các trường!")
            return
        self.submit_register.emit(email, pwd, name, role)


class AuthView(QWidget):
    """Cửa sổ bao bọc chứa 2 form điều hướng."""
    login_requested = pyqtSignal(str, str)
    register_requested = pyqtSignal(str, str, str, str)

    def __init__(self, w: int = 1080, h: int = 700):
        super().__init__()
        self.setWindowTitle("SOICTest - Xác thực tài khoản")
        self.resize(w, h)
        self.setMinimumSize(960, 640)

        self.stack = QStackedWidget(self)
        self.login_form = LoginForm()
        self.register_form = RegisterForm()

        self.stack.addWidget(self.login_form)
        self.stack.addWidget(self.register_form)

        # Chuyển đổi qua lại giữa 2 form
        self.login_form.go_register.connect(lambda: self.stack.setCurrentIndex(1))
        self.register_form.go_login.connect(lambda: self.stack.setCurrentIndex(0))

        # Forward tín hiệu ra ngoài controller
        self.login_form.submit_login.connect(self.login_requested.emit)
        self.register_form.submit_register.connect(self.register_requested.emit)

        layout = QHBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()
        layout.addWidget(self.stack)
        layout.addStretch()