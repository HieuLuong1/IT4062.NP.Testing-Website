"""Các nút icon dùng chung trên top bar, giữ cách vẽ bằng QPainter hiện có."""
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QColor, QPainter, QPen, QBrush, QPainterPath
from PyQt6.QtWidgets import QPushButton, QSizePolicy


class TopBarIconButton(QPushButton):
    def __init__(self, size: int = 34, parent=None):
        """Tạo nền nút icon chung với kích thước, con trỏ và hiệu ứng hover.

        Args: size là chiều rộng/cao pixel, parent là widget cha. Returns: None."""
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
        """Vẽ đầu người bằng ellipse và vai bằng cung tròn trên nền nút chung.

        Args: event là sự kiện vẽ của Qt. Returns: None; chỉ hiển thị icon."""
        super().paintEvent(event)  # Vẽ nền/hover của QPushButton trước, sau đó vẽ icon.
        painter = QPainter(self)  # Tọa độ pixel tính trong nút, không phải toàn màn hình.
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)  # Làm mượt đường tròn và nét xiên.
        pen = QPen(QColor("#ffffff"), 1.8)
        painter.setPen(pen)
        painter.setBrush(QBrush(QColor(255, 255, 255, 40)))
        painter.drawEllipse(11, 6, 12, 12)  # x, y, rộng, cao: hình tròn tượng trưng phần đầu.
        painter.drawArc(6, 18, 22, 16, 0, 180 * 16)  # Vai: cung 180 độ; Qt đo góc theo đơn vị 1/16 độ.

class BellButton(TopBarIconButton):
    def paintEvent(self, event):
        """Vẽ chuông bằng cung/nét và chấm đỏ trang trí theo thiết kế hiện có.

        Args: event là sự kiện vẽ của Qt. Chấm đỏ chưa phản ánh số thông báo
        đọc từ server. Returns: None."""
        super().paintEvent(event)  # Vẽ nền/hover của QPushButton trước, sau đó vẽ icon.
        painter = QPainter(self)  # Tọa độ pixel tính trong nút, không phải toàn màn hình.
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)  # Làm mượt đường tròn và nét xiên.
        pen = QPen(QColor("#ffffff"), 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawArc(9, 9, 16, 14, 0, 180 * 16)
        painter.drawLine(9, 16, 7, 21)
        painter.drawLine(25, 16, 27, 21)
        painter.drawLine(7, 21, 27, 21)
        painter.drawArc(15, 21, 4, 3, 0, -180 * 16)
        # Chấm đỏ thông báo
        painter.setPen(Qt.PenStyle.NoPen)  # Chấm đỏ được tô màu mà không có đường viền.
        painter.setBrush(QColor("#ff4757"))
        painter.drawEllipse(21, 6, 6, 6)

class LogoutButton(TopBarIconButton):
    def paintEvent(self, event):
        """Vẽ khung cửa và mũi tên cho nút đăng xuất.

        Args: event là sự kiện vẽ của Qt. Vẽ icon không thực hiện đăng xuất;
        sự kiện clicked được TopBar chuyển tiếp. Returns: None."""
        super().paintEvent(event)  # Vẽ nền/hover của QPushButton trước, sau đó vẽ icon.
        painter = QPainter(self)  # Tọa độ pixel tính trong nút, không phải toàn màn hình.
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)  # Làm mượt đường tròn và nét xiên.
        pen = QPen(QColor("#ffffff"), 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(15, 8, 8, 8)
        painter.drawLine(8, 8, 8, 26)
        painter.drawLine(8, 26, 15, 26)
        painter.drawLine(13, 17, 25, 17)  # Nét ngang của mũi tên; hai nét sau tạo đầu mũi tên.
        painter.drawLine(21, 13, 25, 17)
        painter.drawLine(21, 21, 25, 17)


class TableIconButton(QPushButton):
    """Icon thao tác nhỏ, nền chỉ hiện khi hover/focus, không phụ thuộc nút native."""
    def __init__(self, kind, label, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.setFixedSize(36, 36)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(label)
        self.setAccessibleName(label)
        self.setStyleSheet("QPushButton { background: transparent; border: none; padding: 0; min-width: 0; min-height: 0; }")

    def enterEvent(self, event):
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.update()

    def paintEvent(self, event):
        """Vẽ toàn bộ nút để macOS không thêm nền viên thuốc quanh icon."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        if self.isEnabled() and (self.underMouse() or self.hasFocus() or self.isDown()):
            painter.setBrush(QColor("#dbe7f8" if self.isDown() else "#eef3fb"))
            painter.drawRoundedRect(QRectF(1, 1, 34, 34), 7, 7)
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#8ca6cf"), 1))
            painter.drawRoundedRect(QRectF(1, 1, 34, 34), 7, 7)
        # Icon 20px luôn nằm giữa vùng bấm 36px, có khoảng thở quanh nét vẽ.
        painter.translate(8, 8)
        painter.scale(20 / 24, 20 / 24)
        pen = QPen(QColor("#1e3c72" if self.isEnabled() else "#94a3b8"), 1.7)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if self.kind == "results":
            painter.drawLine(4, 5, 4, 20)
            painter.drawLine(4, 20, 21, 20)
            painter.drawLine(9, 15, 9, 11)
            painter.drawLine(14, 15, 14, 5)
            painter.drawLine(19, 15, 19, 8)
        else:
            eye = QPainterPath()
            eye.moveTo(2, 12)
            eye.cubicTo(7, 4, 17, 4, 22, 12)
            eye.cubicTo(17, 20, 7, 20, 2, 12)
            painter.drawPath(eye)
            painter.drawEllipse(QRectF(9, 9, 6, 6))
