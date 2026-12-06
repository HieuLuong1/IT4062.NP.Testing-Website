"""Bảng phòng có danh mục, tải lại, phân trang và sự kiện tham gia phòng công khai."""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabBar, QPushButton, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
)
from ui.components.custom_inputs import PrimaryButton


class RoomList(QWidget):
    room_open_requested = pyqtSignal(object)  # Chỉ phòng đã tham gia mới mở được phòng chờ.
    scope_changed = pyqtSignal(str)
    refresh_requested = pyqtSignal()
    previous_requested = pyqtSignal()
    next_requested = pyqtSignal()
    join_requested = pyqtSignal(object)  # Giữ nguyên int 64-bit của SQLite, không ép về int32 của Qt.

    def __init__(self, parent=None):
        """Dựng bảng chỉ đọc. ID giữ trong self.rooms, không lấy từ chữ hiển thị."""
        super().__init__(parent)
        self.rooms = []
        self.scope = "MY"
        self.busy = False
        self.has_previous = False
        self.has_next = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        header = QHBoxLayout()
        self.tabs = QTabBar()
        self.tabs.addTab("Phòng thi của bạn")
        self.tabs.addTab("Phòng luyện tập chung")
        self.tabs.setExpanding(False)
        self.tabs.currentChanged.connect(self._change_scope)
        self.refresh_button = QPushButton("Tải lại")
        self.refresh_button.clicked.connect(self.refresh_requested.emit)
        header.addWidget(self.tabs, 1)
        header.addWidget(self.refresh_button)
        layout.addLayout(header)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Tên phòng", "Giáo viên", "Chế độ", "Hiển thị", "Tham gia"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        for column in range(5):
            mode = QHeaderView.ResizeMode.Stretch if column < 2 else QHeaderView.ResizeMode.ResizeToContents
            self.table.horizontalHeader().setSectionResizeMode(column, mode)
        self.table.cellClicked.connect(lambda row, column: self._open_selected())
        self.table.itemSelectionChanged.connect(self._update_buttons)
        self.table.verticalHeader().setDefaultSectionSize(42)
        self.table.setMinimumHeight(160)
        layout.addWidget(self.table, 1)
        self.empty_label = QLabel("Chưa tải danh sách phòng.")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty_label)

        footer = QHBoxLayout()
        self.previous_button = QPushButton("Trang trước")
        self.previous_button.clicked.connect(self.previous_requested.emit)
        self.page_label = QLabel("Trang 1")
        self.next_button = QPushButton("Trang sau")
        self.next_button.clicked.connect(self.next_requested.emit)
        self.join_button = PrimaryButton("Tham gia phòng đã chọn")
        self.join_button.clicked.connect(self._join_selected)
        footer.addWidget(self.previous_button)
        footer.addWidget(self.page_label)
        footer.addWidget(self.next_button)
        footer.addStretch()
        self.open_button = QPushButton("Vào phòng")
        self.open_button.clicked.connect(self._open_selected)
        footer.addWidget(self.open_button)
        footer.addWidget(self.join_button)
        layout.addLayout(footer)
        self.setStyleSheet("""
            QWidget { color: #334155; }
            QPushButton { color: #1e3c72; background: white; border: 1px solid #dcdcdc; padding: 7px; border-radius: 6px; }
            QPushButton:disabled { color: #64748b; background: #f1f5f9; }
            QTableWidget { background: white; color: #334155; gridline-color: #e2e8f0;
                selection-background-color: #e8eef8; selection-color: #1e3c72; }
            QHeaderView::section { background: #e8eef8; color: #1e3c72; padding: 8px; border: none; }
        """)
        self._update_buttons()

    def _change_scope(self, index):
        """Chuyển nhãn tiếng Việt thành scope mà server hiểu."""
        self.scope_changed.emit("MY" if index == 0 else "PUBLIC_PRACTICE")

    def set_scope(self, scope):
        """Đồng bộ tab khi người dùng điều hướng từ menu chung, không phát lệnh lặp."""
        self.scope = scope
        self.tabs.blockSignals(True)
        self.tabs.setCurrentIndex(0 if scope == "MY" else 1)
        self.tabs.blockSignals(False)
        self._update_buttons()

    def set_rooms(self, rooms, page=1, has_previous=False, has_next=False):
        """Thay nội dung bảng bằng dữ liệu đã kiểm tra từ server, không chứa mã phòng."""
        self.rooms = rooms
        self.has_previous, self.has_next = has_previous, has_next
        self.table.setRowCount(0)  # Bỏ lựa chọn của trang cũ trước khi thêm dòng mới.
        self.table.setRowCount(len(rooms))
        for row_index, room in enumerate(rooms):
            values = (
                room["room_name"], room["teacher_name"],
                "Thi thật" if room["type"] == "official" else "Luyện tập",
                "Công khai" if room["visibility"] == "public" else "Riêng tư",
                "Đã tham gia" if room["joined"] else "Chưa tham gia",
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)  # Xem được toàn bộ tên nếu cột đang hẹp.
                self.table.setItem(row_index, column, item)
        self.page_label.setText(f"Trang {page}")
        self.empty_label.setText("Bạn chưa tham gia phòng nào. Hãy nhập mã do giáo viên cung cấp."
                                 if self.scope == "MY" else "Chưa có phòng luyện tập công khai phù hợp.")
        self.empty_label.setVisible(not rooms)
        self._update_buttons()

    def set_busy(self, busy):
        """Khóa điều khiển trong lúc chờ; vẫn cho đọc bảng đang hiển thị."""
        self.busy = busy
        self.tabs.setEnabled(not busy)
        self.refresh_button.setEnabled(not busy)
        self._update_buttons()

    def _update_buttons(self):
        """Chỉ cho tham gia dòng công khai chưa joined và bật trang thực sự tồn tại."""
        row = self.table.currentRow()
        can_join = (self.scope == "PUBLIC_PRACTICE" and 0 <= row < len(self.rooms)
                    and not self.rooms[row]["joined"])
        can_open = 0 <= row < len(self.rooms) and bool(self.rooms[row]["joined"])
        self.open_button.setEnabled(not self.busy and can_open)
        self.join_button.setVisible(self.scope == "PUBLIC_PRACTICE")
        self.join_button.setEnabled(not self.busy and can_join)
        self.previous_button.setEnabled(not self.busy and self.has_previous)
        self.next_button.setEnabled(not self.busy and self.has_next)

    def _join_selected(self):
        """Phát ID; server vẫn kiểm tra lại loại phòng và quyền của sinh viên."""
        row = self.table.currentRow()
        if self.join_button.isEnabled() and 0 <= row < len(self.rooms):
            self.join_requested.emit(self.rooms[row]["room_id"])


    def _open_selected(self):
        """Bấm dòng/phím vào phòng chỉ mở membership active, không tự tham gia phòng lạ."""
        row = self.table.currentRow()
        if not self.busy and 0 <= row < len(self.rooms) and self.rooms[row]["joined"]:
            self.room_open_requested.emit(self.rooms[row]["room_id"])
