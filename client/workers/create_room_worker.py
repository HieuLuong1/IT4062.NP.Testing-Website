"""Gửi yêu cầu tạo phòng ở luồng phụ và báo kết quả về giao diện."""
from PyQt6.QtCore import QThread, pyqtSignal


class CreateRoomWorker(QThread):
    """Chờ phản hồi TCP ở luồng phụ để form không bị treo khi server chậm."""
    completed = pyqtSignal(dict)  # Mang dictionary kết quả từ worker về luồng giao diện.

    def __init__(self, network, name, room_type, visibility, parent=None):
        """Giữ kết nối và bản sao giá trị form tại thời điểm bấm nút.

        Args:
            network: Đối tượng có hàm create_room(name, room_type, visibility).
            name: Tên phòng giáo viên nhập.
            room_type: official hoặc practice.
            visibility: public hoặc private.
            parent: Đối tượng Qt quản lý vòng đời worker.
        Returns:
            None; chưa gửi yêu cầu cho đến khi start() được gọi."""
        super().__init__(parent)  # Khởi tạo QThread; chưa chạy luồng ở bước này.
        self.network = network  # Dùng lại kết nối đăng nhập mà controller đã tạo.
        self.values = (name, room_type, visibility)  # Chụp dữ liệu lúc bấm nút; worker không đọc widget.

    def run(self):
        """Gọi mạng ở luồng phụ và phát completed sau khi có kết quả.

        QThread.start() gọi phương thức này; không gọi run() trực tiếp từ UI.
        Lỗi ngoài dự kiến được chuyển thành dictionary thất bại để UI xử lý.
        Returns:
            None; dictionary được chuyển qua signal thay vì giá trị return."""
        try:
            result = self.network.create_room(*self.values)  # * tách tuple thành 3 tham số cho network.py.
        except Exception:  # Tránh lỗi ngoài dự kiến làm worker kết thúc mà UI không có thông báo.
            result = {"success": False, "message": "Không thể nhận kết quả tạo phòng."}
        self.completed.emit(result)  # Báo kết quả qua signal; không sửa widget từ luồng phụ.
