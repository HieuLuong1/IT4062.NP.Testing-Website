"""Điều phối danh sách phòng giảng viên và mở phòng chờ; bảng nằm ở TeacherRoomList."""
from ui.components.room_appearance import apply_room_theme
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QStackedWidget
from ui.components.teacher_room_list import TeacherRoomList
from ui.components.room_lobby import RoomLobby
from workers.room_lobby_worker import RoomLobbyWorker


class TeacherRooms(QWidget):
    create_session_requested = pyqtSignal(object)
    room_stats_requested = pyqtSignal(str)

    def __init__(self, network, parent=None):
        super().__init__(parent)
        self.network = network
        self.worker = None
        self.cursor_history = [0]
        self.next_cursor = 0
        self.lobby = None
        self.closing = False
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        root.addWidget(self.stack)
        self.list_page = QWidget()
        self.stack.addWidget(self.list_page)
        layout = QVBoxLayout(self.list_page)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        header = QHBoxLayout()
        title = QLabel("PHÒNG THI CỦA BẠN")
        title.setStyleSheet("font-size: 22px; color: #1e3c72; font-weight: bold;")
        header.addWidget(title)
        header.addStretch()
        self.reload_button = QPushButton("Tải lại danh sách")
        self.reload_button.clicked.connect(self.reload_rooms)
        header.addWidget(self.reload_button)
        layout.addLayout(header)
        self.room_list = TeacherRoomList()
        self.room_list.previous_requested.connect(self.previous_page)
        self.room_list.next_requested.connect(self.next_page)
        self.room_list.room_open_requested.connect(self.open_room)
        layout.addWidget(self.room_list, 1)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.hide()
        layout.addWidget(self.message)
        apply_room_theme(self)

    def activate(self):
        """Chỉ tải dữ liệu khi trang giáo viên đang hiển thị."""
        if self.lobby is not None and self.stack.currentWidget() is self.lobby:
            self.lobby.activate()
        else:
            self.reload_rooms()

    def deactivate(self):
        if self.lobby is not None:
            self.lobby.deactivate()

    def reload_rooms(self):
        self._load_page(self.cursor_history.copy())

    def previous_page(self):
        if len(self.cursor_history) > 1:
            self._load_page(self.cursor_history[:-1])

    def next_page(self):
        if self.next_cursor:
            self._load_page(self.cursor_history + [self.next_cursor])

    def _load_page(self, history):
        """Chỉ xác nhận cursor mới khi server trả thành công, giống StudentView."""
        if self.worker is not None or self.closing or not history or self.network is None:
            return
        self.requested_history = history
        self.worker = RoomLobbyWorker(self.network, "teacher_rooms", (history[-1],), self)
        self.worker.completed.connect(self._show_result)
        self.worker.finished.connect(self._finish_request)
        self._set_busy(True)
        self.message.setText("Đang tải phòng…")
        self.message.show()
        self.worker.start()

    def _show_result(self, result):
        if self.closing:
            return
        if not result.get("success"):
            self.message.setText(result.get("message", "Không tải được danh sách."))
            self.message.show()
            return
        self.cursor_history = self.requested_history
        self.next_cursor = result["next_cursor"]
        self.room_list.set_rooms(result["rooms"], len(self.cursor_history) > 1, bool(self.next_cursor))
        self.message.setText("Bạn chưa tạo phòng nào. Chọn tab Tạo phòng để bắt đầu.")
        self.message.setVisible(not result["rooms"])

    def _finish_request(self):
        self.worker.deleteLater()
        self.worker = None
        self._set_busy(self.closing)

    def _set_busy(self, busy):
        self.reload_button.setEnabled(not busy)
        self.room_list.set_busy(busy)

    def open_room(self, room_id):
        """Mở phòng theo ID từ component; server vẫn xác minh quyền chủ phòng."""
        if self.closing or self.worker is not None:
            return
        room = next((room for room in self.room_list.rooms if room["room_id"] == room_id), None)
        if room is None:
            return
        if self.lobby is not None:
            self.lobby.deactivate()
            self.stack.removeWidget(self.lobby)
            self.lobby.deleteLater()
        self.lobby = RoomLobby(self.network, room_id, can_manage=True)
        self.lobby.back_requested.connect(self.back_to_rooms)
        self.lobby.create_session_requested.connect(self.create_session_requested.emit)
        self.lobby.room_stats_requested.connect(
            lambda code=room["room_code"]: self.room_stats_requested.emit(code))
        self.stack.addWidget(self.lobby)
        self.stack.setCurrentWidget(self.lobby)
        self.lobby.activate()

    def back_to_rooms(self):
        self.lobby.deactivate()
        self.stack.setCurrentWidget(self.list_page)
        self.reload_rooms()

    def wait_for_request(self):
        self.closing = True
        self._set_busy(True)
        self.deactivate()
        if self.worker is not None:
            self.worker.wait()
