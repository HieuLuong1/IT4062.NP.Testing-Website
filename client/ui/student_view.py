"""Màn hình sinh viên: xem phòng, nhập mã hoặc tham gia luyện tập công khai.

Luồng: component phát signal -> worker -> TCP -> handler C -> SQLite.
Tham gia phòng chỉ tạo thành viên room_students, chưa bắt đầu làm bài/kíp thi.
"""
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QStackedWidget
from ui.components.join_room_form import JoinRoomForm
from ui.components.room_list import RoomList
from ui.components.room_lobby import RoomLobby
from workers.student_room_worker import StudentRoomWorker


class StudentView(QWidget):
    def __init__(self, network, parent=None, auto_load=True):
        """Nhận NetworkClient đã đăng nhập; auto_load=False cho trang đang bị ẩn."""
        super().__init__(parent)
        self.network = network
        self.worker = None
        self.scope = "MY"
        self.cursor_history = [0]  # Cursor mỗi trang đã đi qua, dùng để quay lại.
        self.next_cursor = 0
        self.pending_scope = None
        self.reload_after_join = False
        self.notice = ""
        self.closing = False
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("studentView")
        self.setStyleSheet("""
            QWidget { color: #334155; }
            QPushButton { color: #1e3c72; background: white; border: 1px solid #dcdcdc; padding: 7px; border-radius: 6px; }
            QPushButton:disabled { color: #64748b; background: #f1f5f9; }
            QTableWidget { background: white; color: #334155; gridline-color: #e2e8f0;
                selection-background-color: #e8eef8; selection-color: #1e3c72; }
            QHeaderView::section { background: #e8eef8; color: #1e3c72; padding: 8px; border: none; }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        root.addWidget(self.stack)
        self.list_page = QWidget()
        self.stack.addWidget(self.list_page)
        self.lobby = None
        layout = QVBoxLayout(self.list_page)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        title = QLabel("PHÒNG THI")
        title.setStyleSheet("color: #1e3c72; font-size: 24px; font-weight: bold;")
        layout.addWidget(title)
        self.join_form = JoinRoomForm()
        self.join_form.join_requested.connect(self.join_by_code)
        layout.addWidget(self.join_form)
        self.room_list = RoomList()
        self.room_list.scope_changed.connect(self.show_category)
        self.room_list.refresh_requested.connect(self.reload_rooms)
        self.room_list.previous_requested.connect(self.previous_page)
        self.room_list.next_requested.connect(self.next_page)
        self.room_list.join_requested.connect(self.join_public_room)
        self.room_list.room_open_requested.connect(self.open_room)
        layout.addWidget(self.room_list, 1)
        self.status_label = QLabel("Chọn danh mục hoặc nhập mã để tham gia phòng.")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        if auto_load:
            QTimer.singleShot(0, self.reload_rooms)  # Chờ UI khởi tạo xong trước khi tải mạng.

    def show_category(self, target):
        """Nhận scope từ tab hoặc mã MY_EXAMS/PRACTICE từ NavigationBar."""
        scope = {"MY_EXAMS": "MY", "PRACTICE": "PUBLIC_PRACTICE"}.get(target, target)
        if scope not in ("MY", "PUBLIC_PRACTICE") or self.closing:
            return
        if self.worker is not None:
            self.pending_scope = scope  # Menu chung vẫn có thể phát sự kiện khi worker đang chạy.
            return
        if self.lobby is not None:
            self.lobby.deactivate()
        self.stack.setCurrentWidget(self.list_page)
        self.scope = scope
        self.cursor_history = [0]
        self.next_cursor = 0
        self.room_list.set_scope(scope)
        self.room_list.set_rooms([])
        self._load_page([0])

    def reload_rooms(self):
        """Tải lại trang hiện tại, không làm mất lịch sử phân trang khi thành công."""
        self._load_page(self.cursor_history.copy())

    def _load_page(self, history):
        """Chỉ xác nhận cursor mới sau khi server trả thành công, tránh nhảy trang khi lỗi."""
        if self.worker is not None or self.closing:
            return
        self.requested_history = history
        self._request("list", (self.scope, history[-1]))

    def next_page(self):
        """Cursor trang sau do server cấp, không tự đoán room_id liên tiếp."""
        if self.next_cursor:
            self._load_page(self.cursor_history + [self.next_cursor])

    def previous_page(self):
        """Quay về cursor trước; không gửi offset có thể thay đổi khi phòng được thêm."""
        if len(self.cursor_history) > 1:
            self._load_page(self.cursor_history[:-1])

    def join_by_code(self, code):
        """Gửi mã đã nhập, giữ nguyên hoa/thường; NetworkClient sẽ kiểm tra 6 ký tự."""
        self._request("code", (code,))

    def join_public_room(self, room_id):
        """Gửi ID của dòng được chọn; server quyết định có được tham gia hay không."""
        self._request("public", (room_id,))

    def _request(self, action, arguments):
        """Mỗi view chỉ chạy một worker; khóa điều khiển để tránh gửi trùng."""
        if self.worker is not None or self.closing:
            return
        if self.network is None:
            self._message("Chưa có kết nối tới server.", error=True)
            return
        self.action = action
        self.join_form.set_busy(True)
        self.room_list.set_busy(True)
        self._message("Đang tải danh sách…" if action == "list" else "Đang gửi yêu cầu tham gia…")
        self.worker = StudentRoomWorker(self.network, action, arguments, self)
        self.worker.completed.connect(self._show_result)
        self.worker.finished.connect(self._finish_request)
        self.worker.start()

    def _show_result(self, result):
        """Cập nhật widget ở luồng UI; sau tham gia thành công sẽ tải lại danh mục MY."""
        if not result.get("success"):
            self.notice = ""
            self._message(result.get("message", "Không xử lý được yêu cầu."), error=True)
            return
        if self.action == "list":
            self.cursor_history = self.requested_history
            self.next_cursor = result["next_cursor"]
            self.room_list.set_rooms(result["rooms"], len(self.cursor_history),
                                     len(self.cursor_history) > 1, bool(self.next_cursor))
            self._message(self.notice or f"Đã tải {len(result['rooms'])} phòng trên trang này.")
            self.notice = ""
        else:
            self.join_form.code_input.clear()
            self.notice = "Đã tham gia phòng thành công. Phòng được lưu trong danh sách của bạn."
            self._message(self.notice)
            self.reload_after_join = True

    def _finish_request(self):
        """Giải phóng worker rồi mới khởi tạo yêu cầu tiếp, không đọc socket song song."""
        self.worker.deleteLater()
        self.worker = None
        self.join_form.set_busy(False)
        self.room_list.set_busy(False)
        if self.closing:
            return
        if self.reload_after_join:
            self.reload_after_join = False
            self.pending_scope = None
            self.show_category("MY")
        elif self.pending_scope is not None:
            scope, self.pending_scope = self.pending_scope, None
            self.show_category(scope)

    def _message(self, text, error=False):
        """Hiện thông báo đơn giản: đỏ khi lỗi, xanh thương hiệu khi tải/thành công."""
        self.status_label.setStyleSheet(f"color: {'#b91c1c' if error else '#1e3c72'}; font-size: 13px;")
        self.status_label.setText(text)

    def open_room(self, room_id):
        """Mở chi tiết phòng đã tham gia; server xác minh lại membership mỗi lần polling."""
        if self.worker is not None or self.closing:
            return
        if self.lobby is not None:
            self.lobby.deactivate()
            self.stack.removeWidget(self.lobby)
            self.lobby.deleteLater()
        self.lobby = RoomLobby(self.network, room_id, can_manage=False)
        self.lobby.back_requested.connect(self.back_to_rooms)
        self.stack.addWidget(self.lobby)
        self.stack.setCurrentWidget(self.lobby)
        self.lobby.activate()

    def back_to_rooms(self):
        """Ngừng polling của phòng cũ và cập nhật danh sách khi quay lại."""
        self.lobby.deactivate()
        self.stack.setCurrentWidget(self.list_page)
        self.reload_rooms()

    def wait_for_request(self):
        """Đóng trang an toàn: không hủy QThread hoặc gửi yêu cầu tiếp sau khi đóng."""
        self.closing = True
        if self.lobby is not None:
            self.lobby.deactivate()
        if self.worker is not None:
            self.worker.wait()
