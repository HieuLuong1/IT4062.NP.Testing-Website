"""Form tạo phòng dùng lại được: chỉ chứa widget và phát sự kiện người dùng."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QVBoxLayout, QLabel, QComboBox
from ui.components.custom_inputs import StyledLineEdit, PrimaryButton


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
        # 1. Tiêu đề và mô tả chỉ hiển thị, không gửi dữ liệu đến server.
        title = QLabel("TẠO PHÒNG THI")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 25px; font-weight: bold; color: #1e3c72;")
        form.addWidget(title)
        self.subtitle = QLabel("Thiết lập phòng thi và chia sẻ mã với sinh viên.")
        subtitle = self.subtitle
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setWordWrap(True)  # Tự xuống dòng khi câu dài hơn chiều rộng nhãn.
        subtitle.setStyleSheet("color: #64748b; font-size: 13px; margin-bottom: 6px;")
        form.addWidget(subtitle)

        # 2. Widget lưu trong self để TeacherView lấy dữ liệu khi bấm nút.
        form.addWidget(QLabel("Tên phòng"))
        self.name_input = StyledLineEdit("Ví dụ: Lập trình mạng — Giữa kỳ")
        self.name_input.setAccessibleName("Tên phòng")  # Tên cho công cụ hỗ trợ đọc màn hình.
        form.addWidget(self.name_input)
        form.addWidget(QLabel("Chế độ"))
        self.type_input = QComboBox()  # currentText() là nhãn; currentData() là giá trị gửi server.
        self.type_input.addItem("Thi thật", "official")  # Hiển thị tiếng Việt; dữ liệu gửi đi là official.
        self.type_input.addItem("Luyện tập", "practice")
        self.type_input.setAccessibleName("Chế độ")
        form.addWidget(self.type_input)
        form.addWidget(QLabel("Quyền hiển thị"))
        self.visibility_input = QComboBox()
        self.visibility_input.addItem("Riêng tư", "private")  # private là giá trị được schema SQLite chấp nhận.
        self.visibility_input.addItem("Công khai", "public")
        self.visibility_input.setAccessibleName("Quyền hiển thị")
        form.addWidget(self.visibility_input)

        # Cùng padding, cỡ chữ và viền bo góc với combobox của RegisterForm.
        for combo in (self.type_input, self.visibility_input):
            combo.setCursor(Qt.CursorShape.PointingHandCursor)
            combo.setStyleSheet("""
                QComboBox {
                    padding: 10px; font-size: 14px; color: #1f2937;
                    border: 1px solid #dcdcdc; border-radius: 6px;
                    background-color: #fafafa;
                }
                QComboBox:focus { border: 1px solid #1e3c72; }
                QComboBox QAbstractItemView {
                    background-color: #ffffff; color: #1f2937;
                    selection-background-color: #1e3c72; selection-color: #ffffff;
                }
            """)
        self.note = QLabel("Phòng thi thật chỉ dành cho sinh viên có mã hoặc được thêm vào. "
                      "Đề thi và lịch tổ chức được cấu hình theo từng kíp thi.")
        note = self.note
        note.setWordWrap(True)
        note.setStyleSheet("font-size: 12px; color: #64748b;")
        form.addWidget(note)
        # 3. Dùng nút chung của đăng nhập/đăng ký; thêm riêng màu trạng thái bị khóa.
        self.create_button = PrimaryButton("Tạo phòng")
        self.create_button.setStyleSheet(self.create_button.styleSheet() + """
            QPushButton:disabled { background-color: #a7b6cd; color: #ffffff; }
        """)
        self.create_button.clicked.connect(self.create_requested.emit)  # Điểm bắt đầu luồng: bấm nút -> đọc form.
        form.addWidget(self.create_button)
        # 4. View ghi thông báo và mã server trả về vào hai widget đầu ra này.
        self.result_label = QLabel("")
        self.result_label.setWordWrap(True)
        form.addWidget(self.result_label)
        self.code_output = StyledLineEdit("Mã phòng sẽ hiển thị sau khi tạo")
        self.code_output.setAccessibleName("Mã phòng")
        self.code_output.setReadOnly(True)  # Mã do server sinh; người dùng chỉ xem và sao chép.
        self.code_output.setAlignment(Qt.AlignmentFlag.AlignCenter)
        form.addWidget(self.code_output)

        self.type_input.currentIndexChanged.connect(self._update_room_hint)
        self.visibility_input.currentIndexChanged.connect(self._update_room_hint)
        self._update_room_hint()

    def _update_room_hint(self):
        """Phòng luyện tập công khai được tìm trong danh sách, không cần hướng dẫn nhập mã."""
        public_practice = (self.type_input.currentData() == "practice"
                           and self.visibility_input.currentData() == "public")
        self.subtitle.setText(
            "Tạo phòng luyện tập để sinh viên tìm và tham gia trực tiếp."
            if public_practice else "Thiết lập phòng thi và chia sẻ mã với sinh viên.")
        self.note.setText(
            "Sinh viên có thể thấy phòng trong danh sách phòng luyện tập công khai và nhấn Tham gia. "
            "Đề thi và lịch tổ chức được cấu hình theo từng kíp thi."
            if public_practice else
            "Phòng thi thật hoặc phòng luyện tập riêng tư yêu cầu mã để tham gia hoặc được thêm vào. "
            "Đề thi và lịch tổ chức được cấu hình theo từng kíp thi.")
        # Đổi cấu hình thì xóa kết quả trước, tránh hiển thị mã của phòng đã tạo khác.
        self.result_label.clear()
        self.code_output.clear()
        self.code_output.setVisible(not public_practice)
