"""Phòng chờ chung: đọc các kíp và trạng thái bài từ server, cập nhật mỗi 3 giây."""
from ui.components.room_appearance import apply_room_theme
from ui.components.room_appearance import make_room_card, style_room_table, set_room_badge, RoomSessionTable
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidgetItem, QHeaderView, QAbstractItemView, QStackedWidget, QMessageBox,
)
from workers.room_lobby_worker import RoomLobbyWorker
from ui.components.session_questions import SessionQuestions
from ui.components.session_monitor import SessionMonitor
from ui.components.custom_inputs import TableActionButton
from ui.components.practice_results import show_practice_review, choose_practice_attempt

STATUS_LABELS = {"scheduled": "Chưa mở", "running": "Đang diễn ra",
                 "completed": "Đã kết thúc", "cancelled": "Đã hủy"}
ATTEMPT_LABELS = {"in_progress": "Đang làm", "submitted": "Đã nộp", "cancelled_cheat": "Đã hủy"}


class RoomLobby(QWidget):
    back_requested = pyqtSignal()
    create_session_requested = pyqtSignal(object)
    room_stats_requested = pyqtSignal()

    def __init__(self, network, room_id, can_manage=False, parent=None):
        super().__init__(parent)
        self.network, self.room_id = network, room_id
        self.student_mode = not can_manage
        self.can_manage = can_manage
        self.worker = None
        self.access_ok = False
        self.server_time = ""
        self.sessions = []
        self.row_buttons = []
        self.monitor_buttons = []
        self.active = False
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        root.addWidget(self.stack)
        self.lobby_page = QWidget()
        self.stack.addWidget(self.lobby_page)
        self.questions_page = SessionQuestions(network=self.network)
        self.questions_page.back_requested.connect(self._back_to_lobby)
        self.questions_page.submitted.connect(self._on_submitted)
        self.stack.addWidget(self.questions_page)
        self.monitor_page = None
        if not self.student_mode:
            self.monitor_page = SessionMonitor(self.network, self.room_id)
            self.monitor_page.back_requested.connect(self._back_to_lobby)
            self.stack.addWidget(self.monitor_page)
        layout = QVBoxLayout(self.lobby_page)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        back_row = QHBoxLayout()
        self.back_button = QPushButton("← Danh sách phòng")
        self.back_button.clicked.connect(self.back_requested.emit)
        back_row.addWidget(self.back_button)
        back_row.addStretch()
        layout.addLayout(back_row)
        header = QHBoxLayout()
        self.title = QLabel("PHÒNG CHỜ")
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setWordWrap(True)
        self.title.setStyleSheet("font-size: 22px; color: #1e3c72; font-weight: bold;")
        header.addWidget(self.title, 1)
        self.refresh_button = QPushButton("Tải lại danh sách")
        self.refresh_button.clicked.connect(lambda: self.refresh())
        self.create_session_button = QPushButton("Tạo kíp thi")
        self.create_session_button.setVisible(not self.student_mode)
        self.create_session_button.clicked.connect(self._create_session)
        header.addWidget(self.create_session_button)
        self.stats_button = QPushButton("Thống kê")
        self.stats_button.setVisible(not self.student_mode)
        self.stats_button.setToolTip("Thống kê và xuất kết quả của phòng")
        self.stats_button.clicked.connect(self._view_room_stats)
        header.addWidget(self.stats_button)
        header.addWidget(self.refresh_button)
        layout.addLayout(header)
        self.table = RoomSessionTable(0, 9)
        self.table.setHorizontalHeaderLabels([
            "Kíp", "Môn học", "Đề thi", "Thời gian", "Mở kíp", "Đóng kíp",
            "Trạng thái", "Bài của bạn", "Thao tác",
        ])
        self.table.setColumnHidden(4, self.student_mode)
        self.table.setColumnHidden(5, self.student_mode)
        self.table.setColumnHidden(7, not self.student_mode)
        self.table.horizontalHeaderItem(3).setToolTip("Thời lượng làm bài của mỗi sinh viên")
        self.table.horizontalHeaderItem(4).setToolTip("Thời điểm bắt đầu cho phép vào kíp")
        self.table.horizontalHeaderItem(5).setToolTip("Thời điểm đóng kíp")
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(60)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        # Giữ chỗ cho tên đề; bảng cuộn ngang khi thiếu chỗ thay vì ép cột còn vài ký tự.
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(2, 220)
        self.table.horizontalHeader().setSectionResizeMode(8, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(8, 160 if self.student_mode else 140)
        style_room_table(self.table)
        card, card_layout = make_room_card()
        card_layout.addWidget(self.table)
        layout.addWidget(card, 1)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.hide()
        layout.addWidget(self.message)
        self.timer = QTimer(self)
        self.timer.setInterval(3000)
        self.timer.timeout.connect(lambda: self.refresh(quiet=True))
        apply_room_theme(self)
        self._update_buttons()

    def activate(self):
        """Chỉ cập nhật khi trang đang được xem."""
        self.active = True
        if self.stack.currentWidget() is self.lobby_page:
            self.timer.start()
            self.refresh()
        elif self.monitor_page is not None and self.stack.currentWidget() is self.monitor_page:
            self.monitor_page.activate()
        else:
            self.questions_page.resume_saving()

    def deactivate(self):
        self.active = False
        self.timer.stop()
        self.questions_page.wait_for_request()
        if self.monitor_page is not None:
            self.monitor_page.deactivate()
        if self.worker is not None:
            self.worker.wait()

    def refresh(self, quiet=False):
        if self.stack.currentWidget() is self.lobby_page:
            self._request("details", (self.room_id,), quiet)

    def _request(self, action, arguments, quiet=False):
        """Một yêu cầu mỗi lúc; worker dùng chung khóa gửi/nhận của NetworkClient."""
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
        if not self.active:
            return
        if not result.get("success"):
            if self.action == "details":
                self.access_ok = False
                self.timer.stop()
            self._message(result.get("message", "Không xử lý được yêu cầu."), error=True)
            return
        if self.action == "details":
            self._apply_details(result["details"])
            self.timer.start()
        elif self.action == "start_attempt":
            self.timer.stop()
            attempt = result["attempt"]
            for session in self.sessions:
                if session["session_id"] == attempt["session_id"]:
                    session["attempt"] = {"attempt_id": attempt["attempt_id"], "status": "in_progress"}
            self.questions_page.show_attempt(attempt)
            self.stack.setCurrentWidget(self.questions_page)
        elif self.action == "history":
            # Chờ worker finished rồi mới mở dialog; exec() có vòng lặp sự kiện riêng.
            self.pending_history_data = result["history"]
        elif self.action == "result":
            data = result["result"]
            self.timer.stop()
            if data.get("review") is not None:
                show_practice_review(self, data)
                if self.active:
                    self.timer.start()
                return
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Kết quả thi")
            dialog.setTextFormat(Qt.TextFormat.PlainText)
            dialog.setText(f"{data['session_name']} — {data['exam_title']}")
            dialog.setInformativeText(f"Điểm: {data['score']:.2f}/10\nNộp lúc: {data['submit_at']}")
            dialog.setStandardButtons(QMessageBox.StandardButton.Ok)
            dialog.button(QMessageBox.StandardButton.Ok).setText("Đóng")
            dialog.exec()
            if self.active:
                self.timer.start()

    def _apply_details(self, details):
        self.access_ok = True
        self.practice = details["type"] == "practice"
        self.server_time = details["server_time"]
        self.sessions = details["sessions"]
        self.can_manage = bool(details["can_manage"])
        self.title.setText(details["room_name"])
        # Thông tin phụ giữ ở tooltip, không lặp lại thành nhiều subtitle.
        mode = "Thi thật" if details["type"] == "official" else "Luyện tập"
        visibility = "Công khai" if details["visibility"] == "public" else "Riêng tư"
        self.title.setToolTip(f"{details['teacher_name']} • {mode} • {visibility}")
        self._render_sessions()
        self._message("" if self.sessions else "Phòng chưa có kíp thi.")

    def _session_action(self, session):
        """Trạng thái lượt cá nhân được ưu tiên hơn trạng thái kíp để không cho thi lại."""
        attempt = session.get("attempt")
        if attempt and attempt["status"] == "submitted" and not getattr(self, "practice", False):
            return "Xem kết quả", "result", True
        if attempt and attempt["status"] == "cancelled_cheat":
            return "Đã hủy", None, False
        eligible = (session["status"] == "running"
                    and session["start_time"] <= self.server_time < session["end_time"])
        if getattr(self, "practice", False):
            text = "Tiếp tục" if attempt and attempt["status"] == "in_progress" else "Luyện tập lại" if attempt else "Luyện tập"
        else:
            text = "Tiếp tục" if attempt else "Vào thi"
        return text, "start_attempt", eligible

    def _render_sessions(self):
        self.row_buttons.clear()
        self.monitor_buttons.clear()
        self.history_buttons = []
        self.table.setRowCount(0)
        self.table.setRowCount(len(self.sessions))
        for row, session in enumerate(self.sessions):
            attempt = session.get("attempt")
            progress = ATTEMPT_LABELS[attempt["status"]] if attempt else "Chưa làm"
            values = (session["session_name"], session["course_name"], session["exam_title"],
                      f"{session['duration_minute']} phút", session["start_time"], session["end_time"],
                      STATUS_LABELS[session["status"]], progress)
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                self.table.setItem(row, column, item)
            tone = {"scheduled": "orange", "running": "green", "completed": "blue", "cancelled": "red"}[session["status"]]
            set_room_badge(self.table, row, 6, values[6], tone)
            if self.student_mode:
                tone = {"in_progress": "orange", "submitted": "green", "cancelled_cheat": "red"}.get(
                    attempt["status"] if attempt else None, "gray")
                set_room_badge(self.table, row, 7, progress, tone)
            if self.student_mode:
                text, action, eligible = self._session_action(session)
                button = TableActionButton(text)
                button.clicked.connect(lambda checked=False, session_id=session["session_id"]:
                                       self._activate_session(session_id))
                button.setToolTip("Xem điểm lượt đã nộp" if action == "result" else
                                  "Chỉ vào thi khi kíp đã mở và còn trong giờ")
                self.row_buttons.append((session, button))
            else:
                if session["status"] in ("completed", "cancelled"):
                    continue
                button = TableActionButton("Theo dõi")
                button.setToolTip("Theo dõi sinh viên đang làm bài ở kíp này")
                button.clicked.connect(lambda checked=False, session_id=session["session_id"]:
                                       self._open_monitor(session_id))
                self.monitor_buttons.append(button)
            container = QWidget()
            actions = QHBoxLayout(container)
            actions.setContentsMargins(8, 8, 8, 8)
            actions.setAlignment(Qt.AlignmentFlag.AlignCenter)
            actions.addWidget(button)
            action_width = button.minimumWidth() + 24
            if self.student_mode and getattr(self, "practice", False) and session.get("has_history"):
                history_button = TableActionButton("Lịch sử")
                history_button.clicked.connect(lambda checked=False, sid=session["session_id"]: self._view_history(sid))
                actions.addWidget(history_button)
                self.history_buttons.append(history_button)
                action_width += history_button.minimumWidth() + actions.spacing()
            self.table.setColumnWidth(8, max(self.table.columnWidth(8), action_width))
            self.table.setCellWidget(row, 8, container)
            self.table.setRowHeight(row, max(60, button.height() + 20))
        self._update_buttons()

    def _view_history(self, session_id):
        """Lịch sử theo đúng kíp; server kiểm tra chủ sở hữu khi đọc kết quả."""
        if self.worker is not None:
            return
        session = next((s for s in self.sessions if s["session_id"] == session_id), None)
        if session is None:
            return
        self._request("history", (session_id, 0))

    def _activate_session(self, session_id):
        """Kiểm tra lại trạng thái trước khi gửi; server vẫn quyết định quyền cuối cùng."""
        if not self.active or not self.access_ok or self.worker is not None:
            return
        if not self.student_mode:
            return
        session = next((s for s in self.sessions if s["session_id"] == session_id), None)
        if session is None:
            return
        text, action, eligible = self._session_action(session)
        if not eligible or action is None:
            return
        argument = session["attempt"]["attempt_id"] if action == "result" else session_id
        self._request(action, (argument,))

    def _open_monitor(self, session_id):
        """Mở trang theo đúng ID kíp và ngừng polling phòng chờ khi trang bị ẩn."""
        if (not self.active or not self.can_manage or not self.access_ok
                or self.worker is not None or self.monitor_page is None):
            return
        if not any(session["session_id"] == session_id and session["status"] not in ("completed", "cancelled")
                   for session in self.sessions):
            return
        self.timer.stop()
        self.stack.setCurrentWidget(self.monitor_page)
        self.monitor_page.open_session(session_id)

    def _view_room_stats(self):
        """Thống kê thuộc cả phòng nên điều hướng từ thanh thao tác của phòng."""
        if self.active and self.access_ok and self.can_manage and self.worker is None:
            self.room_stats_requested.emit()

    def _create_session(self):
        """Chỉ phát điều hướng; không tạo kíp hoặc đổi trạng thái ở phòng chờ."""
        if self.active and self.access_ok and self.can_manage and self.worker is None:
            self.create_session_requested.emit(self.room_id)

    def _back_to_lobby(self):
        if self.monitor_page is not None:
            self.monitor_page.deactivate()
        self.stack.setCurrentWidget(self.lobby_page)
        self._render_sessions()
        self.timer.start()
        self.refresh()

    def _on_submitted(self, attempt_id):
        """Cập nhật nút ngay khi nộp thành công, sau đó đồng bộ lại từ DB."""
        for session in self.sessions:
            attempt = session.get("attempt")
            if attempt and attempt["attempt_id"] == attempt_id:
                attempt["status"] = "submitted"
        self._back_to_lobby()

    def _update_buttons(self):
        busy = self.worker is not None
        self.refresh_button.setEnabled(not busy)
        self.create_session_button.setEnabled(not self.student_mode and self.can_manage
                                              and self.access_ok and not busy)
        self.stats_button.setEnabled(not self.student_mode and self.can_manage
                                     and self.access_ok and not busy)
        for button in getattr(self, "history_buttons", []):
            button.setEnabled(self.access_ok and not busy)
        for button in self.monitor_buttons:
            button.setEnabled(not self.student_mode and self.can_manage and self.access_ok and not busy)
        for session, button in self.row_buttons:
            text, action, eligible = self._session_action(session)
            if self.student_mode:
                button.setText(text)
            allowed_role = (self.student_mode and not self.can_manage) or (not self.student_mode and self.can_manage)
            button.setEnabled(allowed_role and self.access_ok and not busy and eligible)

    def _message(self, text, error=False):
        self.message.setStyleSheet(f"color: {'#b91c1c' if error else '#1e3c72'}; font-size: 13px;")
        self.message.setText(text)
        self.message.setVisible(bool(text))

    def _finish_request(self):
        self.worker.deleteLater()
        self.worker = None
        self._update_buttons()
        data = getattr(self, "pending_history_data", None)
        self.pending_history_data = None
        if data is not None and self.active:
            self.timer.stop()
            selection = choose_practice_attempt(self, data["attempts"])
            if isinstance(selection, tuple):
                self._request("history", (data["session_id"], selection[1]))
            elif selection is not None:
                self._request("result", (selection,))
            else:
                self.timer.start()
