"""Bảng phòng của giảng viên: hiển thị dữ liệu, sao chép mã và phát sự kiện."""
from ui.components.room_appearance import make_room_card, style_room_table, set_room_badge
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget,
    QTableWidgetItem, QAbstractItemView, QHeaderView, QApplication, QToolTip,
)
from ui.components.custom_inputs import TableActionButton


class TeacherRoomList(QWidget):
    room_open_requested = pyqtSignal(object)
    previous_requested = pyqtSignal()
    next_requested = pyqtSignal()

    def __init__(self, parent=None):
        """Component không giữ network/worker; controller quyết định lúc tải phòng."""
        super().__init__(parent)
        self.rooms = []
        self.row_buttons = []
        self.busy = False
        self.has_previous = self.has_next = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Tên phòng", "Mã phòng", "Chế độ", "Hiển thị", "Số kíp", "Thao tác"])
        self.table.verticalHeader().setDefaultSectionSize(60)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in range(1, 5):
            self.table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(5, 150)
        self.table.cellClicked.connect(self._cell_clicked)
        style_room_table(self.table)
        card, card_layout = make_room_card()
        card_layout.addWidget(self.table)
        layout.addWidget(card, 1)
        footer = QHBoxLayout()
        self.previous_button = QPushButton("Trang trước")
        self.previous_button.clicked.connect(self.previous_requested.emit)
        self.next_button = QPushButton("Trang sau")
        self.next_button.clicked.connect(self.next_requested.emit)
        footer.addWidget(self.previous_button)
        footer.addWidget(self.next_button)
        footer.addStretch()
        layout.addLayout(footer)
        self._update_buttons()

    def set_rooms(self, rooms, has_previous=False, has_next=False):
        """Dựng bảng từ phản hồi đã được network kiểm tra, giữ ID trong dữ liệu gốc."""
        self.rooms = rooms
        self.has_previous, self.has_next = has_previous, has_next
        self.row_buttons.clear()
        self.table.setRowCount(0)
        self.table.setRowCount(len(rooms))
        for row, room in enumerate(rooms):
            values = (room["room_name"], room["room_code"],
                      "Thi thật" if room["type"] == "official" else "Luyện tập",
                      "Công khai" if room["visibility"] == "public" else "Riêng tư",
                      str(room["session_count"]))
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip("Nhấn để sao chép mã phòng" if column == 1 else value)
                self.table.setItem(row, column, item)
            set_room_badge(self.table, row, 2, values[2], "blue" if room["type"] == "official" else "green")
            set_room_badge(self.table, row, 3, values[3], "green" if room["visibility"] == "public" else "gray")
            button = TableActionButton("Xem phòng")
            # Chụp ID của dòng, không phụ thuộc dòng đang được chọn trong bảng.
            button.clicked.connect(lambda checked=False, room_id=room["room_id"]:
                                   self.room_open_requested.emit(room_id))
            container = QWidget()
            actions = QHBoxLayout(container)
            actions.setContentsMargins(8, 8, 8, 8)
            actions.setAlignment(Qt.AlignmentFlag.AlignCenter)
            actions.addWidget(button)
            self.table.setColumnWidth(5, max(self.table.columnWidth(5), button.minimumWidth() + 24))
            self.table.setCellWidget(row, 5, container)
            self.table.setRowHeight(row, max(60, button.height() + 20))
            self.row_buttons.append(button)
        self._update_buttons()

    def set_busy(self, busy):
        """Khóa thao tác khi controller đang chờ phản hồi."""
        self.busy = busy
        self._update_buttons()

    def _update_buttons(self):
        self.previous_button.setEnabled(not self.busy and self.has_previous)
        self.next_button.setEnabled(not self.busy and self.has_next)
        for button in self.row_buttons:
            button.setEnabled(not self.busy)

    def _cell_clicked(self, row, column):
        """Sao chép đúng mã vừa nhấn; không có yêu cầu mạng trong thao tác này."""
        if self.busy or column != 1 or not 0 <= row < len(self.rooms):
            return
        code = self.rooms[row]["room_code"]
        QApplication.clipboard().setText(code)
        QToolTip.showText(QCursor.pos(), f"Đã sao chép mã: {code}", self.table)
