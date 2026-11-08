from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QLabel, QLineEdit, QPushButton, 
    QVBoxLayout, QHBoxLayout, QComboBox, QMessageBox, QStackedWidget
)

class AuthView(QWidget):
    """Giao diện xác thực: hỗ trợ chuyển đổi linh hoạt giữa Login và Register."""
    
    # Tín hiệu gửi ra ngoài cho network xử lý khi người dùng ấn nút
    login_requested = pyqtSignal(str, str)             # (email, password)
    register_requested = pyqtSignal(str, str, str, str)  # (email, password, fullname, role)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("SOICTest - Xác thực tài khoản")
        self.setFixedSize(420, 520)

        # Sử dụng StackedWidget để chứa 2 view: 0 là Login, 1 là Register
        self.stack = QStackedWidget(self)
        self.login_widget = self._create_login_widget()
        self.register_widget = self._create_register_widget()

        self.stack.addWidget(self.login_widget)
        self.stack.addWidget(self.register_widget)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(self.stack)

    def _create_login_widget(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(15)

        title = QLabel("ĐĂNG NHẬP")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1e3c72; margin-bottom: 10px;")
        layout.addWidget(title)

        self.txt_login_email = QLineEdit()
        self.txt_login_email.setPlaceholderText("Email (@sis.hust.edu.vn)")
        self.txt_login_email.setStyleSheet(self._input_style())
        layout.addWidget(self.txt_login_email)

        self.txt_login_pwd = QLineEdit()
        self.txt_login_pwd.setPlaceholderText("Mật khẩu")
        self.txt_login_pwd.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_login_pwd.setStyleSheet(self._input_style())
        layout.addWidget(self.txt_login_pwd)

        btn_login = QPushButton("Đăng nhập")
        btn_login.setStyleSheet(self._btn_primary_style())
        btn_login.clicked.connect(self._handle_login)
        layout.addWidget(btn_login)

        layout.addStretch()
        btn_go_register = QPushButton("Chưa có tài khoản? Đăng ký")
        btn_go_register.setStyleSheet(self._btn_link_style())
        btn_go_register.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        layout.addWidget(btn_go_register)

        return w

    def _create_register_widget(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(12)

        title = QLabel("ĐĂNG KÝ")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1e3c72; margin-bottom: 5px;")
        layout.addWidget(title)

        self.txt_reg_email = QLineEdit()
        self.txt_reg_email.setPlaceholderText("Email đăng ký")
        self.txt_reg_email.setStyleSheet(self._input_style())
        layout.addWidget(self.txt_reg_email)

        self.txt_reg_name = QLineEdit()
        self.txt_reg_name.setPlaceholderText("Họ và tên")
        self.txt_reg_name.setStyleSheet(self._input_style())
        layout.addWidget(self.txt_reg_name)

        self.txt_reg_pwd = QLineEdit()
        self.txt_reg_pwd.setPlaceholderText("Mật khẩu")
        self.txt_reg_pwd.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_reg_pwd.setStyleSheet(self._input_style())
        layout.addWidget(self.txt_reg_pwd)

        self.cb_role = QComboBox()
        self.cb_role.addItems(["Sinh viên (student)", "Giảng viên (teacher)"])
        self.cb_role.setStyleSheet(self._input_style())
        layout.addWidget(self.cb_role)

        btn_register = QPushButton("Tạo tài khoản")
        btn_register.setStyleSheet(self._btn_primary_style())
        btn_register.clicked.connect(self._handle_register)
        layout.addWidget(btn_register)

        layout.addStretch()
        btn_go_login = QPushButton("Đã có tài khoản? Quay lại Đăng nhập")
        btn_go_login.setStyleSheet(self._btn_link_style())
        btn_go_login.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        layout.addWidget(btn_go_login)

        return w

    def _handle_login(self):
        email = self.txt_login_email.text().strip()
        pwd = self.txt_login_pwd.text().strip()
        if not email or not pwd:
            QMessageBox.warning(self, "Lỗi", "Vui lòng nhập đầy đủ thông tin đăng nhập!")
            return
        self.login_requested.emit(email, pwd)

    def _handle_register(self):
        email = self.txt_reg_email.text().strip()
        name = self.txt_reg_name.text().strip()
        pwd = self.txt_reg_pwd.text().strip()
        role = "student" if "student" in self.cb_role.currentText() else "teacher"

        if not email or not name or not pwd:
            QMessageBox.warning(self, "Lỗi", "Vui lòng điền đủ tất cả các trường!")
            return
        self.register_requested.emit(email, pwd, name, role)

    def _input_style(self):
        return """
            QLineEdit, QComboBox {
                padding: 9px;
                font-size: 13px;
                border: 1px solid #dcdcdc;
                border-radius: 6px;
                background-color: #fafafa;
            }
            QLineEdit:focus, QComboBox:focus {
                border: 1.5px solid #1e3c72;
                background-color: #ffffff;
            }
        """

    def _btn_primary_style(self):
        return """
            QPushButton {
                background-color: #1e3c72;
                color: white;
                font-size: 14px;
                font-weight: bold;
                padding: 10px;
                border-radius: 6px;
            }
            QPushButton:hover { background-color: #2a5298; }
            QPushButton:pressed { background-color: #162d56; }
        """

    def _btn_link_style(self):
        return "color: #2a5298; background: transparent; border: none; font-size: 12px;"