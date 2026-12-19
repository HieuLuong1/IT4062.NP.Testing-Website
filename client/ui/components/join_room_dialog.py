"""Popup nhập mã dùng cùng ô nhập, nút và nền thẻ với màn hình đăng nhập."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
from ui.components.custom_inputs import StyledLineEdit, PrimaryButton
from ui.theme import apply_theme


class JoinRoomDialog(QDialog):
    def __init__(self, room_name, parent=None):
        """Chỉ nhận mã từ người dùng; kiểm tra mã và quyền vẫn do luồng tham gia xử lý."""
        super().__init__(parent)
        self.setObjectName("joinRoomDialog")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAutoFillBackground(True)
        apply_theme(self)
        self.setWindowTitle("Tham gia phòng")
        self.setMinimumWidth(420)
        self.resize(460, 300)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 20)
        card = QFrame()
        card.setObjectName("joinRoomForm")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        title = QLabel("NHẬP MÃ PHÒNG")
        title.setStyleSheet("color: #1e3c72; font-size: 22px; font-weight: bold;")
        layout.addWidget(title)
        room = QLabel(room_name)
        room.setTextFormat(Qt.TextFormat.PlainText)
        room.setWordWrap(True)
        room.setStyleSheet("color: #64748b; font-size: 14px;")
        layout.addWidget(room)
        layout.addWidget(QLabel("Mã phòng"))
        self.code_input = StyledLineEdit("Nhập mã 6 ký tự, ví dụ aB7xQ2")
        self.code_input.setAccessibleName("Mã phòng cần tham gia")
        layout.addWidget(self.code_input)
        hint = QLabel("Mã do giảng viên cung cấp, phân biệt chữ hoa và chữ thường.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #64748b; font-size: 12px;")
        layout.addWidget(hint)
        actions = QHBoxLayout()
        actions.addStretch()
        cancel = QPushButton("Hủy")
        cancel.clicked.connect(self.reject)
        join = PrimaryButton("Tham gia phòng")
        join.setDefault(True)
        join.clicked.connect(self.accept)
        actions.addWidget(cancel)
        actions.addWidget(join)
        layout.addLayout(actions)
        outer.addWidget(card)
        self.code_input.setFocus()
