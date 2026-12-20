"""Màn hình sinh viên: xem phòng thi/luyện tập, nhập mã hoặc tham gia tự do.

Luồng: component phát signal -> worker -> TCP -> handler C -> SQLite.
Tham gia phòng chỉ tạo thành viên room_students, chưa bắt đầu làm bài/kíp thi.
"""
from ui.components.room_appearance import apply_room_theme
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QStackedWidget, QDialog, QMessageBox, QPushButton
from ui.components.join_room_form import JoinRoomForm
from ui.components.join_room_dialog import JoinRoomDialog
from ui.components.room_list import RoomList
from ui.components.room_lobby import RoomLobby
from workers.student_room_worker import StudentRoomWorker


class StudentView(QWidget):
    def __init__(self, network, parent=None, auto_load=True):
        """Nhận NetworkClient đã đăng nhập; auto_load=False cho trang đang bị ẩn."""
        super().__init__(parent)
        self.network = network
        self.worker = None
        self.scope = "OFFICIAL"
        self.cursor_history = [0]
        self.next_cursor = 0
        self.pending_scope = None
        self.reload_after_join = False
        self.target_scope_after_join = "OFFICIAL"
        self.pending_alert = None
        self.notice = ""
        self.closing = False
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("studentView")
        apply_room_theme(self)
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
        self.room_list = RoomList()
        self.title = QLabel("PHÒNG THI")
        title = self.title
        title.setStyleSheet("color: #1e3c72; font-size: 22px; font-weight: bold;")
        header = QHBoxLayout()
        header.addWidget(title)
        header.addStretch()
        self.reload_button = QPushButton("Tải lại danh sách")
        self.reload_button.clicked.connect(self.reload_rooms)
        header.addWidget(self.reload_button)
        layout.addLayout(header)
        self.join_form = JoinRoomForm()
        self.join_form.join_requested.connect(self.join_by_code)
        layout.addWidget(self.join_form)
        self.room_list.scope_changed.connect(self.show_category)
        self.room_list.previous_requested.connect(self.previous_page)
        self.room_list.next_requested.connect(self.next_page)
        self.room_list.join_requested.connect(self.join_public_room)
        self.room_list.join_with_code_requested.connect(self.prompt_join_by_code)
        self.room_list.room_open_requested.connect(self.open_room)
        layout.addWidget(self.room_list, 1)
        self.status_label = QLabel("Chọn phòng hoặc nhập mã để tham gia.")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        if auto_load:
            QTimer.singleShot(0, self.reload_rooms)

    def show_category(self, target):
        """Nhận scope từ tab hoặc mã MY_EXAMS/PRACTICE từ NavigationBar."""
        scope = {"MY_EXAMS": "OFFICIAL", "PRACTICE": "PRACTICE"}.get(target, target)
        if scope not in ("OFFICIAL", "PRACTICE") or self.closing:
            return
        if self.worker is not None:
            self.pending_scope = scope
            return
        if self.lobby is not None:
            self.lobby.deactivate()
        self.stack.setCurrentWidget(self.list_page)
        self.scope = scope
        self.title.setText("PHÒNG THI" if scope == "OFFICIAL" else "PHÒNG LUYỆN TẬP")
        self.cursor_history = [0]
        self.next_cursor = 0
        self.room_list.set_scope(scope)
        self.room_list.set_rooms([])
        self._load_page([0])

    def reload_rooms(self):
        """Tải lại trang hiện tại, không làm mất lịch sử phân trang khi thành công."""
        self._load_page(self.cursor_history.copy())

    def _load_page(self, history):
        """Chỉ xác nhận cursor mới sau khi server trả thành công."""
        if self.worker is not None or self.closing:
            return
        self.requested_history = history
        self._request("list", (self.scope, history[-1]))

    def next_page(self):
        """Cursor trang sau do server cấp."""
        if self.next_cursor:
            self._load_page(self.cursor_history + [self.next_cursor])

    def previous_page(self):
        """Quay về cursor trước."""
        if len(self.cursor_history) > 1:
            self._load_page(self.cursor_history[:-1])

    def join_by_code(self, code, expected_room_id=None):
        """Gửi mã đã nhập, giữ nguyên hoa/thường; kiểm tra đúng phòng nếu gọi từ popup."""
        args = (code,) if expected_room_id is None else (code, expected_room_id)
        self._request("code", args)

    def prompt_join_by_code(self, room_id, room_name):
        """Mở popup nhập mã cho phòng thi công khai hoặc luyện tập riêng tư chưa vào."""
        if self.worker is not None or self.closing:
            return
        dialog = JoinRoomDialog(room_name, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.join_by_code(dialog.code_input.text(), expected_room_id=room_id)

    def join_public_room(self, room_id):
        """Gửi ID phòng luyện tập công khai để tham gia tự do."""
        self._request("public", (room_id,))

    def _request(self, action, arguments):
        """Mỗi view chỉ chạy một worker; khóa điều khiển để tránh gửi trùng."""
        if self.worker is not None or self.closing:
            return
        if self.network is None:
            self._message("Chưa có kết nối tới server.", error=True)
            return
        self.action = action
        self.pending_alert = None
        self._set_busy(True)
        self._message("Đang tải danh sách…" if action == "list" else "Đang gửi yêu cầu tham gia…")
        self.worker = StudentRoomWorker(self.network, action, arguments, self)
        self.worker.completed.connect(self._show_result)
        self.worker.finished.connect(self._finish_request)
        self.worker.start()

    def _show_result(self, result):
        """Cập nhật widget ở luồng UI; sau tham gia thành công sẽ tải lại đúng tab của phòng."""
        if self.closing:
            return
        if not result.get("success"):
            self.notice = ""
            message = result.get("message", "Không xử lý được yêu cầu.")
            self._message(message, error=True)
            if self.action == "code":
                self.pending_alert = ("error", "Không thể vào phòng", message)
            return
        if self.action == "list":
            self.cursor_history = self.requested_history
            self.next_cursor = result["next_cursor"]
            self.room_list.set_rooms(result["rooms"], len(self.cursor_history),
                                     len(self.cursor_history) > 1, bool(self.next_cursor))
            self._message(self.notice or f"Đã tải {len(result['rooms'])} phòng trên trang này.")
            self.status_label.setVisible(bool(self.notice))
            self.notice = ""
        else:
            self.join_form.code_input.clear()
            room_name = result.get("room_name", "")
            self.notice = f"Đã vào phòng {room_name}" if room_name else "Đã vào phòng."
            self._message(self.notice)
            self.target_scope_after_join = "OFFICIAL" if result.get("type") == "official" else "PRACTICE"
            self.reload_after_join = True
            self.pending_alert = ("info", "Tham gia phòng thành công", self.notice)

    def _finish_request(self):
        """Giải phóng worker rồi mới hiện thông báo và khởi tạo yêu cầu tiếp."""
        self.worker.deleteLater()
        self.worker = None
        self._set_busy(self.closing)
        alert, self.pending_alert = self.pending_alert, None
        if self.closing:
            return
        if alert is not None:
            kind, title, text = alert
            if kind == "error":
                QMessageBox.warning(self, title, text)
            else:
                QMessageBox.information(self, title, text)
        if self.closing:
            return
        if self.reload_after_join:
            self.reload_after_join = False
            self.pending_scope = None
            target_scope = self.target_scope_after_join
            self.target_scope_after_join = "OFFICIAL"
            self.show_category(target_scope)
        elif self.pending_scope is not None:
            scope, self.pending_scope = self.pending_scope, None
            self.show_category(scope)

    def _set_busy(self, busy):
        """View quản lý nút tải lại; các component tự khóa điều khiển của mình."""
        self.reload_button.setEnabled(not busy)
        self.join_form.set_busy(busy)
        self.room_list.set_busy(busy)

    def _message(self, text, error=False):
        """Hiện thông báo đơn giản: đỏ khi lỗi, xanh thương hiệu khi tải/thành công."""
        self.status_label.setStyleSheet(f"color: {'#b91c1c' if error else '#1e3c72'}; font-size: 13px;")
        self.status_label.setText(text)
        self.status_label.setVisible(bool(text))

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