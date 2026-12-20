"""Các control phụ trợ cho panel giảng viên, vẽ mũi tên dropdown sắc nét bằng QPainter."""
from PyQt6.QtCore import Qt, QPointF
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QComboBox, QDateTimeEdit, QSpinBox


def _draw_chevron_box(widget, border_color="#e2e8f0", bg_color="#f1f5f9", arrow_color="#475569"):
    """Vẽ vùng nút drop-down bên phải và mũi tên chữ V mượt mà trên QComboBox/QDateTimeEdit."""
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    btn_w = 28
    rect = widget.rect()
    x0 = rect.width() - btn_w
    # Vẽ nền nhẹ bên phải và vạch ngăn tinh tế
    painter.fillRect(x0 + 1, 2, btn_w - 3, rect.height() - 4, QColor(bg_color))
    painter.setPen(QPen(QColor(border_color), 1))
    painter.drawLine(x0, 3, x0, rect.height() - 4)

    # Vẽ chevron hướng xuống (2 nét tạo chữ V)
    cx = x0 + btn_w / 2.0
    cy = rect.height() / 2.0
    pen = QPen(QColor(arrow_color if widget.isEnabled() else "#94a3b8"), 1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.drawPolyline([
        QPointF(cx - 4.5, cy - 2.0),
        QPointF(cx, cy + 2.5),
        QPointF(cx + 4.5, cy - 2.0),
    ])


class CleanComboBox(QComboBox):
    """QComboBox giữ nguyên style QSS chung nhưng luôn hiển thị mũi tên chevron rõ nét."""

    def paintEvent(self, event):
        super().paintEvent(event)
        _draw_chevron_box(self)


class CleanDateTimeEdit(QDateTimeEdit):
    """QDateTimeEdit giữ nguyên calendar popup nhưng hiển thị mũi tên chevron sắc nét."""

    def paintEvent(self, event):
        super().paintEvent(event)
        _draw_chevron_box(self)


class CleanSpinBox(QSpinBox):
    """QSpinBox vẽ cặp chevron lên/xuống rõ nét thay thế phần nút bị QSS làm phẳng."""

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        btn_w = 22
        rect = self.rect()
        x0 = rect.width() - btn_w
        mid_y = rect.height() / 2.0
        painter.setPen(QPen(QColor("#e2e8f0"), 1))
        painter.drawLine(x0, 3, x0, rect.height() - 4)
        painter.drawLine(x0, int(mid_y), rect.width() - 3, int(mid_y))

        cx = x0 + btn_w / 2.0
        pen = QPen(QColor("#475569" if self.isEnabled() else "#94a3b8"), 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        up_y = mid_y / 2.0 + 1.0
        dn_y = mid_y + (rect.height() - mid_y) / 2.0 - 1.0
        painter.drawPolyline([QPointF(cx - 3.5, up_y + 1.8), QPointF(cx, up_y - 1.8), QPointF(cx + 3.5, up_y + 1.8)])
        painter.drawPolyline([QPointF(cx - 3.5, dn_y - 1.8), QPointF(cx, dn_y + 1.8), QPointF(cx + 3.5, dn_y - 1.8)])
