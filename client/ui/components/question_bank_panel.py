"""Giao diện Quản lý Ngân hàng câu hỏi & Phân loại độ khó dành cho Giảng viên.

Luồng phối hợp UI <-> Network:
    TeacherView (chọn tab Ngân hàng câu hỏi) -> QuestionBankPanel.activate()
      -> QuestionBankWorker (luồng phụ) -> NetworkClient -> Server C (exam_manager.c)
      -> nhận tín hiệu completed(dict) -> cập nhật bảng / mở QuestionEditorDialog.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel, QComboBox, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QDialog, QTextEdit, QCheckBox, QButtonGroup, QStackedWidget, QMessageBox
)
from ui.theme import PRIMARY_BUTTON_STYLE
from workers.question_worker import QuestionBankWorker

TYPE_LABELS = {"single_choice": "Chọn 1 đáp án", "multiple_choice": "Chọn nhiều đáp án", "short_answer": "Điền câu trả lời ngắn"}
DIFF_META = {"easy": ("Dễ", "#166534", "#dcfce7"), "medium": ("Trung bình", "#1e3c72", "#dbeafe"), "hard": ("Khó", "#9a3412", "#ffedd5"), "very_hard": ("Cực khó", "#991b1b", "#fee2e2")}


class QuestionEditorDialog(QDialog):
    """Hộp thoại Thêm mới hoặc Chỉnh sửa câu hỏi (hỗ trợ 3 dạng và 4 mức độ khó)."""

    def __init__(self, chapters: list[dict], question: dict = None, parent=None):
        """Khởi tạo form nhập câu hỏi và đáp án.

        Args:
            chapters: Danh sách chương học GV được dạy để đổ vào ComboBox chọn chương.
            question: Dict chi tiết câu hỏi (nếu đang mở chế độ Sửa), hoặc None khi Thêm mới.
            parent:   Widget cha (QuestionBankPanel).
        Kết quả sau khi người dùng bấm Lưu hợp lệ sẽ nằm ở thuộc tính self.payload.
        """
        super().__init__(parent)
        self.setWindowTitle("Sửa câu hỏi" if question else "Thêm câu hỏi mới")
        self.setMinimumWidth(540)
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # Bước 1: Chọn Môn/Chương, Dạng câu hỏi và Mức độ khó
        layout.addWidget(QLabel("Môn học / Chương"))
        self.cb_chapter = QComboBox()
        for ch in chapters:
            self.cb_chapter.addItem(f"{ch['course_name']} — {ch['chapter_title']}", ch["chapter_id"])
        layout.addWidget(self.cb_chapter)

        meta = QHBoxLayout()
        self.cb_type, self.cb_diff = QComboBox(), QComboBox()
        for k, v in TYPE_LABELS.items():
            self.cb_type.addItem(v, k)
        for k, (v, _, _) in DIFF_META.items():
            self.cb_diff.addItem(v, k)
        # Đổi dạng câu hỏi -> tự động đổi giao diện nhập đáp án (trắc nghiệm / điền từ)
        self.cb_type.currentIndexChanged.connect(self._on_type_changed)
        for lbl, box in (("Dạng câu hỏi", self.cb_type), ("Độ khó", self.cb_diff)):
            col = QVBoxLayout()
            col.addWidget(QLabel(lbl))
            col.addWidget(box)
            meta.addLayout(col, 1)
        layout.addLayout(meta)

        # Bước 2: Ô nhập nội dung đề bài
        layout.addWidget(QLabel("Nội dung câu hỏi (không chứa |, ;, ~)"))
        self.txt_content = QTextEdit()
        self.txt_content.setFixedHeight(74)
        layout.addWidget(self.txt_content)

        # Bước 3: QStackedWidget chứa 2 trang nhập đáp án tương ứng với dạng câu hỏi
        self.ans_stack = QStackedWidget()
        self.ans_stack.addWidget(self._build_choice_page())  # Trang 0: Trắc nghiệm (single/multiple)
        self.ans_stack.addWidget(self._build_short_page())   # Trang 1: Điền câu trả lời ngắn
        layout.addWidget(self.ans_stack)

        # Bước 4: Hàng nút Hủy / Lưu
        btns = QHBoxLayout()
        btns.addStretch()
        btn_cancel, btn_save = QPushButton("Hủy"), QPushButton("Lưu câu hỏi")
        btn_save.setStyleSheet(PRIMARY_BUTTON_STYLE)
        btn_cancel.clicked.connect(self.reject)
        btn_save.clicked.connect(self._on_save)
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_save)
        layout.addLayout(btns)

        if question:
            self._fill_existing(question)
        else:
            self._on_type_changed()

    def _build_choice_page(self) -> QWidget:
        """Tạo trang nhập 4 phương án trắc nghiệm kèm QCheckBox đánh dấu đáp án đúng."""
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 4, 0, 0)
        self.lbl_choice_hint = QLabel()
        self.lbl_choice_hint.setStyleSheet("font-weight: 600; color: #1e3c72;")
        box.addWidget(self.lbl_choice_hint)
        # Dùng QButtonGroup để bật/tắt chế độ chọn duy nhất (exclusive) khi đổi giữa 1 và nhiều đáp án
        self.opt_group, self.opt_checks, self.opt_edits = QButtonGroup(self), [], []
        for i in range(4):
            row, chk, edt = QHBoxLayout(), QCheckBox("Đúng"), QLineEdit()
            edt.setPlaceholderText(f"Phương án {i + 1}")
            self.opt_group.addButton(chk, i)
            self.opt_checks.append(chk)
            self.opt_edits.append(edt)
            row.addWidget(chk)
            row.addWidget(edt, 1)
            box.addLayout(row)
        return page

    def _build_short_page(self) -> QWidget:
        """Tạo trang nhập danh sách đáp án chấp nhận (mỗi dòng 1 đáp án) cho short_answer."""
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 4, 0, 0)
        lbl = QLabel("Các đáp án được chấp nhận (mỗi dòng 1 đáp án):")
        lbl.setStyleSheet("font-weight: 600; color: #1e3c72;")
        self.txt_short = QTextEdit()
        self.txt_short.setFixedHeight(90)
        box.addWidget(lbl)
        box.addWidget(self.txt_short)
        return page

    def _on_type_changed(self):
        """Chuyển trang đáp án và chế độ chọn (1 đúng vs nhiều đúng) theo dạng câu hỏi đang chọn."""
        q_type = self.cb_type.currentData()
        if q_type == "short_answer":
            self.ans_stack.setCurrentIndex(1)
            return
        self.ans_stack.setCurrentIndex(0)
        is_single = (q_type == "single_choice")
        self.opt_group.setExclusive(is_single)
        self.lbl_choice_hint.setText("Đánh dấu đúng 1 phương án đúng:" if is_single else "Đánh dấu các phương án đúng:")
        # Nếu chuyển từ nhiều đáp án sang 1 đáp án mà đang tick nhiều ô -> giữ ô đầu tiên
        if is_single:
            kept = False
            for chk in self.opt_checks:
                if chk.isChecked() and kept:
                    chk.setChecked(False)
                kept = kept or chk.isChecked()

    def _fill_existing(self, q: dict):
        """Điền sẵn dữ liệu của câu hỏi cũ vào form khi mở chế độ Sửa."""
        for combo, val in ((self.cb_chapter, q["chapter_id"]), (self.cb_type, q["question_type"]), (self.cb_diff, q["difficulty"])):
            if (idx := combo.findData(val)) >= 0:
                combo.setCurrentIndex(idx)
        self.txt_content.setPlainText(q.get("content", ""))
        self._on_type_changed()
        answers = q.get("answers", [])
        if q["question_type"] == "short_answer":
            self.txt_short.setPlainText("\n".join(a["text"] for a in answers))
        else:
            for i, ans in enumerate(answers[:4]):
                self.opt_edits[i].setText(ans.get("text", ""))
                self.opt_checks[i].setChecked(bool(ans.get("is_correct")))

    def _on_save(self):
        """Kiểm tra hợp lệ dữ liệu trên form, đóng gói vào self.payload rồi đóng Dialog."""
        content = " ".join(self.txt_content.toPlainText().split())
        if self.cb_chapter.count() == 0 or len(content) < 3:
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng chọn chương và nhập nội dung (>= 3 ký tự).")
            return
        q_type = self.cb_type.currentData()
        if q_type == "short_answer":
            answers = [{"is_correct": True, "text": ln.strip()} for ln in self.txt_short.toPlainText().splitlines() if ln.strip()]
            if not answers:
                QMessageBox.warning(self, "Thiếu đáp án", "Vui lòng nhập ít nhất 1 đáp án đúng.")
                return
        else:
            answers = [{"is_correct": c.isChecked(), "text": e.text().strip()} for c, e in zip(self.opt_checks, self.opt_edits) if e.text().strip()]
            correct = sum(1 for a in answers if a["is_correct"])
            if len(answers) < 2 or (q_type == "single_choice" and correct != 1) or (q_type == "multiple_choice" and correct < 1):
                QMessageBox.warning(self, "Sai phương án", "Kiểm tra lại số phương án (>= 2) và số đáp án đúng.")
                return
        self.payload = {"chapter_id": self.cb_chapter.currentData(), "question_type": q_type, "difficulty": self.cb_diff.currentData(), "content": content, "answers": answers}
        self.accept()


class QuestionBankPanel(QWidget):
    """Tab Ngân hàng câu hỏi nhúng trong TeacherView (lọc, xem, thêm, sửa, xóa câu hỏi)."""

    def __init__(self, network, parent=None):
        """Dựng giao diện bộ lọc và bảng câu hỏi; chưa gọi mạng ngay để tránh gọi sai vai trò khi tab ẩn.

        Args:
            network: Đối tượng NetworkClient dùng chung trên phiên đăng nhập của Giảng viên.
            parent:  Widget cha (TeacherView).
        """
        super().__init__(parent)
        self.network, self.worker, self.chapters, self.questions = network, None, [], []
        self._reload_after_request = False
        self.closing = False
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 16)
        root.setSpacing(10)

        # Bước 1: Thanh tiêu đề + nút mở hộp thoại Thêm câu hỏi
        header = QHBoxLayout()
        title = QLabel("NGÂN HÀNG CÂU HỎI")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1e3c72;")
        header.addWidget(title)
        header.addStretch()
        self.btn_add = QPushButton("+ Thêm câu hỏi")
        self.btn_add.setStyleSheet(PRIMARY_BUTTON_STYLE)
        self.btn_add.clicked.connect(self._open_create_dialog)
        header.addWidget(self.btn_add)
        root.addLayout(header)

        # Bước 2: Thanh lọc theo Môn học, Dạng câu hỏi, Mức độ khó và Từ khóa
        filter_card = QFrame()
        filter_card.setObjectName("adminCard")
        frow = QHBoxLayout(filter_card)
        frow.setContentsMargins(12, 10, 12, 10)
        self.cb_course, self.cb_type, self.cb_diff = QComboBox(), QComboBox(), QComboBox()
        self.cb_course.addItem("Tất cả môn học", 0)
        self.cb_type.addItem("Tất cả dạng", "all")
        self.cb_diff.addItem("Tất cả độ khó", "all")
        for k, v in TYPE_LABELS.items():
            self.cb_type.addItem(v, k)
        for k, (v, _, _) in DIFF_META.items():
            self.cb_diff.addItem(v, k)
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Tìm theo nội dung câu hỏi...")
        self.txt_search.returnPressed.connect(self.reload_questions)
        self.btn_filter = QPushButton("Lọc / Làm mới")
        self.btn_filter.clicked.connect(self.reload_questions)
        for w, stretch in ((self.cb_course, 2), (self.cb_type, 1), (self.cb_diff, 1), (self.txt_search, 2), (self.btn_filter, 0)):
            frow.addWidget(w, stretch)
        root.addWidget(filter_card)

        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet("color: #64748b;")
        root.addWidget(self.lbl_status)

        # Bước 3: Bảng hiển thị danh sách câu hỏi và nút Sửa / Xóa
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["ID", "Môn / Chương", "Nội dung câu hỏi", "Dạng", "Độ khó", "Tác giả", "Thao tác"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        hdr = self.table.horizontalHeader()
        for col in (0, 1, 3, 4, 5):
            hdr.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(6, 130)
        root.addWidget(self.table, 1)

    def activate(self):
        """Được TeacherView gọi khi tab mở lên: nạp danh sách chương lần đầu rồi tải câu hỏi."""
        if self.network is None:
            return
        if not self.chapters:
            self._run_worker(self.network.list_my_chapters, callback=self._on_chapters_loaded)
        else:
            self.reload_questions()

    def deactivate(self):
        """Hook khi chuyển sang tab khác (giữ API đồng bộ với TeacherRooms)."""
        pass

    def reload_questions(self):
        """Đọc giá trị bộ lọc hiện tại trên UI và gửi lệnh LIST_QUESTIONS qua worker nền."""
        if self.network is None or self.closing:
            return
        self.lbl_status.setText("Đang tải danh sách câu hỏi...")
        self._run_worker(self.network.list_questions, self.cb_course.currentData() or 0, self.cb_type.currentData() or "all",
                         self.cb_diff.currentData() or "all", self.txt_search.text().strip(), callback=self._on_questions_loaded)

    def _run_worker(self, fn, *args, callback):
        """Khởi chạy 1 yêu cầu mạng trên luồng phụ và khóa tạm các nút thao tác để tránh bấm trùng."""
        if self.worker is not None:
            return
        self.btn_add.setEnabled(False)
        self.btn_filter.setEnabled(False)
        self.worker = QuestionBankWorker(fn, *args, parent=self)
        self.worker.completed.connect(callback)
        self.worker.finished.connect(self._cleanup_worker)
        self.worker.start()

    def _cleanup_worker(self):
        """Giải phóng QThread sau khi chạy xong và mở lại các nút điều khiển."""
        if self.worker is not None:
            self.worker.deleteLater()
            self.worker = None
        self.btn_add.setEnabled(True)
        self.btn_filter.setEnabled(True)
        # Quyết định tải tiếp sau khi đã dọn worker, không nối finished trong
        # callback kết quả: lúc đó luồng có thể đã phát finished từ trước.
        reload_needed = self._reload_after_request
        self._reload_after_request = False
        if reload_needed and not self.closing:
            self.reload_questions()

    def _on_chapters_loaded(self, res: dict):
        """Đổ danh sách môn học vào ComboBox lọc, sau đó tự động tải tiếp danh sách câu hỏi."""
        if not res.get("success"):
            self.lbl_status.setText(res.get("message", "Không tải được danh sách môn học."))
            return
        self.chapters = res.get("chapters", [])
        # Chặn tín hiệu trong lúc nạp lại item để không kích hoạt sự kiện lọc thừa
        self.cb_course.blockSignals(True)
        self.cb_course.clear()
        self.cb_course.addItem("Tất cả môn học", 0)
        seen = set()
        for ch in self.chapters:
            if ch["course_id"] not in seen:
                seen.add(ch["course_id"])
                self.cb_course.addItem(ch["course_name"], ch["course_id"])
        self.cb_course.blockSignals(False)
        # _cleanup_worker sẽ tải câu hỏi ngay sau khi yêu cầu tải chương kết thúc.
        self._reload_after_request = True

    def _on_questions_loaded(self, res: dict):
        """Nhận danh sách câu hỏi từ Server và gọi _render_table() hiển thị lên bảng."""
        if not res.get("success"):
            self.lbl_status.setStyleSheet("color: #b91c1c;")
            self.lbl_status.setText(res.get("message", "Không tải được câu hỏi."))
            return
        self.questions = res.get("questions", [])
        self.lbl_status.setStyleSheet("color: #166534;")
        self.lbl_status.setText(f"Tìm thấy {len(self.questions)} câu hỏi.")
        self._render_table()

    def _render_table(self):
        """Vẽ lại từng dòng câu hỏi, badge màu theo độ khó và nút Sửa/Xóa theo quyền is_owner."""
        self.table.setRowCount(len(self.questions))
        for row, q in enumerate(self.questions):
            self.table.setRowHeight(row, 44)
            id_item = QTableWidgetItem(str(q["question_id"]))
            id_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 0, id_item)
            self.table.setItem(row, 1, QTableWidgetItem(f"{q['course_name']} / {q['chapter_title']}"))
            self.table.setItem(row, 2, QTableWidgetItem(q["content"]))
            self.table.setItem(row, 3, QTableWidgetItem(TYPE_LABELS.get(q["question_type"], q["question_type"])))
            self.table.setItem(row, 5, QTableWidgetItem(q["author_name"]))

            # Badge màu phân biệt 4 mức độ khó
            d_txt, fg, bg = DIFF_META.get(q["difficulty"], (q["difficulty"], "#334155", "#f1f5f9"))
            badge = QLabel(d_txt)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setStyleSheet(f"background:{bg}; color:{fg}; font-weight:600; font-size:12px; border-radius:10px; padding:3px 8px;")
            bwrap = QWidget()
            QHBoxLayout(bwrap).addWidget(badge, alignment=Qt.AlignmentFlag.AlignCenter)
            bwrap.layout().setContentsMargins(4, 4, 4, 4)
            self.table.setCellWidget(row, 4, bwrap)

            # Chỉ cho phép tác giả tạo câu hỏi (is_owner=True) bấm Sửa/Xóa
            awrap = QWidget()
            al = QHBoxLayout(awrap)
            al.setContentsMargins(4, 4, 4, 4)
            btn_e, btn_d = QPushButton("Sửa"), QPushButton("Xóa")
            btn_e.setEnabled(q["is_owner"])
            btn_d.setEnabled(q["is_owner"])
            btn_e.clicked.connect(lambda _=False, qid=q["question_id"]: self._run_worker(self.network.get_question, qid, callback=self._on_detail_for_edit))
            btn_d.clicked.connect(lambda _=False, qid=q["question_id"]: self._confirm_delete(qid))
            al.addWidget(btn_e)
            al.addWidget(btn_d)
            self.table.setCellWidget(row, 6, awrap)

    def _open_create_dialog(self):
        """Mở hộp thoại thêm mới câu hỏi và gửi CREATE_QUESTION nếu người dùng bấm Lưu."""
        if not self.chapters:
            QMessageBox.information(self, "Thông báo", "Chưa có chương học để thêm câu hỏi.")
            return
        dlg = QuestionEditorDialog(self.chapters, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            p = dlg.payload
            self._run_worker(self.network.create_question, p["chapter_id"], p["question_type"], p["difficulty"], p["content"], p["answers"], callback=self._on_mutation_done)

    def _on_detail_for_edit(self, res: dict):
        """Nhận chi tiết câu hỏi từ GET_QUESTION, mở hộp thoại Sửa rồi gửi UPDATE_QUESTION."""
        if not res.get("success"):
            QMessageBox.warning(self, "Lỗi", res.get("message", "Không tải được chi tiết câu hỏi."))
            return
        q = res["question"]
        dlg = QuestionEditorDialog(self.chapters, question=q, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            p = dlg.payload
            send_upd = lambda: self._run_worker(self.network.update_question, q["question_id"], p["chapter_id"], p["question_type"], p["difficulty"], p["content"], p["answers"], callback=self._on_mutation_done)
            if self.worker is not None:
                self.worker.finished.connect(send_upd)
            else:
                send_upd()

    def _confirm_delete(self, qid: int):
        """Hỏi xác nhận trước khi gửi lệnh DELETE_QUESTION."""
        if QMessageBox.question(self, "Xác nhận xóa", f"Bạn có chắc muốn xóa câu hỏi #{qid}?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self._run_worker(self.network.delete_question, qid, callback=self._on_mutation_done)

    def _on_mutation_done(self, res: dict):
        """Xử lý kết quả sau khi Thêm / Sửa / Xóa: báo thành công và tự tải lại bảng."""
        if not res.get("success"):
            QMessageBox.warning(self, "Không thành công", res.get("message", "Thao tác thất bại."))
            return
        self.lbl_status.setStyleSheet("color: #166534;")
        self.lbl_status.setText(res.get("message", "Thao tác thành công."))
        self._reload_after_request = True

    def wait_for_request(self):
        """Chờ worker nền kết thúc an toàn trước khi đóng cửa sổ TeacherView."""
        self.closing = True
        if self.worker is not None:
            self.worker.wait()
