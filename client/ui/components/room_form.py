"""Form tạo phòng dùng lại được: chỉ chứa widget và phát sự kiện người dùng."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel
from ui.components.custom_inputs import StyledLineEdit, PrimaryButton
from ui.components.clean_controls import CleanComboBox
from ui.components.room_appearance import apply_room_theme


class RoomForm(QFrame):
    """Khung nhập thông tin phòng và hiển thị kết quả.

    Không tự gửi TCP hoặc ghi DB; chỉ phát create_requested để TeacherView xử lý."""
    create_requested = pyqtSignal()  # View/controller nhận tín hiệu rồi gọi phần mạng.

    def __init__(self, parent=None):
        """Card cấu hình theo các panel của Hiển; chỉ dựng form và phát tín hiệu."""
        super().__init__(parent)
        self.setObjectName("roomForm")
        apply_room_theme(self)
        form = QVBoxLayout(self)
        form.setContentsMargins(20, 18, 20, 18)
        form.setSpacing(16)
        title = QLabel("TẠO PHÒNG THI")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1e3c72;")
        form.addWidget(title)
        name_label = QLabel("Tên phòng")
        name_label.setObjectName("roomFieldLabel")
        form.addWidget(name_label)
        self.name_input = StyledLineEdit("Ví dụ: Lập trình mạng — Giữa kỳ")
        self.name_input.setStyleSheet("")
        self.name_input.setAccessibleName("Tên phòng")
        form.addWidget(self.name_input)
        self.type_input = CleanComboBox()
        self.type_input.addItem("Thi thật", "official")
        self.type_input.addItem("Luyện tập", "practice")
        self.type_input.setAccessibleName("Chế độ")
        self.visibility_input = CleanComboBox()
        self.visibility_input.addItem("Riêng tư", "private")
        self.visibility_input.addItem("Công khai", "public")
        self.visibility_input.setAccessibleName("Quyền hiển thị")
        fields = QHBoxLayout()
        fields.setSpacing(16)
        for caption, control in (("Chế độ", self.type_input), ("Quyền hiển thị", self.visibility_input)):
            column = QVBoxLayout()
            column.setSpacing(6)
            label = QLabel(caption)
            label.setObjectName("roomFieldLabel")
            control.setCursor(Qt.CursorShape.PointingHandCursor)
            column.addWidget(label)
            column.addWidget(control)
            fields.addLayout(column, 1)
        form.addLayout(fields)
        actions = QHBoxLayout()
        actions.addStretch()
        self.create_button = PrimaryButton("Tạo phòng")
        self.create_button.clicked.connect(self.create_requested.emit)
        actions.addWidget(self.create_button)
        form.addLayout(actions)
        self.result_label = QLabel()
        self.result_label.setWordWrap(True)
        form.addWidget(self.result_label)
        self.code_output = StyledLineEdit("Mã phòng sẽ hiển thị sau khi tạo")
        self.code_output.setStyleSheet("")
        self.code_output.setAccessibleName("Mã phòng")
        self.code_output.setReadOnly(True)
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
