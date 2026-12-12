from ui.theme import apply_theme
"""Trang chi tiết phòng/phòng chờ dùng chung cho teacher và student.

Dữ liệu và trạng thái do server quyết định. Poll mỗi 3 giây vì client hiện dùng
request/response, chưa có bộ đọc riêng phân loại Server Push bất đồng bộ.
"""
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView, QStackedWidget,
)
from workers.room_lobby_worker import RoomLobbyWorker
from ui.components.session_questions import SessionQuestions
from ui.components.custom_inputs import PrimaryButton

STATUS_LABELS = {"scheduled": "Chờ bắt đầu", "running": "Đang diễn ra",
                 "completed": "Đã kết thúc", "cancelled": "Đã hủy"}


class RoomLobby(QWidget):
    back_requested = pyqtSignal()

    def __init__(self, network, room_id, can_manage=False, parent=None):
        """Giữ ID phòng, không tự cấp quyền; server trả can_manage trong details."""
        super().__init__(parent)
        self.network, self.room_id = network, room_id
        self.student_mode = not can_manage
        self.can_manage = can_manage
        self.worker = None
        self.access_ok = False
        self.server_time = ""
        self.sessions = []
        self.active = False
        # Hai trang cùng thuộc một phòng: danh sách ca và nội dung câu hỏi.
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        root.addWidget(self.stack)
        self.lobby_page = QWidget()
        self.stack.addWidget(self.lobby_page)
        self.questions_page = SessionQuestions(network=self.network)
        self.questions_page.back_requested.connect(self._back_to_lobby)
        self.stack.addWidget(self.questions_page)
        layout = QVBoxLayout(self.lobby_page)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)
        buttons = QHBoxLayout()
        self.back_button = QPushButton("← Danh sách phòng")
        self.back_button.clicked.connect(self.back_requested.emit)
        self.refresh_button = QPushButton("Cập nhật")
        self.refresh_button.clicked.connect(lambda: self.refresh())
        buttons.addWidget(self.back_button)
        buttons.addStretch()
        buttons.addWidget(self.refresh_button)
        layout.addLayout(buttons)
        self.title = QLabel("Đang tải thông tin phòng…")
        self.title.setTextFormat(Qt.TextFormat.PlainText)  # Tên do người dùng nhập không được hiểu là HTML.
        self.title.setWordWrap(True)
        self.title.setStyleSheet("font-size: 22px; color: #1e3c72; font-weight: bold;")
        layout.addWidget(self.title)
        self.info = QLabel("")
        self.info.setTextFormat(Qt.TextFormat.PlainText)
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        self.waiting = QLabel("Chờ cập nhật lịch thi từ máy chủ.")
        self.waiting.setWordWrap(True)
        self.waiting.setStyleSheet("background: #e8eef8; color: #1e3c72; padding: 12px; border-radius: 6px;")
        layout.addWidget(self.waiting)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Kíp", "Môn học", "Đề thi", "Phút", "Bắt đầu", "Kết thúc", "Trạng thái"])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        self.table.cellDoubleClicked.connect(lambda *_: self._enter_session())
        self.table.verticalHeader().setDefaultSectionSize(42)
        self.table.setMinimumHeight(120)
        # Đặt nút trên bảng để không bị khuất khi danh sách ca chiếm hết chiều cao.
        self.enter_button = PrimaryButton("Vào thi ca đã chọn")
        self.enter_button.setVisible(self.student_mode)
        self.enter_button.clicked.connect(self._enter_session)
        layout.addWidget(self.enter_button)
        layout.addWidget(self.table, 1)
        self.message = QLabel("")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        self.timer = QTimer(self)
        self.timer.setInterval(3000)
        self.timer.timeout.connect(lambda: self.refresh(quiet=True))
        apply_theme(self)
        self._update_buttons()

    def activate(self):
        """Chỉ tải/poll khi trang đang được xem, không chạy nền trên phòng đã rời."""
        self.active = True
        if self.stack.currentWidget() is self.lobby_page:
            self.timer.start()
            self.refresh()
        else:
            self.questions_page.resume_saving()

    def deactivate(self):
        """Ngừng polling và chờ yêu cầu đang chạy trước khi đổi/xóa trang."""
        self.active = False
        self.timer.stop()
        self.questions_page.wait_for_request()
        if self.worker is not None:
            self.worker.wait()

    def refresh(self, quiet=False):
        """Cập nhật từ server; không gửi chồng nếu một request chưa kết thúc."""
        if self.stack.currentWidget() is self.lobby_page:
            self._request("details", (self.room_id,), quiet)

    def _request(self, action, arguments, quiet=False):
        """Khóa nút khi gửi; worker dùng NetworkClient có khóa socket dùng chung."""
        if not self.active or self.worker is not None:
            return
        self.action = action
        if not quiet:
            self._message("Đang xử lý…")
        self.worker = RoomLobbyWorker(self.network, action, arguments, self)
        self.worker.completed.connect(self._show_result)
        self.worker.finished.connect(self._finish_request)
        self._update_buttons()
        self.worker.start()

    def _show_result(self, result):
        """Chỉ cập nhật widget ở luồng Qt chính; hiển thị lịch có sẵn."""
        if not self.active:
            return
        if not result.get("success"):
            if self.action == "details":
                self.access_ok = False
                self.timer.stop()  # Không polling mãi nếu mất quyền/mất mạng; nút cập nhật cho phép thử lại.
            self._message(result.get("message", "Không xử lý được yêu cầu."), error=True)
            return
        if self.action == "details":
            self._apply_details(result["details"])
            self.timer.start()
        elif self.action == "start_attempt":
            # Dừng polling khi xem đề; không trộn dữ liệu phòng với trang câu hỏi.
            self.timer.stop()
            self.questions_page.show_attempt(result["attempt"])
            self.stack.setCurrentWidget(self.questions_page)

    def _apply_details(self, details):
        """Hiển thị môn/đề/lịch theo từng session, không suy ra từ tên phòng."""
        selected = self._selected_session()
        selected_id = selected["session_id"] if selected else None
        self.access_ok = True
        self.server_time = details["server_time"]
        self.sessions = details["sessions"]
        self.can_manage = bool(details["can_manage"])
        self.title.setText(details["room_name"])
        mode = "Thi thật" if details["type"] == "official" else "Luyện tập"
        visibility = "Công khai" if details["visibility"] == "public" else "Riêng tư"
        self.info.setText(f"Giảng viên: {details['teacher_name']}  •  {mode}  •  {visibility}  •  "
                          f"{details['member_count']} sinh viên\nGiờ máy chủ: {details['server_time']}  •  Tự cập nhật mỗi 3 giây")
        self.table.setRowCount(0)
        self.table.setRowCount(len(self.sessions))
        for index, session in enumerate(self.sessions):
            values = (session["session_name"], session["course_name"], session["exam_title"],
                      str(session["duration_minute"]), session["start_time"], session["end_time"],
                      STATUS_LABELS[session["status"]])
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                self.table.setItem(index, column, item)
            if session["session_id"] == selected_id:
                self.table.selectRow(index)
        # Lần đầu chọn sẵn ca đang mở và đúng giờ để sinh viên dễ thấy nút vào thi.
        if selected_id is None:
            for index, session in enumerate(self.sessions):
                if (session["status"] == "running"
                        and session["start_time"] <= self.server_time < session["end_time"]):
                    self.table.selectRow(index)
                    break
        if self.message.text() in ("", "Đang xử lý…"):
            self._message("Trạng thái kíp tự cập nhật mỗi 3 giây. Thời gian hiển thị theo máy chủ.")
        running = next((s for s in self.sessions if s["status"] == "running"), None)
        upcoming = next((s for s in self.sessions if s["status"] == "scheduled"), None)
        if running:
            text = f"{running['session_name']} đang diễn ra đến {running['end_time']}. Thời lượng đề: {running['duration_minute']} phút."
        elif upcoming:
            text = f"Đang chờ {upcoming['session_name']}, mở lúc {upcoming['start_time']}. Giảng viên sẽ bắt đầu kíp theo lịch."
        elif self.sessions:
            text = "Các kíp hiện có đã kết thúc hoặc bị hủy. Chờ lịch thi tiếp theo từ giảng viên."
        else:
            text = "Phòng chưa có kíp thi. Giảng viên cần gán đề và đặt lịch trước."
        self.waiting.setText(text)
        self._update_buttons()

    def _message(self, text, error=False):
        """Thông báo ngắn; không xóa lịch khi có lỗi."""
        self.message.setStyleSheet(f"color: {'#b91c1c' if error else '#1e3c72'}; font-size: 13px;")
        self.message.setText(text)

    def _selected_session(self):
        """Lấy bản ghi theo dòng chọn, không đọc ID từ chữ hiển thị trong bảng."""
        row = self.table.currentRow()
        return self.sessions[row] if 0 <= row < len(self.sessions) else None

    def _enter_session(self):
        """Gửi ID ca đang chọn; quyền và thời gian vẫn được server xác minh lại."""
        session = self._selected_session()
        if self.active and session and self.enter_button.isEnabled():
            self._request("start_attempt", (session["session_id"],))

    def _back_to_lobby(self):
        """Hiện lại danh sách ca và lấy trạng thái mới sau thời gian xem câu hỏi."""
        self.stack.setCurrentWidget(self.lobby_page)
        self.timer.start()
        self.refresh()

    def _update_buttons(self):
        """Bật nút vào thi theo ca chọn và giờ server; đây chỉ là kiểm tra ở UI."""
        busy = self.worker is not None
        self.refresh_button.setEnabled(not busy)
        session = self._selected_session()
        # Chuỗi thời gian cùng định dạng YYYY-MM-DD HH:MM:SS nên so sánh được.
        # Server vẫn kiểm tra lại lúc nhận START_ATTEMPT vì trạng thái có thể đã đổi.
        eligible = (session is not None and session["status"] == "running"
                    and session["start_time"] <= self.server_time < session["end_time"])
        self.enter_button.setEnabled(self.student_mode and not self.can_manage
                                     and self.access_ok and not busy and eligible)
        self.enter_button.setToolTip("Chọn ca Đang diễn ra, trong khung giờ thi theo máy chủ.")

    def _finish_request(self):
        """Dọn worker khi luồng kết thúc rồi cho phép gửi yêu cầu tiếp theo."""
        self.worker.deleteLater()
        self.worker = None
        self._update_buttons()
