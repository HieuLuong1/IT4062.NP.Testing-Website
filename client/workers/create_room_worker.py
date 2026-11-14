"""Gửi yêu cầu tạo phòng ở luồng phụ và báo kết quả về giao diện."""
from PyQt6.QtCore import QThread, pyqtSignal


class CreateRoomWorker(QThread):
    """Chờ phản hồi TCP ở luồng phụ để form không bị treo khi server chậm."""
    completed = pyqtSignal(dict)  # Mang dictionary kết quả từ worker về luồng giao diện.

    def __init__(self, network, name, room_type, visibility, parent=None):
        super().__init__(parent)
        self.network = network
        self.values = (name, room_type, visibility)  # Chụp dữ liệu lúc bấm nút; worker không đọc widget.

    def run(self):
        """Chỉ xử lý dữ liệu mạng; cập nhật widget qua signal ở luồng giao diện."""
        try:
            result = self.network.create_room(*self.values)  # * tách tuple thành 3 tham số cho network.py.
        except Exception:
            result = {"success": False, "message": "Không thể nhận kết quả tạo phòng."}
        self.completed.emit(result)  # Báo kết quả qua signal; không sửa widget từ luồng phụ.
