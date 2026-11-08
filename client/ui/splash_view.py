from PyQt6.QtCore import Qt, QRect, QTimer
from PyQt6.QtGui import QFont, QColor, QPainter, QPen, QLinearGradient
from PyQt6.QtWidgets import QSplashScreen

class SplashScreen(QSplashScreen):
    """Màn hình Splash Screen hiện Logo, Slogan và Spinner loading quay tròn."""
    def __init__(self, w: int = 580, h: int = 360):
        super().__init__()
        self.setFixedSize(w, h)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)

        # Góc xoay hiện tại của biểu tượng loading (0 - 360 độ)
        self.spinner_angle = 0

        # Timer kích hoạt cập nhật animation: 30ms (~33 FPS)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._update_spinner)
        self.timer.start(30)

    def _update_spinner(self):
        # Tăng góc quay mỗi chu kỳ
        self.spinner_angle = (self.spinner_angle + 12) % 360
        self.update()  # Kích hoạt vẽ lại giao diện

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()

        # 1. Vẽ nền Gradient xanh công nghệ
        gradient = QLinearGradient(0, 0, w, h)
        gradient.setColorAt(0.0, QColor("#1e3c72"))
        gradient.setColorAt(1.0, QColor("#2a5298"))
        painter.setBrush(gradient)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.rect(), 16, 16)

        # 2. Vẽ Logo SOICTest căn giữa
        painter.setPen(QColor("#ffffff"))
        painter.setFont(QFont("Segoe UI", 36, QFont.Weight.Bold))
        painter.drawText(QRect(0, int(h * 0.18), w, 60), Qt.AlignmentFlag.AlignCenter, "SOICTest")

        # 3. Vẽ Slogan
        painter.setPen(QColor("#e0e6ed"))
        painter.setFont(QFont("Segoe UI", 13))
        painter.drawText(QRect(0, int(h * 0.38), w, 40), Qt.AlignmentFlag.AlignCenter, "Ứng dụng thi trắc nghiệm cho sinh viên")

        # 4. Vẽ Spinner quay tròn
        spinner_size = 36
        cx = (w - spinner_size) // 2
        cy = int(h * 0.58)
        rect_spinner = QRect(cx, cy, spinner_size, spinner_size)

        # Vẽ vòng tròn mờ làm đế phía dưới
        pen_bg = QPen(QColor(255, 255, 255, 40), 3.5)
        pen_bg.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen_bg)
        painter.drawEllipse(rect_spinner)

        # Vẽ cung tròn nổi bật quay liên tục (góc mở 100 độ)
        pen_active = QPen(QColor("#ffffff"), 3.5)
        pen_active.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen_active)
        # Trong Qt góc tính bằng 1/16 độ
        painter.drawArc(rect_spinner, -self.spinner_angle * 16, 100 * 16)

        # 5. Dòng trạng thái nhỏ ở đáy
        painter.setPen(QColor("#a0b2c6"))
        painter.setFont(QFont("Segoe UI", 10))
        painter.drawText(QRect(0, int(h * 0.82), w, 30), Qt.AlignmentFlag.AlignCenter, "Đang khởi tạo kết nối mạng...")

    def closeEvent(self, event):
        """Dừng timer khi splash screen đóng để giải phóng tài nguyên."""
        self.timer.stop()
        super().closeEvent(event)