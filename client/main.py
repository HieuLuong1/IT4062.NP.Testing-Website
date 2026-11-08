import sys
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer

from ui.splash_view import SplashScreen
from ui.auth_view import AuthView

def main():
    app = QApplication(sys.argv)

    # 1. Bật màn hình Splash Screen
    splash = SplashScreen()
    splash.show()

    # 2. Khởi tạo sẵn cửa sổ đăng nhập / đăng ký
    auth_win = AuthView()

    # Xử lý sự kiện khi bấm nút (tạm in log test trước khi nối socket mạng)
    auth_win.login_requested.connect(
        lambda email, pwd: print(f"[UI Event] LOGIN: email={email}")
    )
    auth_win.register_requested.connect(
        lambda email, pwd, name, role: print(f"[UI Event] REGISTER: email={email}, name={name}, role={role}")
    )

    # 3. Sau đúng 2 giây (2000ms), đóng splash và mở cửa sổ đăng nhập
    def open_auth():
        splash.finish(auth_win)
        auth_win.show()

    QTimer.singleShot(2000, open_auth)

    sys.exit(app.exec())

if __name__ == "__main__":
    main()