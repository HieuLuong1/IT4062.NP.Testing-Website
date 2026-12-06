"""Menu danh mục phòng dạng nút ba gạch; có thể nhúng ở nhiều màn hình."""
from PyQt6.QtCore import Qt, QPoint, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QPushButton, QMenu


class RoomMenuButton(QPushButton):
    room_selected = pyqtSignal(str)

    def __init__(self, parent=None):
        """Tạo nút ba gạch và hai lựa chọn danh mục phòng.

        parent là widget cha. Tên tiếng Việt chỉ để hiển thị; MY_EXAMS/PRACTICE
        là mã sự kiện mà cửa sổ nhận. Returns: None."""
        super().__init__(parent)
        self.setFixedSize(36, 30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border-radius: 4px;
                border: none;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.18);
            }
        """)
        self.menu = QMenu(self)  # Menu thuộc nút, được Qt giải phóng cùng nút.
        self.menu.setStyleSheet("""
            QMenu {
                background-color: #ffffff;
                border: 1px solid #dcdcdc;
                border-radius: 8px;
                padding: 6px;
                font-family: 'Segoe UI';
                font-size: 13px;
            }
            QMenu::item {
                padding: 8px 24px;
                border-radius: 4px;
                color: #2c3e50;
            }
            QMenu::item:selected {
                background-color: #f0f4fa;
                color: #1e3c72;
                font-weight: 600;
            }
        """)
        act_my_room = self.menu.addAction("Phòng thi của bạn")
        act_practice = self.menu.addAction("Phòng luyện tập chung")
        # lambda là hàm ngắn: khi chọn mục, phát mã sự kiện thay vì tên tiếng Việt.
        act_my_room.triggered.connect(lambda: self.room_selected.emit("MY_EXAMS"))
        act_practice.triggered.connect(lambda: self.room_selected.emit("PRACTICE"))

    def enterEvent(self, event):
        """Mở menu khi con trỏ đi vào nút theo hành vi giao diện hiện có.

        Args: event là sự kiện chuột của Qt. mapToGlobal đổi vị trí dưới nút
        sang tọa độ màn hình để menu xuất hiện đúng chỗ. Returns: None."""
        pos = self.mapToGlobal(QPoint(0, self.height() + 2))
        self.menu.exec(pos)  # Hiện menu tại tọa độ màn hình; Qt xử lý lựa chọn trong menu.
        super().enterEvent(event)

    def paintEvent(self, event):
        """Vẽ ba nét ngang làm biểu tượng menu khi Qt yêu cầu vẽ lại.

        Args: event là sự kiện vẽ của Qt. Các tọa độ tính bằng pixel bên trong
        nút 36x30; không ảnh hưởng logic điều hướng. Returns: None."""
        super().paintEvent(event)
        painter = QPainter(self)  # Vẽ lên chính nút; gốc (0,0) nằm ở góc trên bên trái.
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)  # Làm mượt cạnh nét vẽ.
        pen = QPen(QColor("#ffffff"), 2.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)  # Bo tròn hai đầu nét ngang.
        painter.setPen(pen)
        painter.drawLine(9, 8, 27, 8)
        painter.drawLine(9, 15, 27, 15)
        painter.drawLine(9, 22, 27, 22)
