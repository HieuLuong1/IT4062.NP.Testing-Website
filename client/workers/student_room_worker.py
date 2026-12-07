"""Chạy đúng một tác vụ danh sách/tham gia ở luồng phụ, không đọc widget."""
from PyQt6.QtCore import QThread, pyqtSignal


class StudentRoomWorker(QThread):
    completed = pyqtSignal(dict)  # Kết quả được Qt chuyển về luồng giao diện.

    def __init__(self, network, action, arguments, parent=None):
        """Lưu action và các giá trị đã chụp từ form, chưa gửi yêu cầu tại đây."""
        super().__init__(parent)
        self.network = network
        self.action = action
        self.arguments = arguments

    def run(self):
        """QThread.start() gọi hàm này; trả kết quả bằng signal, không bằng return."""
        try:
            if self.action == "list":
                result = self.network.list_rooms(*self.arguments)
            elif self.action == "code":
                result = self.network.join_room_by_code(*self.arguments)
            elif self.action == "public":
                result = self.network.join_public_room(*self.arguments)
            else:
                result = {"success": False, "message": "Thao tác phòng thi không hợp lệ."}
        except Exception:
            result = {"success": False, "message": "Không nhận được kết quả từ server."}
        self.completed.emit(result)
