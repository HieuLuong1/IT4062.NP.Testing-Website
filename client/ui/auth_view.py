from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QLabel, QLineEdit, QPushButton, 
    QVBoxLayout, QHBoxLayout, QComboBox, QMessageBox, QStackedWidget
)

class AuthView(QWidget):
    """Giao diện xác thực: hỗ trợ chuyển đổi linh hoạt giữa Login và Register."""
    
    login_requested = pyqtSignal(str, str)
    register_requested = pyqtSignal(str, str, str, str)

    def __init__(self, w: int = 900, h: int = 600):
        super().__init__()
        self.setWindowTitle("SOICTest - Hệ thống thi trắc nghiệm")
        
        # Cố định kích thước cửa sổ theo thông số truyền vào (không bị co giãn méo mó)
        self.setFixedSize(w, h)

        # Sử dụng StackedWidget để chứa 2 view: 0 là Login, 1 là Register
        self.stack = QStackedWidget(self)
        self.login_widget = self._create_login_widget()
        self.register_widget = self._create_register_widget()

        self.stack.addWidget(self.login_widget)
        self.stack.addWidget(self.register_widget)

        # Căn giữa khung nhập liệu trong cửa sổ ứng dụng
        main_layout = QHBoxLayout(self)
        main_layout.addStretch()
        main_layout.addWidget(self.stack)
        main_layout.addStretch()

    def _create_login_widget(self):
        w = QWidget()
        w.setFixedWidth(400) # Khung form cố định 400px đẹp mắt ở giữa
        layout = QVBoxLayout(w)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(16)

        title = QLabel("ĐĂNG NHẬP")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 26px; font-weight: bold; color: #1e3c72; margin-bottom: 12px;")
        layout.addWidget(title)

        self.txt_login_email = QLineEdit()
        self.txt_login_email.setPlaceholderText("Email (@sis.hust.edu.vn / @hust.edu.vn)")
        self.txt_login_email.setStyleSheet(self._input_style())
        layout.addWidget(self.txt_login_email)

        self.txt_login_pwd = QLineEdit()
        self.txt_login_pwd.setPlaceholderText("Mật khẩu")
        self.txt_login_pwd.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_login_pwd.setStyleSheet(self._input_style())
        layout.addWidget(self.txt_login_pwd)

        btn_login = QPushButton("Đăng nhập")
        btn_login.setStyleSheet(self._btn_primary_style())
        btn_login.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_login.clicked.connect(self._handle_login)
        layout.addWidget(btn_login)

        btn_go_register = QPushButton("Chưa có tài khoản? Đăng ký ngay")
        btn_go_register.setStyleSheet(self._btn_link_style())
        btn_go_register.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_go_register.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        layout.addWidget(btn_go_register)

        return w

    def _create_register_widget(self):
        w = QWidget()
        w.setFixedWidth(400)
        layout = QVBoxLayout(w)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(14)

        title = QLabel("ĐĂNG KÝ TÀI KHOẢN")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 24px; font-weight: bold; color: #1e3c72; margin-bottom: 8px;")
        layout.addWidget(title)

        self.txt_reg_email = QLineEdit()
        self.txt_reg_email.setPlaceholderText("Email")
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
        btn_register.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_register.clicked.connect(self._handle_register)
        layout.addWidget(btn_register)

        btn_go_login = QPushButton("Đã có tài khoản? Quay lại Đăng nhập")
        btn_go_login.setStyleSheet(self._btn_link_style())
        btn_go_login.setCursor(Qt.CursorShape.PointingHandCursor)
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
                padding: 11px;
                font-size: 14px;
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
                font-size: 15px;
                font-weight: bold;
                padding: 12px;
                border-radius: 6px;
            }
            QPushButton:hover { background-color: #2a5298; }
            QPushButton:pressed { background-color: #162d56; }
        """

    def _btn_link_style(self):
        return "color: #2a5298; background: transparent; border: none; font-size: 13px; margin-top: 6px;"