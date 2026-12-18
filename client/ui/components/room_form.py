"""Form tạo phòng dùng lại được: chỉ chứa widget và phát sự kiện người dùng."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QVBoxLayout, QLabel
from ui.components.custom_inputs import StyledLineEdit, PrimaryButton, SquareComboBox


class RoomForm(QFrame):
    """Khung nhập thông tin phòng và hiển thị kết quả.

    Không tự gửi TCP hoặc ghi DB; chỉ phát create_requested để TeacherView xử lý."""
    create_requested = pyqtSignal()  # View/controller nhận tín hiệu rồi gọi phần mạng.

    def __init__(self, parent=None):
        """Dựng form theo thứ tự: tiêu đề, tên, chế độ, quyền, nút, kết quả.

        Args:
            parent: Widget cha; Qt quản lý vòng đời các widget con.
        Returns:
            None. Các widget được giữ trong self để view đọc/cập nhật."""
        super().__init__(parent)  # Khởi tạo QFrame; Qt quản lý form trong cây widget của parent.
        # QSS giống CSS: selector #roomForm áp dụng cho khung mang objectName này.
        # QLabel là nhãn; QLineEdit là ô nhập. Các giá trị bên dưới chỉ đổi cách vẽ.
        self.setStyleSheet("""
            QFrame#roomForm { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; }
            QFrame#roomForm QLabel { color: #334155; font-size: 13px; }
            QFrame#roomForm QLineEdit { color: #1f2937; }
        """)
        self.setObjectName("roomForm")  # Tên đối tượng để QSS chọn đúng khung.
        self.setFixedWidth(440)  # Giữ chiều rộng form ổn định; trang ngoài lo cuộn khi thiếu chỗ.
        form = QVBoxLayout(self)  # Xếp widget từ trên xuống, không đặt tọa độ thủ công.
        form.setContentsMargins(28, 24, 28, 24)  # Khoảng đệm trái, trên, phải, dưới (pixel).
        form.setSpacing(14)  # Khoảng cách giữa các widget liền nhau.
        # 1. Tiêu đề chỉ hiển thị, không gửi dữ liệu đến server.
        title = QLabel("TẠO PHÒNG THI")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 25px; font-weight: bold; color: #1e3c72;")
        form.addWidget(title)
        # 2. Form giữ widget; view đọc dữ liệu qua get_values().
        form.addWidget(QLabel("Tên phòng"))

        self.name_input = StyledLineEdit("Ví dụ: Lập trình mạng — Giữa kỳ")
        self.name_input.setAccessibleName("Tên phòng")  # Tên cho công cụ hỗ trợ đọc màn hình.

        form.addWidget(self.name_input)
        form.addWidget(QLabel("Chế độ"))

        self.type_input = SquareComboBox()  # currentText() là nhãn; currentData() là giá trị gửi server.
        self.type_input.addItem("Thi thật", "official")  # Hiển thị tiếng Việt; dữ liệu gửi đi là official.
        self.type_input.addItem("Luyện tập", "practice")

        self.type_input.setAccessibleName("Chế độ")
        form.addWidget(self.type_input)
        form.addWidget(QLabel("Quyền hiển thị"))

        self.visibility_input = SquareComboBox()
        self.visibility_input.addItem("Riêng tư", "private")  # private là giá trị được schema SQLite chấp nhận.
        self.visibility_input.addItem("Công khai", "public")

        self.visibility_input.setAccessibleName("Quyền hiển thị")
        form.addWidget(self.visibility_input)

        # 3. Dùng nút chung của đăng nhập/đăng ký; thêm riêng màu trạng thái bị khóa.
        self.create_button = PrimaryButton("Tạo phòng")
        self.create_button.setStyleSheet(self.create_button.styleSheet() + """
            QPushButton:disabled { background-color: #a7b6cd; color: #ffffff; }
        """)

        self.create_button.clicked.connect(self.create_requested.emit)  # Điểm bắt đầu luồng: bấm nút -> đọc form.

        form.addWidget(self.create_button)
        # 4. Form tự hiển thị kết quả do view chuyển vào show_result().
        self.result_label = QLabel("")
        self.result_label.setWordWrap(True)
        form.addWidget(self.result_label)
        self.code_output = StyledLineEdit("Mã phòng sẽ hiển thị sau khi tạo")
        self.code_output.setAccessibleName("Mã phòng")
        self.code_output.setReadOnly(True)  # Mã do server sinh; người dùng chỉ xem và sao chép.
        self.code_output.setAlignment(Qt.AlignmentFlag.AlignCenter)
        form.addWidget(self.code_output)

        self.type_input.currentIndexChanged.connect(self._reset_result)
        self.visibility_input.currentIndexChanged.connect(self._reset_result)
        self._reset_result()

    def _reset_result(self):
        """Xóa kết quả cũ khi đổi cấu hình; luyện tập công khai không hiển thị ô mã."""
        values = self.get_values()
        public_practice = values["room_type"] == "practice" and values["visibility"] == "public"
        # Đổi cấu hình thì xóa kết quả trước, tránh hiển thị mã của phòng đã tạo khác.
        self.result_label.clear()
        self.code_output.clear()
        self.code_output.setVisible(not public_practice)

    def get_values(self):
        """Chụp dữ liệu form tại luồng UI; worker chỉ nhận các giá trị này."""
        return {"name": self.name_input.text().strip(),
                "room_type": self.type_input.currentData(),
                "visibility": self.visibility_input.currentData()}

    def set_busy(self, busy):
        """Khóa/mở form và hiện trạng thái chờ; không thực hiện yêu cầu mạng."""
        for field in (self.name_input, self.type_input, self.visibility_input, self.create_button):
            field.setEnabled(not busy)
        self.create_button.setText("Đang tạo phòng…" if busy else "Tạo phòng")
        if busy:
            self.code_output.clear()
            self.result_label.setStyleSheet("color: #64748b; font-size: 13px;")
            self.result_label.setText("Đang gửi yêu cầu tạo phòng…")

    def show_result(self, result, values=None):
        """Hiển thị theo cấu hình đã gửi, không đọc lại dropdown sau khi có phản hồi."""
        success = bool(result.get("success"))
        color = "#166534" if success else "#b91c1c"
        self.result_label.setStyleSheet(f"color: {color}; font-size: 13px;")
        if not success:
            self.result_label.setText(result.get("message", "Tạo phòng thất bại."))
            return
        public_practice = values["room_type"] == "practice" and values["visibility"] == "public"
        self.code_output.setVisible(not public_practice)
        self.code_output.setText("" if public_practice else result["room_code"])
        self.result_label.setText(
            "Tạo phòng thành công. Sinh viên có thể tìm và tham gia trong danh sách phòng luyện tập công khai."
            if public_practice else "Tạo phòng thành công. Sao chép mã để chia sẻ với sinh viên.")
