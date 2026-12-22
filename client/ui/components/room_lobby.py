"""Phòng chờ chung: đọc các kíp và trạng thái bài từ server, cập nhật mỗi 3 giây."""
from ui.components.room_appearance import apply_room_theme
from ui.components.room_appearance import make_room_card, style_room_table, set_room_badge, RoomSessionTable
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidgetItem, QHeaderView, QAbstractItemView, QStackedWidget, QMessageBox,
    QScrollArea, QFrame, QDialog
)
from ui.theme import apply_theme, PRIMARY_BUTTON_STYLE
from workers.room_lobby_worker import RoomLobbyWorker
from ui.components.session_questions import SessionQuestions
from ui.components.session_monitor import SessionMonitor
from ui.components.custom_inputs import TableActionButton
from ui.components.practice_results import choose_practice_attempt

STATUS_LABELS = {"scheduled": "Chưa mở", "running": "Đang diễn ra",
                 "completed": "Đã kết thúc", "cancelled": "Đã hủy"}
ATTEMPT_LABELS = {"in_progress": "Đang làm", "submitted": "Đã nộp", "cancelled_cheat": "Đã hủy"}


class PracticeReviewDialog(QDialog):
    """Hộp thoại xem lại bài làm và đáp án chi tiết cho phòng luyện tập."""

    def __init__(self, review: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Xem lại bài luyện tập — {review.get('exam_title', '')}")
        self.setMinimumSize(720, 560)
        apply_theme(self)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        raw_items = review.get("review")
        has_snapshot = isinstance(raw_items, list)
        questions = raw_items if has_snapshot else []
        correct_cnt = sum(1 for q in questions if q.get("is_correct"))

        summary = QFrame()
        summary.setObjectName("reviewHdrCard")
        summary.setStyleSheet("QFrame#reviewHdrCard { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; }")
        slay = QHBoxLayout(summary)
        slay.setContentsMargins(16, 12, 16, 12)
        slay.setSpacing(12)
        info_col = QVBoxLayout()
        info_col.setSpacing(3)
        lbl_title = QLabel(f"{review.get('session_name', '')} — {review.get('exam_title', '')}")
        lbl_title.setTextFormat(Qt.TextFormat.PlainText)
        lbl_title.setWordWrap(True)
        lbl_title.setStyleSheet("font-size: 16px; font-weight: 700; color: #1e3c72; border: none;")
        meta_parts = []
        if review.get("attempt_id"):
            meta_parts.append(f"Lượt #{review['attempt_id']}")
        if review.get("submit_at"):
            meta_parts.append(f"Nộp lúc: {review['submit_at']}")
        if has_snapshot:
            meta_parts.append(f"Số câu đúng: {correct_cnt}/{len(questions)}")
        lbl_sub = QLabel("   •   ".join(meta_parts))
        lbl_sub.setStyleSheet("font-size: 13px; color: #64748b; border: none;")
        info_col.addWidget(lbl_title)
        info_col.addWidget(lbl_sub)
        slay.addLayout(info_col, 1)

        lbl_score = QLabel(f"{float(review.get('score', 0.0)):.2f} / 10")
        lbl_score.setStyleSheet(
            "background: #eff6ff; color: #1e3c72; font-size: 18px; font-weight: 700; "
            "border: 1px solid #bfdbfe; border-radius: 8px; padding: 8px 14px;"
        )
        slay.addWidget(lbl_score)
        root.addWidget(summary)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        blay = QVBoxLayout(body)
        blay.setContentsMargins(0, 0, 4, 0)
        blay.setSpacing(10)

        if not has_snapshot:
            notice = QFrame()
            notice.setObjectName("reviewNoticeCard")
            notice.setStyleSheet(
                "QFrame#reviewNoticeCard { background: #fffbeb; border: 1px solid #fde68a; border-radius: 10px; }"
            )
            nlay = QVBoxLayout(notice)
            nlay.setContentsMargins(16, 14, 16, 14)
            lbl_notice = QLabel(
                "Lượt làm bài cũ này chưa có bản chụp chi tiết nên chỉ hiển thị điểm số và thời gian nộp bài."
            )
            lbl_notice.setWordWrap(True)
            lbl_notice.setStyleSheet("color: #92400e; font-size: 14px; font-weight: 600; border: none;")
            nlay.addWidget(lbl_notice)
            blay.addWidget(notice)

        for idx, q in enumerate(questions, 1):
            is_ok = bool(q.get("is_correct"))
            card = QFrame()
            card.setObjectName("reviewQCard")
            card.setStyleSheet("QFrame#reviewQCard { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; }")
            clay = QVBoxLayout(card)
            clay.setContentsMargins(14, 12, 14, 12)
            clay.setSpacing(8)

            qtop = QHBoxLayout()
            qtype_map = {
                "single_choice": "Chọn 1 đáp án",
                "multiple_choice": "Chọn nhiều đáp án",
                "short_answer": "Trả lời ngắn",
            }
            qtype_txt = qtype_map.get(q.get("question_type", ""), "")
            title_prefix = f"Câu {idx}." + (f" ({qtype_txt})" if qtype_txt else "")
            q_lbl = QLabel(f"{title_prefix} {q.get('content', '')}")
            q_lbl.setTextFormat(Qt.TextFormat.PlainText)
            q_lbl.setWordWrap(True)
            q_lbl.setStyleSheet("font-size: 14px; font-weight: 600; color: #1f2937; border: none;")
            qtop.addWidget(q_lbl, 1)

            badge = QLabel("✓ Đúng" if is_ok else "✗ Sai")
            badge.setStyleSheet(
                "background: #dcfce7; color: #166534; font-weight: 700; font-size: 12px; border: none; border-radius: 10px; padding: 3px 10px;"
                if is_ok else
                "background: #fee2e2; color: #b91c1c; font-weight: 700; font-size: 12px; border: none; border-radius: 10px; padding: 3px 10px;"
            )
            qtop.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
            clay.addLayout(qtop)

            if q.get("question_type") == "short_answer":
                stu = q.get("answer_text") if "answer_text" in q else q.get("student_text", "")
                stu = stu or "(Chưa trả lời)"
                acc_list = q.get("correct_texts") if "correct_texts" in q else q.get("accepted_answers", [])
                acc = ", ".join(acc_list)
                lbl_stu = QLabel(f"Câu trả lời của bạn: {stu}")
                lbl_stu.setTextFormat(Qt.TextFormat.PlainText)
                lbl_stu.setWordWrap(True)
                lbl_stu.setStyleSheet(
                    f"padding: 7px 10px; border-radius: 6px; font-size: 13px; "
                    f"background: {'#dcfce7' if is_ok else '#fee2e2'}; color: {'#166534' if is_ok else '#991b1b'};"
                )
                lbl_key = QLabel(f"Đáp án được chấp nhận: {acc}")
                lbl_key.setTextFormat(Qt.TextFormat.PlainText)
                lbl_key.setWordWrap(True)
                lbl_key.setStyleSheet(
                    "padding: 7px 10px; border-radius: 6px; font-size: 13px; "
                    "background: #f0fdfa; color: #0f766e; border: 1px solid #99f6e4;"
                )
                clay.addWidget(lbl_stu)
                clay.addWidget(lbl_key)
            else:
                for o_idx, opt in enumerate(q.get("options", [])):
                    letter = chr(ord("A") + o_idx)
                    sel = bool(opt.get("selected"))
                    corr = bool(opt.get("is_correct"))
                    tag = ""
                    if sel and corr:
                        tag = "  [Ý đúng • Bạn đã chọn]"
                        st = "background: #dcfce7; color: #166534; border: 1px solid #86efac; font-weight: 600;"
                    elif corr:
                        tag = "  [Ý đúng • Bạn bỏ sót]"
                        st = "background: #fef9c3; color: #854d0e; border: 1px solid #fde047;"
                    elif sel:
                        tag = "  [Ý sai • Bạn đã chọn]"
                        st = "background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5;"
                    else:
                        st = "background: #f8fafc; color: #475569; border: 1px solid #e2e8f0;"
                    olbl = QLabel(f"{letter}. {opt.get('content', '')}{tag}")
                    olbl.setTextFormat(Qt.TextFormat.PlainText)
                    olbl.setWordWrap(True)
                    olbl.setStyleSheet(f"{st} padding: 7px 10px; border-radius: 6px; font-size: 13px;")
                    clay.addWidget(olbl)
            blay.addWidget(card)

        blay.addStretch()
        scroll.setWidget(body)
        root.addWidget(scroll, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_close = QPushButton("Đóng")
        btn_close.setStyleSheet(PRIMARY_BUTTON_STYLE)
        btn_close.clicked.connect(self.accept)
        btn_row.addWidget(btn_close)
        root.addLayout(btn_row)


class RoomLobby(QWidget):
    back_requested = pyqtSignal()
    create_session_requested = pyqtSignal(object)
    room_stats_requested = pyqtSignal()

    def __init__(self, network, room_id, can_manage=False, parent=None):
        super().__init__(parent)
        self.network, self.room_id = network, room_id
        self.student_mode = not can_manage
        self.can_manage = can_manage
        self.room_type = "official"
        self.worker = None
        self.access_ok = False
        self.server_time = ""
        self.sessions = []
        self.row_buttons = []
        self.practice_buttons = []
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
        self.table_card, card_layout = make_room_card()
        card_layout.addWidget(self.table)
        layout.addWidget(self.table_card, 1)

        # Khung luyện tập dành riêng cho sinh viên ở phòng practice (chia Bài theo Chương & Bài Tổng hợp)
        self.practice_scroll = QScrollArea()
        self.practice_scroll.setWidgetResizable(True)
        self.practice_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.practice_container = QWidget()
        self.practice_layout = QVBoxLayout(self.practice_container)
        self.practice_layout.setContentsMargins(0, 0, 4, 0)
        self.practice_layout.setSpacing(14)
        self.practice_scroll.setWidget(self.practice_container)
        self.practice_scroll.setVisible(False)
        layout.addWidget(self.practice_scroll, 1)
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
            if data.get("review") is not None or data.get("room_type") == "practice":
                PracticeReviewDialog(data, self).exec()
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
        elif self.action == "review":
            PracticeReviewDialog(result["review"], self).exec()
            if self.active:
                self.timer.start()

    def _apply_details(self, details):
        self.access_ok = True
        self.practice = details["type"] == "practice"
        self.server_time = details["server_time"]
        self.sessions = details["sessions"]
        self.can_manage = bool(details["can_manage"])
        self.room_type = details.get("type", "official")
        self.title.setText(details["room_name"])
        # Thông tin phụ giữ ở tooltip, không lặp lại thành nhiều subtitle.
        mode = "Thi thật" if self.room_type == "official" else "Luyện tập"
        visibility = "Công khai" if details["visibility"] == "public" else "Riêng tư"
        self.title.setToolTip(f"{details['teacher_name']} • {mode} • {visibility}")
        self._render_sessions()
        self._message("" if self.sessions else "Phòng chưa có bài thi / kíp thi.")

    def _session_action(self, session):
        """Trạng thái lượt cá nhân được ưu tiên hơn trạng thái kíp để không cho thi lại."""
        attempt = session.get("attempt")
        if attempt and attempt["status"] == "submitted" and self.room_type != "practice":
            return "Xem kết quả", "result", True
        if attempt and attempt["status"] == "cancelled_cheat":
            return "Đã hủy", None, False
        if self.room_type == "practice":
            eligible = (session["status"] == "running")
            text = "Tiếp tục" if attempt and attempt["status"] == "in_progress" else "Luyện tập lại" if attempt else "Luyện tập"
        else:
            eligible = (session["status"] == "running"
                        and session["start_time"] <= self.server_time < session["end_time"])
            text = "Tiếp tục" if attempt else "Vào thi"
        return text, "start_attempt", eligible

    def _render_sessions(self):
        self.row_buttons.clear()
        self.practice_buttons.clear()
        self.monitor_buttons.clear()
        self.history_buttons = []
        use_practice_cards = (self.student_mode and self.room_type == "practice")
        self.table_card.setVisible(not use_practice_cards)
        self.practice_scroll.setVisible(use_practice_cards)

        if use_practice_cards:
            self._render_practice_cards()
            self._update_buttons()
            return
        self.table.setRowCount(0)
        self.table.setRowCount(len(self.sessions))
        for row, session in enumerate(self.sessions):
            attempt = session.get("attempt")
            progress = ATTEMPT_LABELS[attempt["status"]] if attempt else "Chưa làm"
            dur_label = "Không giới hạn" if self.room_type == "practice" else f"{session['duration_minute']} phút"
            st_label = session["start_time"] or "—"
            en_label = session["end_time"] or "—"
            values = (session["session_name"], session["course_name"], session["exam_title"],
                      dur_label, st_label, en_label,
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

    def _render_practice_cards(self):
        """Hiển thị phòng luyện tập cho sinh viên theo 2 nhóm: Theo từng Chương và Bài Tổng hợp."""
        while self.practice_layout.count():
            item = self.practice_layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()

        by_chapter = []
        comprehensive = []
        for s in self.sessions:
            ch_ids = [x for x in (s.get("chapter_ids") or "").split(",") if x]
            if len(ch_ids) == 1:
                by_chapter.append(s)
            else:
                comprehensive.append(s)

        for title_text, group in (
            ("1. Bài luyện tập theo từng Chương", by_chapter),
            ("2. Bài luyện tập Tổng hợp", comprehensive),
        ):
            section = QFrame()
            section.setObjectName("practiceSection")
            section.setStyleSheet("QFrame#practiceSection { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; }")
            slay = QVBoxLayout(section)
            slay.setContentsMargins(16, 14, 16, 14)
            slay.setSpacing(10)

            sec_hdr = QLabel(f"{title_text} ({len(group)})")
            sec_hdr.setStyleSheet("font-size: 16px; font-weight: 700; color: #1e3c72; border: none;")
            slay.addWidget(sec_hdr)

            if not group:
                empty = QLabel("Chưa có bài luyện tập nào trong mục này.")
                empty.setStyleSheet("color: #64748b; font-size: 13px; padding: 6px 0;")
                slay.addWidget(empty)
            else:
                for s in group:
                    slay.addWidget(self._make_practice_item_card(s))

            self.practice_layout.addWidget(section)
        self.practice_layout.addStretch()

    def _make_practice_item_card(self, session: dict) -> QFrame:
        card = QFrame()
        card.setObjectName("practiceCard")
        card.setStyleSheet("QFrame#practiceCard { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; }")
        row = QHBoxLayout(card)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(12)

        info = QVBoxLayout()
        info.setSpacing(3)
        lbl_name = QLabel(f"{session['session_name']} — {session['exam_title']}")
        lbl_name.setTextFormat(Qt.TextFormat.PlainText)
        lbl_name.setWordWrap(True)
        lbl_name.setStyleSheet("font-size: 14px; font-weight: 700; color: #1f2937;")

        scope = session.get("chapter_names") or "Toàn bộ môn học"
        attempt = session.get("attempt")
        progress = ATTEMPT_LABELS[attempt["status"]] if attempt else "Chưa làm"
        status_txt = STATUS_LABELS.get(session["status"], session["status"])
        lbl_meta = QLabel(
            f"{session['course_name']}  •  Phạm vi: {scope}  •  "
            f"{session['question_count']} câu  •  Không giới hạn thời gian  •  "
            f"Trạng thái: {status_txt}  •  Bài của bạn: {progress}"
        )
        lbl_meta.setTextFormat(Qt.TextFormat.PlainText)
        lbl_meta.setWordWrap(True)
        lbl_meta.setStyleSheet("font-size: 12px; color: #64748b;")

        info.addWidget(lbl_name)
        info.addWidget(lbl_meta)
        row.addLayout(info, 1)

        text, action, eligible = self._session_action(session)
        btn = TableActionButton(text)
        btn.setEnabled(eligible and self.access_ok and self.worker is None)
        btn.clicked.connect(lambda checked=False, sid=session["session_id"]: self._activate_session(sid))
        self.practice_buttons.append((session, btn))
        sec_style = (
            "QPushButton { background: #eff6ff; color: #1e3c72; border: 1px solid #bfdbfe; "
            "border-radius: 6px; padding: 8px 14px; font-weight: 600; }"
            "QPushButton:hover { background: #dbeafe; }"
        )
        if session.get("has_history") or attempt:
            btn_hist = TableActionButton("Lịch sử")
            btn_hist.setStyleSheet(sec_style)
            btn_hist.setEnabled(self.access_ok and self.worker is None)
            btn_hist.clicked.connect(lambda checked=False, sid=session["session_id"]: self._view_history(sid))
            self.history_buttons.append(btn_hist)
            row.addWidget(btn_hist)
        if attempt and attempt.get("status") == "submitted":
            btn_rev = TableActionButton("Xem lại bài")
            btn_rev.setStyleSheet(sec_style)
            btn_rev.setEnabled(self.access_ok and self.worker is None)
            btn_rev.clicked.connect(
                lambda checked=False, aid=attempt["attempt_id"]: self._request("review", (aid,))
            )
            row.addWidget(btn_rev)
        row.addWidget(btn)
        return card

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
        for session, button in self.row_buttons + self.practice_buttons:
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
