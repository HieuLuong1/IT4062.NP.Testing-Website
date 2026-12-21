"""Thực hiện một yêu cầu quản lý phòng/kíp ở luồng phụ, không đọc/sửa widget."""
from PyQt6.QtCore import QThread, pyqtSignal


class RoomLobbyWorker(QThread):
    completed = pyqtSignal(dict)

    def __init__(self, network, action, arguments, parent=None):
        """Giữ các giá trị đã được UI chụp; start() mới chạy yêu cầu."""
        super().__init__(parent)
        self.network, self.action, self.arguments = network, action, arguments

    def run(self):
        """Gọi đúng API; đưa lỗi về UI bằng dictionary giống các worker hiện có."""
        try:
            if self.action == "teacher_rooms":
                result = self.network.list_teacher_rooms(*self.arguments)
            elif self.action == "details":
                result = self.network.get_room_details(*self.arguments)
            elif self.action == "progress":
                result = self.network.get_session_progress(*self.arguments)
            elif self.action == "start_attempt":
                result = self.network.start_attempt(*self.arguments)
            elif self.action == "history":
                result = self.network.list_practice_attempts(*self.arguments)
            elif self.action == "result":
                result = self.network.get_attempt_result(*self.arguments)
            elif self.action == "review":
                result = self.network.get_attempt_review(*self.arguments)
            elif self.action == "save_answer":
                result = self.network.save_answer(*self.arguments)
            elif self.action == "submit_exam":
                result = self.network.submit_exam(*self.arguments)
            else:
                result = {"success": False, "message": "Thao tác phòng/kíp không hợp lệ."}
        except Exception:
            result = {"success": False, "message": "Không thể nhận kết quả từ server."}
        self.completed.emit(result)
