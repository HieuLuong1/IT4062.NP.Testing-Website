from PyQt6.QtCore import Qt, QRect, QTimer
from PyQt6.QtGui import QPainter, QPen, QColor
from PyQt6.QtWidgets import QWidget

class LoadingSpinner(QWidget):
    """Widget vòng xoay loading tái sử dụng được ở mọi màn hình."""
    def __init__(self, size: int = 36, color: str = "#ffffff", line_width: float = 3.5, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.color = QColor(color)
        self.line_width = line_width
        self.angle = 0

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._rotate)
        self.timer.start(30)  # ~33 FPS

    def _rotate(self):
        self.angle = (self.angle + 12) % 360
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect().adjusted(2, 2, -2, -2)

        # Vòng đế mờ
        pen_bg = QPen(QColor(self.color.red(), self.color.green(), self.color.blue(), 40), self.line_width)
        pen_bg.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen_bg)
        painter.drawEllipse(rect)

        # Cung xoay nổi bật
        pen_active = QPen(self.color, self.line_width)
        pen_active.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen_active)
        painter.drawArc(rect, -self.angle * 16, 100 * 16)

    def stop(self):
        self.timer.stop()