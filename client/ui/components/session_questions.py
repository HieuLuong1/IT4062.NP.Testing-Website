"""Trang làm bài: lưu đáp án theo từng câu rồi nộp bằng bộ chấm của server."""
from ui.components.room_appearance import apply_room_theme
from datetime import datetime
from PyQt6.QtCore import Qt, QSize, QTimer, QThread, pyqtSignal
from PyQt6.QtGui import QPixmap, QPainter, QPen, QColor
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton, QScrollArea,
    QFrame, QButtonGroup, QSizePolicy, QLineEdit, QMessageBox, QLayout,
)
from ui.theme import PRIMARY
from workers.room_lobby_worker import RoomLobbyWorker
from ui.components.custom_inputs import PrimaryButton


class ImageFetchWorker(QThread):
    """Tải lần lượt các ảnh minh họa trên luồng phụ để không làm đơ giao diện."""
    loaded = pyqtSignal(str, object)  # (image_name, bytes | None)

    def __init__(self, network, image_names, parent=None):
        super().__init__(parent)
        self.network = network
        self.image_names = list(image_names)

    def run(self):
        for name in self.image_names:
            if self.isInterruptionRequested():
                break
            res = self.network.get_image(name)
            self.loaded.emit(name, res.get("data") if res.get("success") else None)


class AnswerOption(QPushButton):
    """Một ô đáp án bấm được, tự xuống dòng khi nội dung dài."""
    def __init__(self, letter, text, parent=None):
        """Tạo ô chọn từ nhãn A/B/C/D và nội dung đáp án; chưa gửi dữ liệu mạng."""
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(f"{letter}. {text}")
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self.setMinimumHeight(84)
        self.setStyleSheet("""
            QPushButton { background: #ffffff; border: 1px solid #e2e8f0;
                border-radius: 8px; padding: 0; }
            QPushButton:hover { background: #eef3fb; border-color: #8ca6cf; }
            QPushButton:checked { background: #dbeafe; border: 2px solid #1e3c72; }
            QPushButton:focus { border: 2px solid #2a5298; }
            QLabel { color: #1e3c72; background: transparent; border: none;
                font-size: 14px; padding: 0; }
        """)
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 14, 16, 14)
        label = QLabel(f"{letter}. {text}")
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        # Bấm vào chữ cũng phải chọn ô; QLabel không nhận sự kiện chuột riêng.
        label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        box.addWidget(label)

    def heightForWidth(self, width):
        """Tính chiều cao theo chiều rộng để đáp án dài xuống dòng mà không bị cắt."""
        return max(84, self.layout().totalHeightForWidth(width))

    def sizeHint(self):
        """Đề xuất kích thước ban đầu; layout có thể giãn ô theo cửa sổ."""
        return QSize(240, self.heightForWidth(240))

    def minimumSizeHint(self):
        """Cho phép thu hẹp chiều rộng nhưng giữ chiều cao tối thiểu để bấm chọn."""
        return QSize(0, 84)


