"""Các nút icon dùng chung trên top bar, giữ cách vẽ bằng QPainter hiện có."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QBrush
from PyQt6.QtWidgets import QPushButton


class TopBarIconButton(QPushButton):
    def __init__(self, size: int = 34, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border-radius: 17px;
                border: none;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.15);
            }
            QPushButton:pressed {
                background-color: rgba(255, 255, 255, 0.25);
            }
        """)

class AvatarButton(TopBarIconButton):
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#ffffff"), 1.8)
        painter.setPen(pen)
        painter.setBrush(QBrush(QColor(255, 255, 255, 40)))
        painter.drawEllipse(11, 6, 12, 12)
        painter.drawArc(6, 18, 22, 16, 0, 180 * 16)

class BellButton(TopBarIconButton):
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#ffffff"), 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawArc(9, 9, 16, 14, 0, 180 * 16)
        painter.drawLine(9, 16, 7, 21)
        painter.drawLine(25, 16, 27, 21)
        painter.drawLine(7, 21, 27, 21)
        painter.drawArc(15, 21, 4, 3, 0, -180 * 16)
        # Chấm đỏ thông báo
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#ff4757"))
        painter.drawEllipse(21, 6, 6, 6)

class LogoutButton(TopBarIconButton):
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#ffffff"), 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(15, 8, 8, 8)
        painter.drawLine(8, 8, 8, 26)
        painter.drawLine(8, 26, 15, 26)
        painter.drawLine(13, 17, 25, 17)
        painter.drawLine(21, 13, 25, 17)
        painter.drawLine(21, 21, 25, 17)
