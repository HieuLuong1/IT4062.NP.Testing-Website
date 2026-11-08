import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtCore import QTimer

from ui.splash_view import SplashScreen
from ui.auth_view import AuthView

class AppController:
    """Bộ điều phối vòng đời, kích thước và căn giữa màn hình ứng dụng."""
    def __init__(self):
        # 1. Lấy thông số màn hình khả dụng (loại trừ Taskbar)
        screen = QGuiApplication.primaryScreen().availableGeometry()
        screen_w = screen.width()
        screen_h = screen.height()

        # 2. Tính kích thước cố định theo tỷ lệ màn hình (rộng ~55%, cao ~70%, không quá nhỏ)
        app_w = max(900, int(screen_w * 0.55))
        app_h = max(600, int(screen_h * 0.70))

        # Tỷ lệ cho Splash Screen (hài hòa với kích cỡ app)
        splash_w = int(app_w * 0.65)
        splash_h = int(app_h * 0.60)

        # 3. Khởi tạo các view với kích thước đã tính toán
        self.splash = SplashScreen(w=splash_w, h=splash_h)
        self.auth_win = AuthView(w=app_w, h=app_h)

        # Căn chính giữa màn hình desktop
        self._center_window(self.splash, screen)
        self._center_window(self.auth_win, screen)

        # Kết nối sự kiện nút bấm tạm thời
        self.auth_win.login_requested.connect(
            lambda email, pwd: print(f"[UI Event] LOGIN: email={email}")
        )
        self.auth_win.register_requested.connect(
            lambda email, pwd, name, role: print(f"[UI Event] REGISTER: email={email}, name={name}, role={role}")
        )

    def _center_window(self, widget, screen_geom):
        """Hàm trợ giúp di chuyển widget vào giữa màn hình."""
        x = screen_geom.x() + (screen_geom.width() - widget.width()) // 2
        y = screen_geom.y() + (screen_geom.height() - widget.height()) // 2
        widget.move(x, y)

    def start(self):
        # Hiển thị Splash Screen trước
        self.splash.show()
        # Đợi 2 giây chuyển sang AuthView
        QTimer.singleShot(2000, self._show_auth)

    def _show_auth(self):
        self.splash.finish(self.auth_win)
        self.auth_win.show()

def main():
    app = QApplication(sys.argv)
    controller = AppController()
    controller.start()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()