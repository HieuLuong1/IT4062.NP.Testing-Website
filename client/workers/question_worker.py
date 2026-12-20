"""Worker chạy nền cho các thao tác Ngân hàng câu hỏi của Giảng viên."""
import traceback
from PyQt6.QtCore import QThread, pyqtSignal


class QuestionBankWorker(QThread):
    """Chạy hàm gọi mạng đồng bộ ở luồng phụ để giao diện PyQt6 không bị treo.

    Tín hiệu:
        completed(dict): Phát dictionary kết quả từ NetworkClient về luồng giao diện chính.
    """
    completed = pyqtSignal(dict)

    def __init__(self, fn, *args, parent=None):
        """Khởi tạo worker với hàm mục tiêu và tham số truyền vào.

        Args:
            fn: Phương thức của NetworkClient cần chạy nền (vd: self.network.list_questions).
            *args: Các đối số truyền cho fn (đã đọc sẵn từ widget ở luồng UI chính).
            parent: Widget cha sở hữu worker để Qt quản lý vòng đời.
        """
        super().__init__(parent)
        self.fn = fn
        self.args = args

    def run(self):
        """Thực thi fn(*args) ở luồng phụ và phát kết quả qua signal completed."""
        try:
            result = self.fn(*self.args)
        except Exception as e:
            traceback.print_exc()
            result = {"success": False, "message": f"Lỗi: {type(e).__name__}: {e}"}
        self.completed.emit(result)