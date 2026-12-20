"""Bảng phòng có danh mục, tải lại, phân trang và sự kiện tham gia phòng."""
from ui.components.room_appearance import apply_room_theme
from ui.components.room_appearance import make_room_card, style_room_table, set_room_badge
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabBar, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
)
from ui.components.custom_inputs import TableActionButton


class RoomList(QWidget):
    room_open_requested = pyqtSignal(object)  # Phòng đã active -> mở thẳng phòng chờ.
    scope_changed = pyqtSignal(str)
    previous_requested = pyqtSignal()
    next_requested = pyqtSignal()
    join_requested = pyqtSignal(object)  # Luyện tập công khai -> tự vào không cần mã.
    join_with_code_requested = pyqtSignal(object, str)  # (room_id, room_name) -> mở popup nhập mã.

    def __init__(self, parent=None):
        """Dựng bảng chỉ đọc. ID giữ trong self.rooms, không lấy từ chữ hiển thị."""
        super().__init__(parent)
        self.rooms = []
        self.scope = "OFFICIAL"
        self.busy = False
        self.has_previous = False
        self.has_next = False
        self.row_buttons = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        header = QHBoxLayout()
        self.tabs = QTabBar()
        self.tabs.setObjectName("roomScopeTabs")
        self.tabs.addTab("Phòng thi")
        self.tabs.addTab("Phòng luyện tập")
        self.tabs.setExpanding(False)
        self.tabs.currentChanged.connect(self._change_scope)
        header.addWidget(self.tabs)
        header.addStretch()
        layout.addLayout(header)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Tên phòng", "Giáo viên", "Chế độ", "Hiển thị", "Thao tác"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        for column in range(5):
            mode = QHeaderView.ResizeMode.Stretch if column < 2 else QHeaderView.ResizeMode.ResizeToContents
            self.table.horizontalHeader().setSectionResizeMode(column, mode)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(4, 150)
        self.table.verticalHeader().setDefaultSectionSize(60)
        self.table.setMinimumHeight(160)
        style_room_table(self.table)
        card, card_layout = make_room_card()
        card_layout.addWidget(self.table)
        layout.addWidget(card, 1)
        self.empty_label = QLabel("Chưa tải danh sách phòng.")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty_label)

        footer = QHBoxLayout()
        self.previous_button = QPushButton("Trang trước")
        self.previous_button.clicked.connect(self.previous_requested.emit)
        self.page_label = QLabel("Trang 1")
        self.next_button = QPushButton("Trang sau")
        self.next_button.clicked.connect(self.next_requested.emit)
        footer.addWidget(self.previous_button)
        footer.addWidget(self.page_label)
        footer.addWidget(self.next_button)
        footer.addStretch()
        layout.addLayout(footer)
        apply_room_theme(self)
        self._update_buttons()

    @staticmethod
    def _can_join_free(room):
        return not room["joined"] and room["type"] == "practice" and room["visibility"] == "public"

    @staticmethod
    def _needs_code(room):
        return not room["joined"] and (
            (room["type"] == "official" and room["visibility"] == "public")
            or (room["type"] == "practice" and room["visibility"] == "private")
        )

    def _change_scope(self, index):
        """Chuyển nhãn tiếng Việt thành scope mà server hiểu."""
        self.scope_changed.emit("OFFICIAL" if index == 0 else "PRACTICE")

    def set_scope(self, scope):
        """Đồng bộ tab khi người dùng điều hướng từ menu chung, không phát lệnh lặp."""
        self.scope = scope
        self.tabs.blockSignals(True)
        self.tabs.setCurrentIndex(0 if scope == "OFFICIAL" else 1)
        self.tabs.blockSignals(False)
        self._update_buttons()

    def set_rooms(self, rooms, page=1, has_previous=False, has_next=False):
        """Thay nội dung bảng bằng dữ liệu đã kiểm tra từ server, không chứa mã phòng."""
        self.rooms = rooms
        self.has_previous, self.has_next = has_previous, has_next
        self.row_buttons.clear()
        self.table.setRowCount(0)
        self.table.setRowCount(len(rooms))
        for row_index, room in enumerate(rooms):
            if room["joined"]:
                join_text = "Vào phòng"
            elif self._can_join_free(room):
                join_text = "Tham gia"
            else:
                join_text = "Nhập mã"
            values = (
                room["room_name"], room["teacher_name"],
                "Thi thật" if room["type"] == "official" else "Luyện tập",
                "Công khai" if room["visibility"] == "public" else "Riêng tư",
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                self.table.setItem(row_index, column, item)
            set_room_badge(self.table, row_index, 2, values[2], "blue" if room["type"] == "official" else "green")
            set_room_badge(self.table, row_index, 3, values[3], "green" if room["visibility"] == "public" else "gray")
            button = TableActionButton(join_text)
            button.clicked.connect(lambda checked=False, row=row_index: self._activate_row(row))
            container = QWidget()
            actions = QHBoxLayout(container)
            actions.setContentsMargins(8, 8, 8, 8)
            actions.setAlignment(Qt.AlignmentFlag.AlignCenter)
            actions.addWidget(button)
            # Cột thao tác phải tính cả chữ và khoảng đệm, tránh Qt ép nút bị cắt.
            self.table.setColumnWidth(4, max(
                self.table.columnWidth(4), button.minimumWidth() + 24))
            self.table.setCellWidget(row_index, 4, container)
            self.table.setRowHeight(row_index, max(60, button.height() + 20))
            self.row_buttons.append(button)
        self.page_label.setText(f"Trang {page}")
        self.empty_label.setText(
            "Chưa có phòng thi nào. Hãy nhập mã do giáo viên cung cấp để vào phòng thi riêng tư."
            if self.scope == "OFFICIAL"
            else "Chưa có phòng luyện tập nào."
        )
        self.empty_label.setVisible(not rooms)
        self._update_buttons()

    def set_busy(self, busy):
        """Khóa điều khiển trong lúc chờ; vẫn cho đọc bảng đang hiển thị."""
        self.busy = busy
        self.tabs.setEnabled(not busy)
        self._update_buttons()

    def _update_buttons(self):
        """Khóa các nút theo dòng trong lúc gửi yêu cầu, giữ nguyên quyền tham gia."""
        for index, button in enumerate(self.row_buttons):
            room = self.rooms[index]
            allowed = bool(room["joined"]) or self._can_join_free(room) or self._needs_code(room)
            button.setEnabled(not self.busy and allowed)
        self.previous_button.setEnabled(not self.busy and self.has_previous)
        self.next_button.setEnabled(not self.busy and self.has_next)

    def _activate_row(self, row):
        """Nút từng dòng: mở phòng đã tham gia, tham gia tự do hoặc mở popup nhập mã."""
        if self.busy or not 0 <= row < len(self.rooms):
            return
        room = self.rooms[row]
        if room["joined"]:
            self.room_open_requested.emit(room["room_id"])
        elif self._can_join_free(room):
            self.join_requested.emit(room["room_id"])
        elif self._needs_code(room):
            self.join_with_code_requested.emit(room["room_id"], room["room_name"])