class QuestionNumberGrid(QWidget):
    """Tự xuống hàng theo chiều rộng viewport, không tạo thanh cuộn ngang."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(8)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.grid.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(0)
        self._columns = 0

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.reflow()

    def reflow(self):
        columns = max(1, min(4, (self.width() + 8) // 50))
        if columns == self._columns:
            return
        buttons = []
        while self.grid.count():
            buttons.append(self.grid.takeAt(0).widget())
        self._columns = columns
        for index, button in enumerate(buttons):
            self.grid.addWidget(button, index // columns, index % columns)
        rows = (len(buttons) + columns - 1) // columns
        self.setMinimumHeight(max(0, rows * 50 - 8))

    def add_question(self, button):
        self.grid.addWidget(button)
        self._columns = 0
        self.reflow()


class SessionQuestions(QWidget):
    back_requested = pyqtSignal()
    submitted = pyqtSignal(int)

    def __init__(self, parent=None, network=None):
        """Tạo trang câu hỏi có thanh cuộn và phát tín hiệu khi quay lại phòng chờ."""
        super().__init__(parent)
        apply_room_theme(self)
        self.attempt = None
        self.network = network
        self.worker = None
        self.dirty = {}
        self.editors = {}
        self.submitting = False
        self.auto_submitting = False
        self.closed_attempt = False
        self.restoring = False
        self.suspended = False
        self.is_unlimited = False
        self.remaining_seconds = 0
        self.continue_saving = False

        self._image_labels = {}   # image_name -> list[QLabel]
        self._image_cache = {}    # image_name -> bytes
        self._image_worker = None

        self.save_timer = QTimer(self)
        self.save_timer.setSingleShot(True)
        self.save_timer.setInterval(500)
        self.save_timer.timeout.connect(self._send_next)

        self.deadline_timer = QTimer(self)
        self.deadline_timer.setInterval(1000)
        self.deadline_timer.timeout.connect(self._on_tick)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        self.back_button = QPushButton("← Quay lại phòng chờ")
        self.back_button.clicked.connect(self._back)

        # Thanh thao tác chỉ chiếm chiều rộng cần thiết ở hai góc.
        actions = QHBoxLayout()
        actions.addWidget(self.back_button)
        actions.addStretch()

        self.countdown_label = QLabel("")
        self.countdown_label.setStyleSheet(
            "color: #991b1b; background: #fee2e2; border-radius: 6px; "
            "padding: 6px 12px; font-size: 14px; font-weight: 600;")
        actions.addWidget(self.countdown_label)
        actions.addSpacing(12)

        self.submit_button = PrimaryButton("Nộp bài")
        self.submit_button.clicked.connect(self._submit)
        actions.addWidget(self.submit_button)
        layout.addLayout(actions)

        self.heading = QLabel()
        self.heading.setTextFormat(Qt.TextFormat.PlainText)
        self.heading.setWordWrap(True)
        self.heading.setStyleSheet("font-size: 20px; font-weight: bold; color: #1e3c72;")
        layout.addWidget(self.heading)
        self.note = QLabel("Đáp án được tự động lưu sau khi bạn chọn hoặc ngừng nhập.")
        self.note.setWordWrap(True)
        self.note.setStyleSheet("color: #64748b; font-size: 12px;")
        layout.addWidget(self.note)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        body = QHBoxLayout()
        body.addWidget(self.scroll, 1)

        self.navigator = QFrame()
        self.navigator.setObjectName("questionNavigator")
        self.navigator.setFixedWidth(240)
        self.navigator.setStyleSheet("QFrame#questionNavigator { background: white; border: 1px solid #e2e8f0; border-radius: 12px; }")
        sidebar = QVBoxLayout(self.navigator)
        sidebar.setContentsMargins(16, 18, 16, 16)
        sidebar.setSpacing(16)
        navigation_header = QHBoxLayout()
        navigation_header.setSpacing(8)
        navigation_title = QLabel("Câu hỏi")
        navigation_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #1e3c72;")
        navigation_header.addWidget(navigation_title)
        navigation_header.addStretch()
        progress_badge = QFrame()
        progress_badge.setStyleSheet("QFrame { background: #eff6ff; border: none; border-radius: 8px; }")
        progress_row = QHBoxLayout(progress_badge)
        progress_row.setContentsMargins(8, 5, 8, 5)
        progress_row.setSpacing(5)
        progress_icon = QLabel()
        progress_icon.setFixedSize(20, 20)
        # Vẽ icon dấu tích để hiển thị ổn định trên macOS, không phụ thuộc font emoji.
        ratio = self.devicePixelRatioF()
        pixmap = QPixmap(round(20 * ratio), round(20 * ratio))
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#1e3c72"), 1.7)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawEllipse(2, 2, 16, 16)
        painter.drawLine(6, 10, 9, 13)
        painter.drawLine(9, 13, 14, 7)
        painter.end()
        progress_icon.setPixmap(pixmap)
        self.progress = QLabel("0/0")
        self.progress.setStyleSheet("color: #1e3c72; font-size: 13px; font-weight: 600; padding: 0; background: transparent;")
        progress_row.addWidget(progress_icon)
        progress_row.addWidget(self.progress)
        navigation_header.addWidget(progress_badge)
        sidebar.addLayout(navigation_header)
        number_scroll = QScrollArea()
        number_scroll.setWidgetResizable(True)
        number_scroll.setFrameShape(QFrame.Shape.NoFrame)
        number_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        number_scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: white; border: none; }")
        self.numbers = QuestionNumberGrid()
        self.number_grid = self.numbers.grid
        number_scroll.setWidget(self.numbers)
        sidebar.addWidget(number_scroll, 1)
        body.addWidget(self.navigator)
        layout.addLayout(body, 1)

        self.question_buttons = {}
        self.answered = set()

    def show_attempt(self, attempt):
        """Chỉ dựng widget từ dữ liệu server; không nhận hoặc suy đoán đáp án đúng."""
        self.save_timer.stop()
        self.deadline_timer.stop()
        self._image_labels.clear()
        if self._image_worker is not None:
            self._image_worker.requestInterruption()
            self._image_worker.wait()
            self._image_worker.deleteLater()
            self._image_worker = None
        needed_images = []

        self.restoring = True
        self.suspended = False
        self.dirty.clear()
        self.editors.clear()
        self.submitting = False
        self.auto_submitting = False
        self.closed_attempt = False
        self.submit_button.setEnabled(True)
        self.note.setText("Đáp án được tự động lưu sau khi bạn chọn hoặc ngừng nhập.")
        self.attempt = attempt
        self.answered.clear()
        self.question_buttons.clear()

        while self.number_grid.count():
            item = self.number_grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()

        self.progress.setText(f"0/{len(attempt['questions'])}")
        deadline_txt = (
            f"Hạn làm bài (giờ server): {attempt['deadline']}"
            if attempt.get("deadline")
            else "Chế độ luyện tập • Không giới hạn thời gian"
        )
        self.heading.setText(f"{attempt['session_name']} — {attempt['exam_title']}\n{deadline_txt}")
        content = QWidget()
        layout = QVBoxLayout(content)
        types = {
            "single_choice": "Chọn một đáp án",
            "multiple_choice": "Chọn nhiều đáp án",
            "short_answer": "Trả lời ngắn",
        }

        for number, question in enumerate(attempt["questions"], 1):
            card = QFrame()
            card.setObjectName("questionCard")
            card.setStyleSheet("QFrame#questionCard { background: white; border: 1px solid #e2e8f0; border-radius: 12px; }")
            number_button = QPushButton(str(number))
            number_button.setFixedSize(42, 42)
            number_button.setToolTip(f"Đến câu {number}")
            # Giữ đúng card của từng vòng lặp qua tham số mặc định của lambda.
            number_button.clicked.connect(
                lambda checked=False, target=card: self.scroll.ensureWidgetVisible(target, 0, 16))
            self.question_buttons[number] = number_button
            self.numbers.add_question(number_button)
            self._mark_answered(number, False)

            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(18, 16, 18, 18)
            card_layout.setSpacing(12)
            text = f"Câu {number}. {question['content']}\n({types[question['question_type']]})"
            label = QLabel(text)
            # Nội dung giáo viên nhập được hiển thị dạng chữ, không thực thi HTML.
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            label.setStyleSheet("color: #334155; font-size: 14px; font-weight: 600;")
            card_layout.addWidget(label)

            img_name = (question.get("image_name") or "").strip()
            if img_name:
                img_lbl = QLabel("Đang tải ảnh minh họa…")
                img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                img_lbl.setStyleSheet(
                    "color: #64748b; font-size: 12px; background: #f8fafc; "
                    "border: 1px dashed #cbd5e1; border-radius: 8px; padding: 8px;"
                )
                card_layout.addWidget(img_lbl)
                self._image_labels.setdefault(img_name, []).append(img_lbl)
                if img_name in self._image_cache:
                    self._apply_image_to_label(img_lbl, self._image_cache[img_name])
                elif img_name not in needed_images:
                    needed_images.append(img_name)

            if question["question_type"] == "short_answer":
                answer_input = QLineEdit()
                answer_input.setPlaceholderText("Nhập câu trả lời")
                answer_input.setMaxLength(500)
                self.editors[number] = answer_input
                answer_input.setText(question.get("saved_answer", {}).get("text", ""))
                # Xóa hết hoặc chỉ nhập khoảng trắng thì trở về trạng thái chưa trả lời.
                answer_input.textChanged.connect(
                    lambda text, n=number: self._answer_changed(n))
                self._mark_answered(number, bool(answer_input.text().strip()))
                card_layout.addWidget(answer_input)
            else:
                grid = QGridLayout()
                grid.setSpacing(12)
                grid.setColumnStretch(0, 1)
                grid.setColumnStretch(1, 1)
                # Mỗi câu có nhóm riêng: một đáp án chỉ chọn một ô, nhiều đáp án
                # thì được bật/tắt từng ô; lưu các ID option thay vì nhãn A/B/C/D.
                group = QButtonGroup(card)
                group.setExclusive(question["question_type"] == "single_choice")
                self.editors[number] = group
                group.buttonToggled.connect(
                    lambda button, checked, n=number: self._answer_changed(n))
                for index, option in enumerate(question["options"]):
                    button = AnswerOption(chr(ord("A") + index), option["content"], card)
                    button.setProperty("option_id", option["option_id"])
                    group.addButton(button, index)
                    button.setChecked(option["option_id"] in question.get("saved_answer", {}).get("option_ids", []))
                    # Chia lấy nguyên là hàng, chia lấy dư là cột: 4 ô thành lưới 2x2.
                    grid.addWidget(button, index // 2, index % 2)
                self._mark_answered(number, any(button.isChecked() for button in group.buttons()))
                card_layout.addLayout(grid)
            layout.addWidget(card)

        layout.addStretch()
        # Gỡ trang cũ và hẹn Qt giải phóng để không giữ widget của lượt trước.
        old = self.scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        self.scroll.setWidget(content)
        self.restoring = False

        if needed_images and self.network is not None:
            self._image_worker = ImageFetchWorker(self.network, needed_images, self)
            self._image_worker.loaded.connect(self._on_image_loaded)
            self._image_worker.finished.connect(self._clear_image_worker)
            self._image_worker.start()

        # Bài luyện tập không giới hạn thời gian: không đếm ngược và không tự động nộp.
        deadline_val = (attempt.get("deadline") or "").strip()
        has_server_rem = isinstance(attempt.get("remaining_seconds"), int) and attempt["remaining_seconds"] > 0
        self.is_unlimited = (not deadline_val and not has_server_rem)
        if self.is_unlimited:
            self.remaining_seconds = 0
            self.countdown_label.setStyleSheet(
                "color: #0f766e; background: #f0fdfa; border: 1px solid #99f6e4; "
                "border-radius: 6px; padding: 6px 12px; font-size: 13px; font-weight: 600;"
            )
            self.countdown_label.setText("Không giới hạn thời gian")
        else:
            self.countdown_label.setStyleSheet(
                "color: #991b1b; background: #fee2e2; border-radius: 6px; "
                "padding: 6px 12px; font-size: 14px; font-weight: 600;"
            )
            self.remaining_seconds = self._calc_remaining_seconds(attempt)
            self._update_countdown_label()
            if self.remaining_seconds > 0:
                self.deadline_timer.start()
            else:
                self._auto_submit()

    @staticmethod
    def _apply_image_to_label(lbl, raw_bytes):
        pix = QPixmap()
        if raw_bytes and pix.loadFromData(raw_bytes):
            lbl.setText("")
            lbl.setStyleSheet("border: 1px solid #e2e8f0; border-radius: 8px; padding: 4px; background: white;")
            lbl.setPixmap(
                pix.scaled(
                    680, 360,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            lbl.setText("Không tải được ảnh minh họa.")

    def _on_image_loaded(self, name, raw_bytes):
        if raw_bytes:
            self._image_cache[name] = raw_bytes
        for lbl in self._image_labels.get(name, []):
            self._apply_image_to_label(lbl, raw_bytes)

    def _clear_image_worker(self):
        if self._image_worker is not None:
            self._image_worker.deleteLater()
            self._image_worker = None

    @staticmethod
    def _calc_remaining_seconds(attempt):
        """Ưu tiên remaining_seconds từ server; nếu không có thì tính từ deadline/server_time."""
        if "remaining_seconds" in attempt and isinstance(attempt["remaining_seconds"], int):
            return max(0, attempt["remaining_seconds"])
        deadline_str = attempt.get("deadline")
        server_str = attempt.get("server_time")
        try:
            deadline = datetime.strptime(deadline_str, "%Y-%m-%d %H:%M:%S")
            now = datetime.strptime(server_str, "%Y-%m-%d %H:%M:%S") if server_str else datetime.now()
            return max(0, int((deadline - now).total_seconds()))
        except Exception:
            return 0

    def _update_countdown_label(self):
        """Cập nhật chuỗi đếm ngược trên thanh thao tác."""
        m, s = divmod(max(0, self.remaining_seconds), 60)
        h, m = divmod(m, 60)
        text = f"⏱ {h:02d}:{m:02d}:{s:02d}" if h > 0 else f"⏱ {m:02d}:{s:02d}"
        self.countdown_label.setText(text)

    def _on_tick(self):
        """Giảm 1 giây mỗi nhịp; về 0 thì khóa bài và tự động nộp."""
        if self.is_unlimited or self.closed_attempt or self.submitting:
            self.deadline_timer.stop()
            return
        if self.remaining_seconds > 0:
            self.remaining_seconds -= 1
            self._update_countdown_label()
            return
        self._auto_submit()

    def _auto_submit(self):
        """Tự động nộp khi hết giờ mà không hỏi hộp thoại xác nhận."""
        self.deadline_timer.stop()
        if self.is_unlimited or self.closed_attempt or self.submitting or self.network is None:
            return
        self.auto_submitting = True
        self.submitting = True
        self.save_timer.stop()
        self._enable_editing(False)
        self.note.setText("Hết giờ làm bài! Đang tự động lưu đáp án và nộp bài…")
        self._send_next()

    def _mark_answered(self, number, answered):
        """Đổi màu số câu theo nội dung UI; màu xanh không có nghĩa là đã lưu server."""
        if answered:
            self.answered.add(number)
        else:
            self.answered.discard(number)
        background, color = (PRIMARY, "white") if answered else ("white", "#1e3c72")
        self.question_buttons[number].setStyleSheet(
            f"QPushButton {{ background: {background}; color: {color}; "
            "border: 1px solid #b8c6da; border-radius: 6px; padding: 0; }")
        self.progress.setText(f"{len(self.answered)}/{len(self.attempt['questions'])}")
        self.progress.setToolTip(f"Đã trả lời {len(self.answered)} trên {len(self.attempt['questions'])} câu")

    def _answer_payload(self, number):
        """Chụp nội dung hiện tại để worker không truy cập widget ở luồng phụ."""
        editor = self.editors[number]
        if isinstance(editor, QLineEdit):
            return {"text": editor.text().strip()}
        return {"option_ids": sorted(button.property("option_id")
                                     for button in editor.buttons() if button.isChecked())}

    def _answer_changed(self, number):
        """Gộp các lần sửa liên tiếp; mỗi câu chỉ giữ bản mới nhất đang chờ lưu."""
        if self.restoring or self.closed_attempt:
            return
        answer = self._answer_payload(number)
        self._mark_answered(number, bool(answer.get("text") or answer.get("option_ids")))
        self.dirty[number] = answer
        self.note.setText("Có đáp án đang chờ lưu…")
        self.save_timer.start()

    def _send_next(self):
        """Chỉ gửi một yêu cầu mỗi lần; lưu hết hàng đợi trước khi SUBMIT_EXAM."""
        if self.suspended or self.worker is not None or self.closed_attempt or self.network is None:
            return
        # Còn câu chưa lưu 
        if self.dirty:
            number = next(iter(self.dirty))
            payload = self.dirty[number].copy()
            question_id = self.attempt["questions"][number - 1]["attempt_question_id"]
            self.pending = ("save_answer", number, payload)
            arguments = (question_id, payload)
        elif self.submitting:
            self.pending = ("submit_exam", None, None)
            arguments = (self.attempt["attempt_id"],)
        else:
            self.note.setText("Đã lưu tất cả đáp án lên server.")
            return
        self.worker = RoomLobbyWorker(self.network, self.pending[0], arguments, self)
        self.worker.completed.connect(self._receive_result)
        self.worker.finished.connect(self._request_finished)
        self.worker.start()

    def _receive_result(self, result):
        """Chỉ xóa bản đã được xác nhận; bản sửa mới trong lúc gửi vẫn ở hàng đợi."""
        self.continue_saving = result.get("success", False)
        action, number, payload = self.pending
        if not result.get("success"):
            self.submitting = False
            self.closed_attempt = action == "submit_exam" and result.get("uncertain", False)
            self._enable_editing(not self.closed_attempt)
            self.note.setText(result.get("message", "Không xử lý được yêu cầu."))
            return
        if action == "save_answer":
            if self.dirty.get(number) == payload:
                del self.dirty[number]
        else:
            self.deadline_timer.stop()
            self.closed_attempt = True
            self.submitting = False
            self._enable_editing(False)
            if self.auto_submitting:
                self.note.setText("Hết giờ! Hệ thống đã tự động nộp bài. Kết quả được xem tại phòng chờ.")
                QMessageBox.information(
                    self,
                    "Hết giờ làm bài",
                    "Đã hết thời gian làm bài. Hệ thống đã tự động nộp bài của bạn."
                )
            else:
                self.note.setText("Đã nộp bài. Kết quả được xem tại phòng chờ.")
            self.submitted.emit(self.attempt["attempt_id"])

    def _request_finished(self):
        """Giải phóng worker trước khi bắt đầu lưu câu kế tiếp."""
        self.worker.deleteLater()
        self.worker = None
        if self.continue_saving and not self.closed_attempt:
            self._send_next()

    def _enable_editing(self, enabled):
        """Khóa lựa chọn khi đang nộp hoặc khi đã kết thúc lượt làm bài."""
        for editor in self.editors.values():
            if isinstance(editor, QLineEdit):
                editor.setEnabled(enabled)
            else:
                for button in editor.buttons():
                    button.setEnabled(enabled)
        self.submit_button.setEnabled(enabled)

    def _submit(self):
        """Xác nhận, khóa chỉnh sửa rồi lưu mọi đáp án còn chờ trước khi nộp."""
        if self.closed_attempt or self.submitting or self.network is None:
            return
        answer = QMessageBox.question(
            self, "Nộp bài", f"Bạn đã trả lời {len(self.answered)}/{len(self.attempt['questions'])} câu. Nộp bài ngay?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.deadline_timer.stop()
        self.auto_submitting = False
        self.submitting = True
        self.save_timer.stop()
        self._enable_editing(False)
        self.note.setText("Đang lưu đáp án và nộp bài…")
        self._send_next()

    def _back(self):
        """Không rời trang khi còn dữ liệu chưa được server xác nhận lưu."""
        if self.dirty or self.worker is not None or self.submitting:
            self.note.setText("Đang lưu đáp án trước khi quay lại. Nếu lưu lỗi, hãy kiểm tra kết nối rồi thử lại.")
            self.save_timer.stop()
            self._send_next()
            return
        self.deadline_timer.stop()
        self.back_requested.emit()

    def wait_for_request(self):
        """Dừng hẹn giờ và chờ request hiện tại trước khi trang bị hủy."""
        self.suspended = True
        self.save_timer.stop()
        self.deadline_timer.stop()
        if self._image_worker is not None:
            self._image_worker.requestInterruption()
            self._image_worker.wait()
            self._image_worker.deleteLater()
            self._image_worker = None
        if self.worker is not None:
            self.worker.wait()
        # Khi rời toàn bộ trang/đăng xuất, gửi nốt bản mới nhất đã chụp.
        # Lưu thay thế là idempotent: gửi lại bản đang chờ xác nhận không tạo bản trùng.
        if self.network is not None and not self.closed_attempt:
            for number, payload in list(self.dirty.items()):
                question_id = self.attempt["questions"][number - 1]["attempt_question_id"]
                result = self.network.save_answer(question_id, payload)
                if not result.get("success"):
                    self.note.setText(result.get("message", "Chưa lưu được đáp án."))
                    break
                if self.dirty.get(number) == payload:
                    del self.dirty[number]

    def resume_saving(self):
        """Tiếp tục hàng đợi khi quay lại trang còn được giữ trong cửa sổ."""
        self.suspended = False
        if self.dirty:
            self.save_timer.start()