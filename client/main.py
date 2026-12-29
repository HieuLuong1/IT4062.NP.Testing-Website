import os
import sys

# Ép dùng X11/XWayland trên WSLg để lệnh move(x, y) căn giữa hoạt động chuẩn
if "WAYLAND_DISPLAY" in os.environ and ("WSL_DISTRO_NAME" in os.environ or "WSL_INTEROP" in os.environ):
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

from dotenv import load_dotenv
from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtCore import QTimer

from ui.splash_view import SplashScreen
from ui.auth_view import AuthView
from ui.app_window import AppWindow
from network import NetworkClient
from ui.theme import apply_theme

# Nạp biến từ file .env (nếu có) ở thư mục dự án
load_dotenv()


class AppController:
    def __init__(self):
        # 1. Lấy IP & Port của Server C từ CLI -> .env -> mặc định (127.0.0.1:9090)
        host = sys.argv[1] if len(sys.argv) > 1 else os.getenv("NETWORK_HOST", "127.0.0.1")
        port = int(sys.argv[2]) if len(sys.argv) > 2 else int(os.getenv("NETWORK_PORT", "9090"))
        self.network = NetworkClient(host=host, port=port)

        # 2. Tính kích thước cửa sổ chuẩn theo màn hình
        screen = QGuiApplication.primaryScreen().availableGeometry()
        self.app_w = max(1080, int(screen.width() * 0.65))
        self.app_h = max(700, int(screen.height() * 0.75))
        splash_w = int(self.app_w * 0.60)
        splash_h = int(self.app_h * 0.55)

        # 3. Khởi tạo views
        self.splash = SplashScreen(w=splash_w, h=splash_h)
        self.auth_win = AuthView(w=self.app_w, h=self.app_h)
        self.app_win = None

        # Kết nối sự kiện đăng nhập / đăng ký từ AuthView
        self.auth_win.login_requested.connect(self._handle_login)
        self.auth_win.register_requested.connect(self._handle_register)

    def _center_window(self, widget):
        screen = QGuiApplication.primaryScreen().availableGeometry()
        geo = widget.frameGeometry()
        geo.moveCenter(screen.center())
        widget.move(geo.topLeft())

    def start(self):
        self.splash.show()
        self._center_window(self.splash)
        QTimer.singleShot(500, self._init_network) # Gọi connect để bắt tay 3 bước TCP
        QTimer.singleShot(2000, self._show_auth)

    def _init_network(self):
        if not self.network.connect():
            print(f"[Warning] Chưa kết nối được Server C tại {self.network.host}:{self.network.port}!")

    def _show_auth(self):
        self.splash.finish(self.auth_win)
        self.auth_win.show()
        self._center_window(self.auth_win)

    def _handle_login(self, email: str, pwd: str):
        res = self.network.login(email, pwd)
        if res.get("success"):
            user_info = {
                "user_id": res.get("user_id", 0),
                "email": res.get("email"),
                "name": res.get("name"),
                "role": res.get("role")
            }
            self._show_app_window(user_info)
        else:
            err = res.get("message", "Lỗi không xác định")
            if err == "DISCONNECTED":
                msg = f"Không thể kết nối tới Server C tại {self.network.host}:{self.network.port}! Hãy đảm bảo server đang chạy."
            elif err == "TIMEOUT":
                msg = "Máy chủ phản hồi quá lâu (Timeout)!"
            else:
                msg = err
            QMessageBox.critical(self.auth_win, "Lỗi đăng nhập", msg)

    def _handle_register(self, email: str, pwd: str, name: str, role: str):
        res = self.network.register(email, pwd, name, role)
        if res.get("success"):
            QMessageBox.information(
                self.auth_win,
                "Đăng ký thành công",
                res.get("message", "Đăng ký tài khoản thành công! Vui lòng chờ Admin phê duyệt.")
            )
            self.auth_win.register_form.clear_inputs()
            self.auth_win.stack.setCurrentIndex(0)
        else:
            QMessageBox.critical(self.auth_win, "Lỗi đăng ký", f"Không thể đăng ký: {res.get('message')}")

    def _show_app_window(self, user_info: dict):
        self.auth_win.hide()
        self.app_win = AppWindow(
            network=self.network,
            user_info=user_info,
            w=self.app_w,
            h=self.app_h
        )
        self.app_win.logout_requested.connect(self._handle_logout)
        self.app_win.show()
        self._center_window(self.app_win)

    def _handle_logout(self):
        if self.app_win:
            self.app_win.close()
            self.app_win = None
        self.network.logout()
        self.auth_win.login_form.txt_pwd.clear()
        self.auth_win.show()
        self._center_window(self.auth_win)


def main():
    app = QApplication(sys.argv) # Luồng giao diện chính của hệ thống
    # Hộp thoại mở thành cửa sổ riêng cũng nhận palette chung thay vì màu dark mode.
    apply_theme(app)
    controller = AppController()
    controller.start()
    sys.exit(app.exec()) # Gọi vòng lặp while(1) để bắt sự kiện send với recv


if __name__ == "__main__":
    main()