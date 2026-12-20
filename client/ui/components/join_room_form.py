"""Form nhập mã phòng; chỉ phát sự kiện, không gọi TCP hoặc truy cập database."""
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel
from ui.components.custom_inputs import StyledLineEdit, PrimaryButton


class JoinRoomForm(QFrame):
    join_requested = pyqtSignal(str)  # Giữ nguyên hoa/thường của mã do giáo viên cung cấp.

    def __init__(self, parent=None):
        """Dựng ô mã và nút; Enter trong ô nhập cũng thực hiện cùng thao tác."""
        super().__init__(parent)
        self.setObjectName("joinRoomForm")
        self.setStyleSheet("QFrame#joinRoomForm { background: white; border: 1px solid #e2e8f0; border-radius: 12px; }")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        label = QLabel("Tham gia bằng mã phòng")
        label.setObjectName("roomSectionTitle")
        layout.addWidget(label)
        row = QHBoxLayout()
        self.code_input = StyledLineEdit("Nhập mã 6 ký tự, ví dụ aB7xQ2")
        self.code_input.setStyleSheet("")
        self.code_input.setAccessibleName("Mã phòng cần tham gia")
        self.join_button = PrimaryButton("Tham gia")
        self.join_button.clicked.connect(self._submit)
        self.code_input.returnPressed.connect(self._submit)
        row.addWidget(self.code_input, 1)
        row.addWidget(self.join_button)
        layout.addLayout(row)

    def _submit(self):
        """Lấy chuỗi tại UI; NetworkClient và server sẽ kiểm tra định dạng mã."""
        if self.join_button.isEnabled():
            self.join_requested.emit(self.code_input.text())

    def set_busy(self, busy):
        """Khóa cả nhập và gửi khi đang chờ yêu cầu, tránh tham gia liên tục."""
        self.code_input.setEnabled(not busy)
        self.join_button.setEnabled(not busy)
