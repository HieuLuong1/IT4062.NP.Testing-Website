from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QColor, QPainter, QLinearGradient
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel

from ui.components.loading_spinner import LoadingSpinner


class SplashScreen(QWidget):
    def __init__(self, w: int = 640, h: int = 380):
        super().__init__()
        self.setFixedSize(w, h)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        # Layout chứa các widget con
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, int(h * 0.16), 24, int(h * 0.12))
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 1. Logo
        lbl_logo = QLabel("SOICTest")
        lbl_logo.setFont(QFont("DejaVu Sans", 34, QFont.Weight.Bold))
        lbl_logo.setStyleSheet("color: white; background: transparent;")
        lbl_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 2. Slogan
        lbl_slogan = QLabel("Ứng dụng thi trắc nghiệm cho sinh viên")
        lbl_slogan.setFont(QFont("DejaVu Sans", 13))
        lbl_slogan.setStyleSheet("color: #e0e6ed; background: transparent;")
        lbl_slogan.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 3. Component Spinner độc lập
        self.spinner = LoadingSpinner(size=38, color="#ffffff", parent=self)

        # 4. Status
        lbl_status = QLabel("Đang khởi tạo kết nối mạng...")
        lbl_status.setFont(QFont("DejaVu Sans", 10))
        lbl_status.setStyleSheet("color: #a0b2c6; background: transparent;")
        lbl_status.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(lbl_logo)
        layout.addSpacing(6)
        layout.addWidget(lbl_slogan)
        layout.addSpacing(20)
        layout.addWidget(self.spinner, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()
        layout.addWidget(lbl_status)

    def finish(self, main_win=None):
        """Giữ tương thích API với QSplashScreen.finish() trong main.py."""
        self.spinner.stop()
        self.close()

    def paintEvent(self, event):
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