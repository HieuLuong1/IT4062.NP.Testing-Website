# ==============================================================================
# Màn hình giảng viên: ghép form và điều phối yêu cầu tạo phòng.
# Form chỉ hiển thị; worker gọi network.py; view nhận kết quả để cập nhật form.
# ==============================================================================
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QFrame, QScrollArea
from ui.components.room_form import RoomForm
from workers.create_room_worker import CreateRoomWorker


class TeacherView(QWidget):
    """Ghép giao diện và luồng xử lý; không chứa chi tiết dựng từng ô nhập."""

    def __init__(self, network, parent=None):
        super().__init__(parent)
        self.network = network
        self.worker = None
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("teacherView")
        self.setStyleSheet("QWidget#teacherView { background-color: #f7f9fa; }")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)
        # Cho phép cuộn khi cửa sổ chính có chiều cao nhỏ hoặc người dùng tăng cỡ chữ.
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: #f7f9fa; }")
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.addStretch()
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)

        self.form = RoomForm()
        self.form.create_requested.connect(self._create_room)
        content_layout.addWidget(self.form, alignment=Qt.AlignmentFlag.AlignHCenter)
        content_layout.addStretch()

        # Giữ các thuộc tính được cửa sổ test sử dụng; widget thực tế thuộc RoomForm.
        self.name_input = self.form.name_input
        self.type_input = self.form.type_input
        self.visibility_input = self.form.visibility_input
        self.create_button = self.form.create_button
        self.result_label = self.form.result_label
        self.code_output = self.form.code_output

    def _create_room(self):
        """Khóa nút trong khi gửi để tránh tạo trùng do bấm liên tục."""
        if self.worker is not None:  # Đang có yêu cầu thì không tạo thêm worker/yêu cầu trùng.
            return
        if self.network is None:
            self.result_label.setText("Chưa có kết nối mạng.")
            return
        self.create_button.setEnabled(False)  # Khóa nút trong lúc chờ phản hồi.
        self.result_label.setStyleSheet("color: #64748b; font-size: 13px;")
        self.create_button.setText("Đang tạo phòng…")
        self.result_label.setText("Đang gửi yêu cầu tạo phòng…")
        self.code_output.clear()
        self.worker = CreateRoomWorker(
            self.network, self.name_input.text(), self.type_input.currentData(),  # Đọc giá trị form ở luồng UI.
            self.visibility_input.currentData(), self,
        )
        self.worker.completed.connect(self._show_result)  # Có kết quả -> hiện mã phòng hoặc thông báo lỗi.
        self.worker.finished.connect(self._finish_request)  # Luồng kết thúc -> dọn worker và mở lại nút.
        self.worker.start()  # QThread gọi run() ở luồng phụ, không chặn giao diện.

    def _show_result(self, result):
        """Hiển thị mã do server trả về, không tự sinh mã tại client."""
        if result.get("success"):
            self.result_label.setStyleSheet("color: #166534; font-size: 13px;")
            self.result_label.setText("Tạo phòng thành công. Sao chép mã để chia sẻ với sinh viên.")
            self.code_output.setText(result["room_code"])  # Hiển thị đúng mã nhận từ handler C.
        else:
            self.result_label.setStyleSheet("color: #b91c1c; font-size: 13px;")
            self.result_label.setText(result.get("message", "Tạo phòng thất bại."))

    def _finish_request(self):
        """Giải phóng worker sau khi luồng đã kết thúc."""
        self.worker.deleteLater()  # Nhờ Qt giải phóng worker sau khi xử lý các sự kiện hiện tại.
        self.worker = None
        self.create_button.setEnabled(True)
        self.create_button.setText("Tạo phòng")

    def wait_for_request(self):
        """Chờ tối đa timeout socket khi đóng cửa sổ, tránh hủy QThread đang chạy."""
        if self.worker is not None:
            self.worker.wait()  # Chờ run() kết thúc trước khi cửa sổ bị hủy.
