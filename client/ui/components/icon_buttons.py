"""Các nút icon dùng chung trên top bar, giữ cách vẽ bằng QPainter hiện có."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QBrush
from PyQt6.QtWidgets import QPushButton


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
