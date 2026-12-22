"""Theo dõi tiến độ đã lưu của các lượt đang làm trong một kíp, không suy ra online."""
from ui.components.room_appearance import apply_room_theme
from ui.components.room_appearance import make_room_card, style_room_table, set_room_badge
from PyQt6.QtCore import Qt, QTimer, QElapsedTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView,
)
from workers.room_lobby_worker import RoomLobbyWorker


class SessionMonitor(QWidget):
    back_requested = pyqtSignal()

    def __init__(self, network, room_id, parent=None):
        super().__init__(parent)
        self.network, self.room_id = network, room_id
        self.session_id = None
        self.worker = None
        self.active = False
        self.cursor_history = [0]
        self.next_cursor = 0
        self.progress = None
        self.elapsed = QElapsedTimer()
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)
        back_row = QHBoxLayout()
        back_button = QPushButton("← Phòng chờ")
        back_button.clicked.connect(self.back_requested.emit)
        back_row.addWidget(back_button)
        back_row.addStretch()
        root.addLayout(back_row)
        header = QHBoxLayout()
        self.title = QLabel("THEO DÕI KÍP THI")
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setWordWrap(True)
        self.title.setStyleSheet("font-size: 22px; color: #1e3c72; font-weight: bold;")
        header.addWidget(self.title, 1)
        self.reload_button = QPushButton("Tải lại danh sách")
        self.reload_button.clicked.connect(self.refresh)
        header.addWidget(self.reload_button)
        root.addLayout(header)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            "Sinh viên", "Email", "Bắt đầu", "Đã trả lời", "Còn lại", "Trạng thái", "Lưu gần nhất",
        ])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(48)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        style_room_table(self.table)
        card, card_layout = make_room_card()
        card_layout.addWidget(self.table)
        root.addWidget(card, 1)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.hide()
        root.addWidget(self.message)
        footer = QHBoxLayout()
        self.previous_button = QPushButton("Trang trước")
        self.previous_button.clicked.connect(self.previous_page)
        self.page_label = QLabel("Trang 1")
        self.next_button = QPushButton("Trang sau")
        self.next_button.clicked.connect(self.next_page)
        footer.addWidget(self.previous_button)
        footer.addWidget(self.page_label)
        footer.addWidget(self.next_button)
        footer.addStretch()
        root.addLayout(footer)
        self.poll_timer = QTimer(self)
        self.poll_timer.setInterval(3000)
        self.poll_timer.timeout.connect(self.refresh)
        self.clock_timer = QTimer(self)
        self.clock_timer.setInterval(1000)
        self.clock_timer.timeout.connect(self._update_remaining)
        apply_room_theme(self)
        self._update_buttons()

    def open_session(self, session_id):
        """Đổi kíp sau khi đã dừng yêu cầu của kíp trước, không trộn phản hồi."""
        self.deactivate()
        self.session_id = session_id
        self.cursor_history = [0]
        self.next_cursor = 0
        self.progress = None
        self.table.setRowCount(0)
        self.title.setText("THEO DÕI KÍP THI")
        self.activate()

    def activate(self):
        self.active = True
        self.poll_timer.start()
        self.clock_timer.start()
        self.refresh()

    def deactivate(self):
        self.active = False
        self.poll_timer.stop()
        self.clock_timer.stop()
        if self.worker is not None:
            # Ngắt callback của trang cũ trước khi tái sử dụng widget cho kíp khác.
            self.worker.completed.disconnect(self._show_result)
            self.worker.finished.disconnect(self._finish_request)
            self.worker.wait()
            self.worker.deleteLater()
            self.worker = None

    def refresh(self):
        self._load_page(self.cursor_history.copy())

    def previous_page(self):
        if len(self.cursor_history) > 1:
            self._load_page(self.cursor_history[:-1])

    def next_page(self):
        if self.next_cursor:
            self._load_page(self.cursor_history + [self.next_cursor])

    def _load_page(self, history):
        if not self.active or self.session_id is None or self.worker is not None:
            return
        self.requested_history = history
        self.worker = RoomLobbyWorker(self.network, "progress", (self.session_id, history[-1]), self)
        self.worker.completed.connect(self._show_result)
        self.worker.finished.connect(self._finish_request)
        self._update_buttons()
        self.worker.start()

    def _show_result(self, result):
        if not self.active or self.sender() is not self.worker:
            return
        if not result.get("success"):
            self.poll_timer.stop()
            self.clock_timer.stop()
            self.message.setText(result.get("message", "Không tải được tiến độ."))
            self.message.setStyleSheet("color: #b91c1c;")
            self.message.show()
            return
        data = result["progress"]
        if data["room_id"] != self.room_id or data["session_id"] != self.session_id:
            self.poll_timer.stop()
            self.clock_timer.stop()
            self.message.setText("Server trả về tiến độ không đúng kíp đang xem.")
            self.message.show()
            return
        self.progress = data
        self.cursor_history = self.requested_history
        self.next_cursor = data["next_cursor"]
        self.page_label.setText(f"Trang {len(self.cursor_history)}")
        self.title.setText(f"Theo dõi: {data['session_name']}")
        self.title.setToolTip(data["exam_title"])
        self.table.setRowCount(len(data["participants"]))
        for row, student in enumerate(data["participants"]):
            values = (student["fullname"], student["email"], student["start_at"],
                      f"{student['answered']}/{student['total']}", "", "", student["last_saved"] or "—")
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                self.table.setItem(row, column, item)
        self.elapsed.start()
        self._update_remaining()
        self.message.setText("Chưa có sinh viên đang làm bài ở kíp này." if not data["participants"] else "")
        self.message.setStyleSheet("color: #64748b;")
        self.message.setVisible(not data["participants"])
        self.poll_timer.start()
        self.clock_timer.start()

    def _update_remaining(self):
        """Giảm theo đồng hồ đơn điệu giữa các phản hồi server; không dùng giờ máy client."""
        if self.progress is None or not self.elapsed.isValid():
            return
        is_unlimited = (
            self.progress.get("room_type") == "practice"
            or bool(self.progress.get("unlimited_time"))
        )
        seconds = self.elapsed.elapsed() // 1000
        for row, student in enumerate(self.progress["participants"]):
            if is_unlimited:
                self.table.item(row, 4).setText("Không giới hạn")
                if self.progress["status"] == "running":
                    status = "Đang làm"
                else:
                    status = "Kíp chưa mở" if self.progress["status"] == "scheduled" else "Kíp đã đóng"
            else:
                remaining = max(0, student["remaining_seconds"] - seconds)
                hours, rest = divmod(remaining, 3600)
                minutes, secs = divmod(rest, 60)
                self.table.item(row, 4).setText(f"{hours:02d}:{minutes:02d}:{secs:02d}")
                status = "Đang làm"
                if remaining == 0:
                    status = "Hết giờ"
                elif self.progress["status"] != "running":
                    status = "Kíp chưa mở" if self.progress["status"] == "scheduled" else "Kíp đã đóng"
            self.table.item(row, 5).setText(status)
            set_room_badge(self.table, row, 5, status, "green" if status == "Đang làm" else "orange")

    def _update_buttons(self):
        busy = self.worker is not None
        self.reload_button.setEnabled(not busy)
        self.previous_button.setEnabled(not busy and len(self.cursor_history) > 1)
        self.next_button.setEnabled(not busy and bool(self.next_cursor))

    def _finish_request(self):
        if self.sender() is not self.worker:
            return
        self.worker.deleteLater()
        self.worker = None
        self._update_buttons()
