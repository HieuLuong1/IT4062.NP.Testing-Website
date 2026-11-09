from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QColor, QPainter, QLinearGradient
from PyQt6.QtWidgets import QSplashScreen, QVBoxLayout, QLabel

from ui.components.loading_spinner import LoadingSpinner

class SplashScreen(QSplashScreen):
    def __init__(self, w: int = 580, h: int = 360):
        super().__init__()
        self.setFixedSize(w, h)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)

        # Layout chứa các widget con
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, int(h * 0.15), 0, int(h * 0.12))
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 1. Logo
        lbl_logo = QLabel("SOICTest")
        lbl_logo.setFont(QFont("Segoe UI", 36, QFont.Weight.Bold))
        lbl_logo.setStyleSheet("color: white;")
        lbl_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 2. Slogan
        lbl_slogan = QLabel("Ứng dụng thi trắc nghiệm cho sinh viên")
        lbl_slogan.setFont(QFont("Segoe UI", 13))
        lbl_slogan.setStyleSheet("color: #e0e6ed;")
        lbl_slogan.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 3. Component Spinner độc lập
        self.spinner = LoadingSpinner(size=36, color="#ffffff", parent=self)

        # 4. Status
        lbl_status = QLabel("Đang khởi tạo kết nối mạng...")
        lbl_status.setFont(QFont("Segoe UI", 10))
        lbl_status.setStyleSheet("color: #a0b2c6;")
        lbl_status.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(lbl_logo)
        layout.addWidget(lbl_slogan)
        layout.addSpacing(15)
        layout.addWidget(self.spinner, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()
        layout.addWidget(lbl_status)

    def paintEvent(self, event):
        # Vẽ nền gradient
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        gradient = QLinearGradient(0, 0, self.width(), self.height())
        gradient.setColorAt(0.0, QColor("#1e3c72"))
        gradient.setColorAt(1.0, QColor("#2a5298"))
        painter.setBrush(gradient)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.rect(), 16, 16)

    def closeEvent(self, event):
        self.spinner.stop()
        super().closeEvent(event)