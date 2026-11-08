from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QColor, QPainter, QLinearGradient
from PyQt6.QtWidgets import QSplashScreen

class SplashScreen(QSplashScreen):
    """Màn hình Splash Screen hiện Logo & Slogan khi mở app."""
    def __init__(self):
        super().__init__()
        self.resize(500, 300)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Nền Gradient màu xanh công nghệ HUST/SOICT
        gradient = QLinearGradient(0, 0, self.width(), self.height())
        gradient.setColorAt(0.0, QColor("#1e3c72"))
        gradient.setColorAt(1.0, QColor("#2a5298"))
        painter.setBrush(gradient)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.rect(), 14, 14)

        # Logo SOICTest
        painter.setPen(QColor("#ffffff"))
        painter.setFont(QFont("Segoe UI", 34, QFont.Weight.Bold))
        painter.drawText(0, 80, self.width(), 60, Qt.AlignmentFlag.AlignCenter, "SOICTest")

        # Slogan
        painter.setPen(QColor("#e0e6ed"))
        painter.setFont(QFont("Segoe UI", 13))
        painter.drawText(0, 150, self.width(), 35, Qt.AlignmentFlag.AlignCenter, "Ứng dụng thi trắc nghiệm cho sinh viên")

        # Dòng trạng thái nhỏ ở đáy
        painter.setPen(QColor("#a0b2c6"))
        painter.setFont(QFont("Segoe UI", 9))
        painter.drawText(0, 250, self.width(), 30, Qt.AlignmentFlag.AlignCenter, "Khởi tạo hệ thống...")