"""Form tạo phòng dùng lại được: chỉ chứa widget và phát sự kiện người dùng."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QVBoxLayout, QLabel, QComboBox
from ui.components.custom_inputs import StyledLineEdit, PrimaryButton


class RoomForm(QFrame):
    create_requested = pyqtSignal()  # View/controller nhận tín hiệu rồi gọi phần mạng.

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("""
            QFrame#roomForm { background-color: #ffffff; border-radius: 12px; }
            QFrame#roomForm QLabel { color: #334155; font-size: 13px; }
            QFrame#roomForm QLineEdit { color: #1f2937; }
        """)
        self.setObjectName("roomForm")
        self.setFixedWidth(460)
        form = QVBoxLayout(self)
        form.setContentsMargins(28, 24, 28, 24)
        form.setSpacing(14)
        title = QLabel("TẠO PHÒNG THI")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 26px; font-weight: bold; color: #1e3c72;")
        form.addWidget(title)
        subtitle = QLabel("Thiết lập phòng thi và chia sẻ mã với sinh viên.")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color: #64748b; font-size: 13px; margin-bottom: 6px;")
        form.addWidget(subtitle)

        form.addWidget(QLabel("Tên phòng"))
        self.name_input = StyledLineEdit("Ví dụ: Lập trình mạng — Giữa kỳ")
        self.name_input.setAccessibleName("Tên phòng")
        form.addWidget(self.name_input)
        form.addWidget(QLabel("Chế độ"))
        self.type_input = QComboBox()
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
        note = QLabel("Phòng thi thật chỉ dành cho sinh viên có mã hoặc được thêm vào. "
                      "Đề thi và lịch tổ chức được cấu hình theo từng kíp thi.")
        note.setWordWrap(True)
        note.setStyleSheet("font-size: 12px; color: #64748b;")
        form.addWidget(note)
        self.create_button = PrimaryButton("Tạo phòng")
        self.create_button.setStyleSheet(self.create_button.styleSheet() + """
            QPushButton:disabled { background-color: #a7b6cd; color: #ffffff; }
        """)
        self.create_button.clicked.connect(self.create_requested.emit)  # Điểm bắt đầu luồng: bấm nút -> đọc form.
        form.addWidget(self.create_button)
        self.result_label = QLabel("")
        self.result_label.setWordWrap(True)
        form.addWidget(self.result_label)
        self.code_output = StyledLineEdit("Mã phòng sẽ hiển thị sau khi tạo")
        self.code_output.setAccessibleName("Mã phòng")
        self.code_output.setReadOnly(True)  # Mã do server sinh; người dùng chỉ xem và sao chép.
        self.code_output.setAlignment(Qt.AlignmentFlag.AlignCenter)
        form.addWidget(self.code_output)
