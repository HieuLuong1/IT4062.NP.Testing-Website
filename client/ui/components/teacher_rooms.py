"""Danh sách phòng riêng của giảng viên và điều hướng đến trang xem phòng."""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QTableWidget,
    QTableWidgetItem, QAbstractItemView, QHeaderView, QStackedWidget, QApplication,
)
from ui.components.room_lobby import RoomLobby
from workers.room_lobby_worker import RoomLobbyWorker


class TeacherRooms(QWidget):
    def __init__(self, network, parent=None):
        """Không tải tự động trong constructor để trang ẩn không gửi yêu cầu sai role."""
        super().__init__(parent)
        self.network = network
        self.worker = None
        self.rooms = []
        self.history = [0]
        self.next_cursor = 0
        self.lobby = None
        self.closing = False
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        root.addWidget(self.stack)
        self.page = QWidget()
        layout = QVBoxLayout(self.page)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        title = QLabel("PHÒNG THI CỦA BẠN")
        title.setStyleSheet("font-size: 24px; color: #1e3c72; font-weight: bold;")
        layout.addWidget(title)
        self.reload_button = QPushButton("Tải lại danh sách")
        self.reload_button.clicked.connect(self.reload_rooms)
        layout.addWidget(self.reload_button)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Tên phòng", "Mã phòng", "Chế độ", "Hiển thị", "Số kíp"])
        self.table.verticalHeader().setDefaultSectionSize(42)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.cellDoubleClicked.connect(lambda *_: self.open_selected())
        self.table.itemSelectionChanged.connect(self._update_buttons)
        layout.addWidget(self.table, 1)
        controls = QHBoxLayout()
        self.previous_button = QPushButton("Trang trước")
        self.previous_button.clicked.connect(lambda: self._load(self.history[:-1]))
        self.next_button = QPushButton("Trang sau")
        self.next_button.clicked.connect(lambda: self._load(self.history + [self.next_cursor]))
        self.open_button = QPushButton("Xem phòng")
        self.open_button.clicked.connect(self.open_selected)
        controls.addWidget(self.previous_button)
        controls.addWidget(self.next_button)
        controls.addStretch()
        self.copy_code_button = QPushButton("Sao chép mã phòng")
        self.copy_code_button.clicked.connect(self.copy_room_code)
        controls.addWidget(self.copy_code_button)
        controls.addWidget(self.open_button)
        layout.addLayout(controls)
        self.message = QLabel("Chọn phòng để sao chép mã chia sẻ hoặc xem lịch kíp thi.")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        self.stack.addWidget(self.page)
        self.setStyleSheet("""
            QWidget { color: #334155; }
            QPushButton { color: #1e3c72; background: white; border: 1px solid #dcdcdc; padding: 7px; border-radius: 6px; }
            QPushButton:disabled { color: #64748b; background: #f1f5f9; }
            QTableWidget { background: white; color: #334155; gridline-color: #e2e8f0;
                selection-background-color: #e8eef8; selection-color: #1e3c72; }
            QHeaderView::section { background: #e8eef8; color: #1e3c72; padding: 8px; border: none; }
        """)
        self._update_buttons()

    def activate(self):
        """Tải/poll chỉ khi tab phòng của giảng viên được hiển thị."""
        if self.lobby is not None and self.stack.currentWidget() is self.lobby:
            self.lobby.activate()
        else:
            self.reload_rooms()

    def deactivate(self):
        """Chỉ dừng polling khi đổi tab; yêu cầu list hiện tại vẫn được dọn bình thường."""
        if self.lobby is not None:
            self.lobby.deactivate()

    def reload_rooms(self):
        """Tải lại trang đang xem; giữ cursor để không nhảy trang ngoài ý muốn."""
        self._load(self.history.copy())

    def _load(self, history):
        """Lấy trang bằng cursor. History chỉ được cập nhật khi server trả thành công."""
        if self.worker is not None or self.closing or not history or self.network is None:
            return
        self.requested_history = history
        self.worker = RoomLobbyWorker(self.network, "teacher_rooms", (history[-1],), self)
        self.worker.completed.connect(self._show_rooms)
        self.worker.finished.connect(self._finish_request)
        self.message.setText("Đang tải phòng…")
        self._update_buttons()
        self.worker.start()

    def _show_rooms(self, result):
        """Hiển thị dữ liệu server đã lọc theo managed_by, không tải phòng của teacher khác."""
        if self.closing:
            return
        if not result.get("success"):
            self.message.setText(result.get("message", "Không tải được danh sách."))
            return
        self.history = self.requested_history
        self.next_cursor = result["next_cursor"]
        self.rooms = result["rooms"]
        self.table.setRowCount(0)
        self.table.setRowCount(len(self.rooms))
        for index, room in enumerate(self.rooms):
            values = (room["room_name"], room["room_code"],
                      "Thi thật" if room["type"] == "official" else "Luyện tập",
                      "Công khai" if room["visibility"] == "public" else "Riêng tư",
                      str(room["session_count"]))
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                self.table.setItem(index, column, item)
        self.message.setText(f"Trang {len(self.history)} — {len(self.rooms)} phòng. Chọn phòng và bấm Xem phòng."
                             if self.rooms else "Bạn chưa tạo phòng nào. Chọn tab Tạo phòng để bắt đầu.")

    def _finish_request(self):
        """Dọn worker sau khi nhận kết quả rồi mới cho người dùng gửi yêu cầu khác."""
        self.worker.deleteLater()
        self.worker = None
        self._update_buttons()

    def _update_buttons(self):
        """Chỉ bật nút hợp lệ theo trang và dòng được chọn."""
        busy = self.worker is not None
        self.reload_button.setEnabled(not busy)
        self.previous_button.setEnabled(not busy and len(self.history) > 1)
        self.next_button.setEnabled(not busy and bool(self.next_cursor))
        selected = 0 <= self.table.currentRow() < len(self.rooms)
        self.open_button.setEnabled(not busy and selected)
        self.copy_code_button.setEnabled(not busy and selected)

    def copy_room_code(self):
        """Lấy mã đã lưu từ danh sách server, không phụ thuộc form tạo phòng."""
        row = self.table.currentRow()
        if self.closing or self.worker is not None or not 0 <= row < len(self.rooms):
            return
        code = self.rooms[row]["room_code"]
        QApplication.clipboard().setText(code)
        self.message.setText(f"Đã sao chép mã phòng: {code}")

    def open_selected(self):
        """Mở chi tiết phòng chỉ đọc; server xác minh quyền chủ phòng."""
        row = self.table.currentRow()
        if self.worker is not None or not 0 <= row < len(self.rooms):
            return
        if self.lobby is not None:
            self.lobby.deactivate()
            self.stack.removeWidget(self.lobby)
            self.lobby.deleteLater()
        self.lobby = RoomLobby(self.network, self.rooms[row]["room_id"], can_manage=True)
        self.lobby.back_requested.connect(self.back_to_rooms)
        self.stack.addWidget(self.lobby)
        self.stack.setCurrentWidget(self.lobby)
        self.lobby.activate()

    def back_to_rooms(self):
        """Quay về bảng và cập nhật số kíp có sẵn."""
        self.lobby.deactivate()
        self.stack.setCurrentWidget(self.page)
        self.reload_rooms()

    def wait_for_request(self):
        """Đóng trang an toàn, dừng polling và chờ các worker trước khi đóng socket."""
        self.closing = True
        self.deactivate()
        if self.worker is not None:
            self.worker.wait()
