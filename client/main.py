import sys
from PyQt6.QtWidgets import QApplication, QMessageBox
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtCore import QTimer

from ui.splash_view import SplashScreen
from ui.auth_view import AuthView
from ui.app_window import AppWindow
from network import NetworkClient

class AppController:
    def __init__(self):
        # 1. Khởi tạo đối tượng mạng kết nối tới Server C
        self.network = NetworkClient(host="127.0.0.1", port=8080)

        # 2. Tính kích thước cửa sổ chuẩn theo màn hình
        screen = QGuiApplication.primaryScreen().availableGeometry()
        app_w = max(960, int(screen.width() * 0.55))
        app_h = max(640, int(screen.height() * 0.70))
        splash_w = int(app_w * 0.65)
        splash_h = int(app_h * 0.60)

        # 3. Khởi tạo views
        self.splash = SplashScreen(w=splash_w, h=splash_h)
        self.auth_win = AuthView(w=app_w, h=app_h)
        self.app_win = None

        self._center_window(self.splash)
        self._center_window(self.auth_win)

        # Kết nối sự kiện đăng nhập / đăng ký từ AuthView
        self.auth_win.login_requested.connect(self._handle_login)
        self.auth_win.register_requested.connect(self._handle_register)

    def _center_window(self, widget):
        screen = QGuiApplication.primaryScreen().availableGeometry()
        x = screen.x() + (screen.width() - widget.width()) // 2
        y = screen.y() + (screen.height() - widget.height()) // 2
        widget.move(x, y)

    def start(self):
        self.splash.show()
        # Thử kết nối TCP ở chế độ nền trong lúc chờ Splash Screen chạy
        QTimer.singleShot(500, self._init_network)
        QTimer.singleShot(2000, self._show_auth)

    def _init_network(self):
        if not self.network.connect():
            print("[Warning] Chưa bật server C! Vui lòng bật server C trước khi đăng nhập.")

    def _show_auth(self):
        self.splash.finish(self.auth_win)
        self.auth_win.show()

    def _handle_login(self, email: str, pwd: str):
        # Gọi login thực qua network.py
        res = self.network.login(email, pwd)
        if res.get("success"):
            user_info = {
                "email": res.get("email"),
                "name": res.get("name"),
                "role": res.get("role")
            }
            self._show_app_window(user_info)
        else:
            err = res.get("message", "Lỗi không xác định")
            if err == "DISCONNECTED":
                msg = "Không thể kết nối tới Server C! Hãy đảm bảo server đang chạy ở cổng 8080."
            elif err == "TIMEOUT":
                msg = "Máy chủ phản hồi quá lâu (Timeout)!"
            else:
                msg = f"Đăng nhập thất bại: {err}"
            QMessageBox.critical(self.auth_win, "Lỗi đăng nhập", msg)

    def _handle_register(self, email: str, pwd: str, name: str, role: str):
        res = self.network.register(email, pwd, name, role)
        if res.get("success"):
            QMessageBox.information(self.auth_win, "Thành công", "Đăng ký tài khoản thành công! Bạn có thể đăng nhập ngay.")
            self.auth_win.stack.setCurrentIndex(0) # Quay về form login
        else:
            QMessageBox.critical(self.auth_win, "Lỗi đăng ký", f"Không thể đăng ký: {res.get('message')}")

    def _show_app_window(self, user_info: dict):
        self.auth_win.hide()
        self.app_win = AppWindow(network=self.network, user_info=user_info)
        self.app_win.logout_requested.connect(self._handle_logout)
        self._center_window(self.app_win)
        self.app_win.show()

    def _handle_logout(self):
        if self.app_win:
            self.app_win.close()
            self.app_win = None
        self.auth_win.show()

def main():
    app = QApplication(sys.argv)
    controller = AppController()
    controller.start()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()