"""Giao diện Quản lý Ngân hàng câu hỏi & Phân loại độ khó dành cho Giảng viên.

Luồng phối hợp UI <-> Network:
    TeacherView (chọn tab Ngân hàng câu hỏi) -> QuestionBankPanel.activate()
      -> QuestionBankWorker (luồng phụ) -> NetworkClient -> Server C (exam_manager.c)
      -> nhận tín hiệu completed(dict) -> cập nhật bảng / mở QuestionEditorDialog.
"""
import os
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel, QComboBox, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QDialog, QTextEdit, QCheckBox, QButtonGroup, QStackedWidget, QMessageBox,
    QScrollArea, QFileDialog
)
from ui.theme import PRIMARY_BUTTON_STYLE, apply_theme
from ui.components.clean_controls import CleanComboBox
from workers.question_worker import QuestionBankWorker

TYPE_LABELS = {
    "single_choice": "Chọn 1 đáp án",
    "multiple_choice": "Chọn nhiều đáp án",
    "short_answer": "Điền câu trả lời ngắn",
}
DIFF_META = {
    "easy": ("Dễ", "#166534", "#dcfce7"),
    "medium": ("Trung bình", "#1e3c72", "#dbeafe"),
    "hard": ("Khó", "#9a3412", "#ffedd5"),
    "very_hard": ("Cực khó", "#991b1b", "#fee2e2"),
}

PANEL_SCOPED_STYLE = """
QWidget#questionBankPanel {
    background-color: #f7f9fa;
}
QFrame#qbFilterCard, QFrame#qbTableCard {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
}
QLabel#qbFieldLabel {
    color: #475569;
    font-size: 12px;
    font-weight: 600;
}
QWidget#questionBankPanel QComboBox,
QDialog#questionDialog QComboBox {
    padding: 8px 30px 8px 12px;
    min-height: 20px;
    font-size: 13px;
}
QWidget#questionBankPanel QComboBox::drop-down,
QDialog#questionDialog QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 28px;
    border: none;
    background: transparent;
}
QWidget#questionBankPanel QComboBox::down-arrow,
QDialog#questionDialog QComboBox::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
}
QWidget#questionBankPanel QLineEdit {
    padding: 8px 12px;
    min-height: 20px;
    font-size: 13px;
}
QPushButton#qbFilterBtn {
    background-color: #1e3c72;
    color: #ffffff;
    border: 1px solid #1e3c72;
    border-radius: 6px;
    padding: 8px 16px;
    min-height: 20px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#qbFilterBtn:hover {
    background-color: #2a5298;
    border-color: #2a5298;
}
QPushButton#qbFilterBtn:disabled {
    background-color: #cbd5e1;
    border-color: #cbd5e1;
    color: #f8fafc;
}
QPushButton#qbResetBtn {
    background-color: #f1f5f9;
    color: #334155;
    border: 1px solid #dcdcdc;
    border-radius: 6px;
    padding: 8px 14px;
    min-height: 20px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#qbResetBtn:hover {
    background-color: #e2e8f0;
    color: #1e3c72;
}
QPushButton#qbEditBtn {
    background-color: #eff6ff;
    color: #1e3c72;
    border: 1px solid #bfdbfe;
    border-radius: 5px;
    padding: 4px 10px;
    min-height: 22px;
    max-height: 28px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#qbEditBtn:hover {
    background-color: #dbeafe;
    border-color: #93c5fd;
}
QPushButton#qbEditBtn:disabled {
    background-color: #f1f5f9;
    color: #94a3b8;
    border-color: #e2e8f0;
}
QPushButton#qbDeleteBtn {
    background-color: #fef2f2;
    color: #b91c1c;
    border: 1px solid #fecaca;
    border-radius: 5px;
    padding: 4px 10px;
    min-height: 22px;
    max-height: 28px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#qbDeleteBtn:hover {
    background-color: #fee2e2;
    border-color: #fca5a5;
}
QPushButton#qbDeleteBtn:disabled {
    background-color: #f1f5f9;
    color: #94a3b8;
    border-color: #e2e8f0;
}
QTableWidget#qbTable {
    border: none;
    gridline-color: #f1f5f9;
}
QTableWidget#qbTable::item {
    padding: 8px 10px;
    border-bottom: 1px solid #f1f5f9;
}
"""


class QuestionDetailDialog(QDialog):
    """Hộp thoại xem nhanh toàn bộ nội dung câu hỏi và đáp án (mở khi nhấp đúp dòng)."""

    def __init__(self, question: dict, parent=None):
        super().__init__(parent)
        self.edit_requested = False
        self.setWindowTitle(f"Chi tiết câu hỏi #{question['question_id']}")
        self.setMinimumSize(580, 420)
        apply_theme(self)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        top = QHBoxLayout()
        title = QLabel(f"Câu hỏi #{question['question_id']}")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #1e3c72;")
        top.addWidget(title)
        top.addStretch()

        d_txt, fg, bg = DIFF_META.get(question["difficulty"], (question["difficulty"], "#334155", "#f1f5f9"))
        badge = QLabel(d_txt)
        badge.setStyleSheet(
            f"background: {bg}; color: {fg}; font-weight: 600; font-size: 12px; "
            "border-radius: 10px; padding: 4px 12px;"
        )
        top.addWidget(badge)
        root.addLayout(top)

        meta = QLabel(
            f"Môn / Chương: {question['course_name']} — {question['chapter_title']}\n"
            f"Dạng bài: {TYPE_LABELS.get(question['question_type'], question['question_type'])}   •   "
            f"Tác giả: {question['author_name']}"
        )
        meta.setWordWrap(True)
        meta.setStyleSheet("color: #64748b; font-size: 13px; background: #ffffff; padding: 10px 12px; "
                           "border: 1px solid #e2e8f0; border-radius: 8px;")
        root.addWidget(meta)

        lbl_q = QLabel("Nội dung câu hỏi:")
        lbl_q.setStyleSheet("font-weight: 600; color: #1e3c72;")
        root.addWidget(lbl_q)

        q_box = QLabel(question.get("content", ""))
        q_box.setTextFormat(Qt.TextFormat.PlainText)
        q_box.setWordWrap(True)
        q_box.setStyleSheet("background: #ffffff; color: #1f2937; font-size: 14px; padding: 12px; "
                            "border: 1px solid #e2e8f0; border-radius: 8px;")
        root.addWidget(q_box)

        img_name = question.get("image_name", "")
        if img_name:
            lbl_img = QLabel(f"Ảnh đính kèm: {img_name}")
            lbl_img.setStyleSheet("color: #475569; font-size: 12px; font-style: italic;")
            root.addWidget(lbl_img)

        lbl_a = QLabel("Đáp án:")
        lbl_a.setStyleSheet("font-weight: 600; color: #1e3c72;")
        root.addWidget(lbl_a)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        ans_container = QWidget()
        ans_lay = QVBoxLayout(ans_container)
        ans_lay.setContentsMargins(0, 0, 0, 0)
        ans_lay.setSpacing(6)
        for idx, ans in enumerate(question.get("answers", []), start=1):
            is_ok = bool(ans.get("is_correct"))
            prefix = "✓ Đúng" if is_ok else f"Phương án {idx}"
            lbl = QLabel(f"{prefix}:  {ans.get('text', '')}")
            lbl.setTextFormat(Qt.TextFormat.PlainText)
            lbl.setWordWrap(True)
            if is_ok:
                lbl.setStyleSheet("background: #dcfce7; color: #166534; font-weight: 600; "
                                  "padding: 8px 12px; border: 1px solid #bbf7d0; border-radius: 8px;")
            else:
                lbl.setStyleSheet("background: #ffffff; color: #334155; padding: 8px 12px; "
                                  "border: 1px solid #e2e8f0; border-radius: 8px;")
            ans_lay.addWidget(lbl)
        ans_lay.addStretch()
        scroll.setWidget(ans_container)
        root.addWidget(scroll, 1)

        btns = QHBoxLayout()
        btns.addStretch()
        if question.get("is_owner"):
            btn_edit = QPushButton("Chỉnh sửa câu hỏi")
            btn_edit.setStyleSheet(PRIMARY_BUTTON_STYLE)
            btn_edit.clicked.connect(self._request_edit)
            btns.addWidget(btn_edit)
        btn_close = QPushButton("Đóng")
        btn_close.clicked.connect(self.accept)
        btns.addWidget(btn_close)
        root.addLayout(btns)

    def _request_edit(self):
        self.edit_requested = True
        self.accept()


class QuestionEditorDialog(QDialog):
    """Hộp thoại Thêm mới hoặc Chỉnh sửa câu hỏi (hỗ trợ 3 dạng, 4 mức độ khó và ảnh minh họa)."""

    def __init__(self, chapters: list[dict], question: dict = None, parent=None):
        super().__init__(parent)
        self.setObjectName("questionDialog")
        self.setWindowTitle("Sửa câu hỏi" if question else "Thêm câu hỏi mới")
        self.setMinimumWidth(580)
        apply_theme(self)
        self.setStyleSheet(self.styleSheet() + PANEL_SCOPED_STYLE)

        self._image_path = ""
        self._image_name = (question or {}).get("image_name", "")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        # Bước 1: Chọn Môn/Chương, Dạng câu hỏi và Mức độ khó
        lbl_chap = QLabel("Môn học / Chương")
        lbl_chap.setObjectName("qbFieldLabel")
        layout.addWidget(lbl_chap)
        self.cb_chapter = CleanComboBox()
        for ch in chapters:
            self.cb_chapter.addItem(f"{ch['course_name']} — {ch['chapter_title']}", ch["chapter_id"])
        layout.addWidget(self.cb_chapter)

        meta = QHBoxLayout()
        meta.setSpacing(12)
        self.cb_type, self.cb_diff = CleanComboBox(), CleanComboBox()
        for k, v in TYPE_LABELS.items():
            self.cb_type.addItem(v, k)
        for k, (v, _, _) in DIFF_META.items():
            self.cb_diff.addItem(v, k)
        self.cb_type.currentIndexChanged.connect(self._on_type_changed)
        for lbl_txt, box in (("Dạng câu hỏi", self.cb_type), ("Độ khó", self.cb_diff)):
            col = QVBoxLayout()
            col.setSpacing(4)
            lbl = QLabel(lbl_txt)
            lbl.setObjectName("qbFieldLabel")
            col.addWidget(lbl)
            col.addWidget(box)
            meta.addLayout(col, 1)
        layout.addLayout(meta)

        # Bước 2: Ô nhập nội dung đề bài
        lbl_content = QLabel("Nội dung câu hỏi (không chứa ký tự |, ;, ~)")
        lbl_content.setObjectName("qbFieldLabel")
        layout.addWidget(lbl_content)
        self.txt_content = QTextEdit()
        self.txt_content.setFixedHeight(84)
        self.txt_content.setStyleSheet(
            "QTextEdit { background: #fafafa; color: #1f2937; border: 1px solid #dcdcdc; "
            "border-radius: 6px; padding: 8px; font-size: 13px; }"
            "QTextEdit:focus { border: 1px solid #1e3c72; background: #ffffff; }"
        )
        layout.addWidget(self.txt_content)

        # Bước 2B: Đính kèm hình ảnh minh họa (tùy chọn, tối đa 2MB)
        img_row = QHBoxLayout()
        img_row.setSpacing(8)
        self.btn_pick_img = QPushButton("Chọn ảnh…")
        self.btn_pick_img.clicked.connect(self._pick_image)
        self.btn_clear_img = QPushButton("Xóa ảnh")
        self.btn_clear_img.clicked.connect(self._clear_image)
        self.lbl_img_name = QLabel(self._image_name or "Chưa chọn ảnh")
        self.lbl_img_name.setStyleSheet("color: #64748b; font-size: 12px;")
        img_row.addWidget(self.btn_pick_img)
        img_row.addWidget(self.btn_clear_img)
        img_row.addWidget(self.lbl_img_name, 1)
        layout.addLayout(img_row)

        self.lbl_img_preview = QLabel()
        self.lbl_img_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_img_preview.setMaximumHeight(160)
        self.lbl_img_preview.setStyleSheet(
            "border: 1px dashed #cbd5e1; border-radius: 6px; background: #f8fafc;"
        )
        self.lbl_img_preview.setVisible(False)
        layout.addWidget(self.lbl_img_preview)

        # Bước 3: QStackedWidget chứa 2 trang nhập đáp án tương ứng với dạng câu hỏi
        self.ans_stack = QStackedWidget()
        self.ans_stack.addWidget(self._build_choice_page())
        self.ans_stack.addWidget(self._build_short_page())
        layout.addWidget(self.ans_stack)

        # Bước 4: Hàng nút Hủy / Lưu
        btns = QHBoxLayout()
        btns.setSpacing(8)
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

    def _pick_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn ảnh minh họa", "", "Images (*.png *.jpg *.jpeg *.webp)"
        )
        if not path:
            return
        if os.path.getsize(path) > 2 * 1024 * 1024:
            QMessageBox.warning(self, "Ảnh quá lớn", "Chỉ chấp nhận ảnh tối đa 2MB.")
            return
        self._image_path = path
        self.lbl_img_name.setText(os.path.basename(path))
        pix = QPixmap(path)
        if not pix.isNull():
            self.lbl_img_preview.setPixmap(
                pix.scaled(
                    420, 150,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            self.lbl_img_preview.setVisible(True)

    def _clear_image(self):
        self._image_path = ""
        self._image_name = ""
        self.lbl_img_name.setText("Chưa chọn ảnh")
        self.lbl_img_preview.clear()
        self.lbl_img_preview.setVisible(False)

    def _build_choice_page(self) -> QWidget:
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 6, 0, 0)
        box.setSpacing(8)
        self.lbl_choice_hint = QLabel()
        self.lbl_choice_hint.setStyleSheet("font-weight: 600; color: #1e3c72;")
        box.addWidget(self.lbl_choice_hint)
        self.opt_group, self.opt_checks, self.opt_edits = QButtonGroup(self), [], []
        for i in range(4):
            row, chk, edt = QHBoxLayout(), QCheckBox("Đúng"), QLineEdit()
            row.setSpacing(8)
            edt.setPlaceholderText(f"Phương án {i + 1}")
            self.opt_group.addButton(chk, i)
            self.opt_checks.append(chk)
            self.opt_edits.append(edt)
            row.addWidget(chk)
            row.addWidget(edt, 1)
            box.addLayout(row)
        return page

    def _build_short_page(self) -> QWidget:
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 6, 0, 0)
        box.setSpacing(6)
        lbl = QLabel("Các đáp án được chấp nhận (mỗi dòng 1 đáp án):")
        lbl.setStyleSheet("font-weight: 600; color: #1e3c72;")
        self.txt_short = QTextEdit()
        self.txt_short.setFixedHeight(96)
        self.txt_short.setStyleSheet(
            "QTextEdit { background: #fafafa; color: #1f2937; border: 1px solid #dcdcdc; "
            "border-radius: 6px; padding: 8px; font-size: 13px; }"
            "QTextEdit:focus { border: 1px solid #1e3c72; background: #ffffff; }"
        )
        box.addWidget(lbl)
        box.addWidget(self.txt_short)
        return page

    def _on_type_changed(self):
        q_type = self.cb_type.currentData()
        if q_type == "short_answer":
            self.ans_stack.setCurrentIndex(1)
            return
        self.ans_stack.setCurrentIndex(0)
        is_single = (q_type == "single_choice")
        self.opt_group.setExclusive(is_single)
        self.lbl_choice_hint.setText(
            "Đánh dấu đúng 1 phương án đúng:" if is_single else "Đánh dấu các phương án đúng:"
        )
        if is_single:
            kept = False
            for chk in self.opt_checks:
                if chk.isChecked() and kept:
                    chk.setChecked(False)
                kept = kept or chk.isChecked()

    def _fill_existing(self, q: dict):
        for combo, val in (
            (self.cb_chapter, q["chapter_id"]),
            (self.cb_type, q["question_type"]),
            (self.cb_diff, q["difficulty"]),
        ):
            if (idx := combo.findData(val)) >= 0:
                combo.setCurrentIndex(idx)
        self.txt_content.setPlainText(q.get("content", ""))
        self._image_name = q.get("image_name", "")
        self.lbl_img_name.setText(self._image_name or "Chưa chọn ảnh")
        self._on_type_changed()
        answers = q.get("answers", [])
        if q["question_type"] == "short_answer":
            self.txt_short.setPlainText("\n".join(a["text"] for a in answers))
        else:
            for i, ans in enumerate(answers[:4]):
                self.opt_edits[i].setText(ans.get("text", ""))
                self.opt_checks[i].setChecked(bool(ans.get("is_correct")))

    def _on_save(self):
        content = " ".join(self.txt_content.toPlainText().split())
        if self.cb_chapter.count() == 0 or len(content) < 3:
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng chọn chương và nhập nội dung (>= 3 ký tự).")
            return
        q_type = self.cb_type.currentData()
        if q_type == "short_answer":
            answers = [
                {"is_correct": True, "text": ln.strip()}
                for ln in self.txt_short.toPlainText().splitlines()
                if ln.strip()
            ]
            if not answers:
                QMessageBox.warning(self, "Thiếu đáp án", "Vui lòng nhập ít nhất 1 đáp án đúng.")
                return
        else:
            answers = [
                {"is_correct": c.isChecked(), "text": e.text().strip()}
                for c, e in zip(self.opt_checks, self.opt_edits)
                if e.text().strip()
            ]
            correct = sum(1 for a in answers if a["is_correct"])
            if (
                len(answers) < 2
                or (q_type == "single_choice" and correct != 1)
                or (q_type == "multiple_choice" and correct < 1)
            ):
                QMessageBox.warning(self, "Sai phương án", "Kiểm tra lại số phương án (>= 2) và số đáp án đúng.")
                return
        self.payload = {
            "chapter_id": self.cb_chapter.currentData(),
            "question_type": q_type,
            "difficulty": self.cb_diff.currentData(),
            "content": content,
            "answers": answers,
            "image_path": self._image_path,
            "image_name": self._image_name,
        }
        self.accept()


class QuestionBankPanel(QWidget):
    """Tab Ngân hàng câu hỏi nhúng trong TeacherView (lọc, xem, thêm, sửa, xóa câu hỏi)."""

    def __init__(self, network, parent=None):
        super().__init__(parent)
        self.network, self.worker, self.chapters, self.questions = network, None, [], []
        self._reload_after_request = False
        self._pending_edit_args = None
        self.closing = False
        self.setObjectName("questionBankPanel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(PANEL_SCOPED_STYLE)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        # Bước 1: Thanh tiêu đề + mô tả ngắn + nút Thêm câu hỏi
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("NGÂN HÀNG CÂU HỎI")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1e3c72;")
        subtitle = QLabel("Quản lý câu hỏi theo môn học, dạng bài và 4 mức độ khó.")
        subtitle.setStyleSheet("font-size: 13px; color: #64748b;")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()

        self.btn_add = QPushButton("+ Thêm câu hỏi")
        self.btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_add.setStyleSheet(PRIMARY_BUTTON_STYLE)
        self.btn_add.clicked.connect(self._open_create_dialog)
        header.addWidget(self.btn_add)
        root.addLayout(header)

        # Bước 2: Thẻ bộ lọc 2 hàng thoáng
        filter_card = QFrame()
        filter_card.setObjectName("qbFilterCard")
        fbox = QVBoxLayout(filter_card)
        fbox.setContentsMargins(14, 12, 14, 12)
        fbox.setSpacing(10)

        self.cb_course, self.cb_type, self.cb_diff = CleanComboBox(), CleanComboBox(), CleanComboBox()
        self.cb_course.addItem("Tất cả môn học", 0)
        self.cb_type.addItem("Tất cả dạng", "all")
        self.cb_diff.addItem("Tất cả độ khó", "all")
        for k, v in TYPE_LABELS.items():
            self.cb_type.addItem(v, k)
        for k, (v, _, _) in DIFF_META.items():
            self.cb_diff.addItem(v, k)
        for cb in (self.cb_course, self.cb_type, self.cb_diff):
            cb.setCursor(Qt.CursorShape.PointingHandCursor)

        frow1 = QHBoxLayout()
        frow1.setSpacing(12)
        for label_text, widget, stretch in (
            ("Môn học", self.cb_course, 2),
            ("Dạng câu hỏi", self.cb_type, 2),
            ("Độ khó", self.cb_diff, 1),
        ):
            col = QVBoxLayout()
            col.setSpacing(4)
            lbl = QLabel(label_text)
            lbl.setObjectName("qbFieldLabel")
            col.addWidget(lbl)
            col.addWidget(widget)
            frow1.addLayout(col, stretch)
        fbox.addLayout(frow1)

        frow2 = QHBoxLayout()
        frow2.setSpacing(10)
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Tìm theo nội dung câu hỏi...")
        self.txt_search.returnPressed.connect(self.reload_questions)
        self.btn_filter = QPushButton("Lọc / Làm mới")
        self.btn_filter.setObjectName("qbFilterBtn")
        self.btn_filter.setMinimumWidth(124)
        self.btn_filter.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_filter.clicked.connect(self.reload_questions)
        self.btn_reset = QPushButton("Đặt lại")
        self.btn_reset.setObjectName("qbResetBtn")
        self.btn_reset.setMinimumWidth(86)
        self.btn_reset.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset.clicked.connect(self._reset_filters)
        frow2.addWidget(self.txt_search, 1)
        frow2.addWidget(self.btn_filter)
        frow2.addWidget(self.btn_reset)
        fbox.addLayout(frow2)

        root.addWidget(filter_card)

        status_row = QHBoxLayout()
        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet("color: #64748b; font-size: 13px;")
        lbl_tip = QLabel("Mẹo: Nhấp đúp vào câu hỏi để xem đầy đủ nội dung và đáp án.")
        lbl_tip.setStyleSheet("color: #64748b; font-size: 12px;")
        status_row.addWidget(self.lbl_status)
        status_row.addStretch()
        status_row.addWidget(lbl_tip)
        root.addLayout(status_row)

        # Bước 3: Thẻ bảng câu hỏi
        table_card = QFrame()
        table_card.setObjectName("qbTableCard")
        table_lay = QVBoxLayout(table_card)
        table_lay.setContentsMargins(10, 10, 10, 10)

        self.table = QTableWidget(0, 7)
        self.table.setObjectName("qbTable")
        self.table.setHorizontalHeaderLabels(
            ["ID", "Môn / Chương", "Nội dung câu hỏi", "Dạng", "Độ khó", "Tác giả", "Thao tác"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(56)
        self.table.setWordWrap(True)
        self.table.setShowGrid(False)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.cellDoubleClicked.connect(self._on_row_double_clicked)

        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 42)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(1, 162)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(3, 126)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(4, 118)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(5, 126)
        hdr.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(6, 130)

        table_lay.addWidget(self.table)
        root.addWidget(table_card, 1)

    def activate(self):
        if self.network is None:
            return
        if not self.chapters:
            self._run_worker(self.network.list_my_chapters, callback=self._on_chapters_loaded)
        else:
            self.reload_questions()

    def deactivate(self):
        pass

    def _reset_filters(self):
        self.cb_course.setCurrentIndex(0)
        self.cb_type.setCurrentIndex(0)
        self.cb_diff.setCurrentIndex(0)
        self.txt_search.clear()
        self.reload_questions()

    def reload_questions(self):
        if self.network is None or self.closing:
            return
        self.lbl_status.setStyleSheet("color: #64748b; font-size: 13px;")
        self.lbl_status.setText("Đang tải danh sách câu hỏi...")
        self._run_worker(
            self.network.list_questions,
            self.cb_course.currentData() or 0,
            self.cb_type.currentData() or "all",
            self.cb_diff.currentData() or "all",
            self.txt_search.text().strip(),
            callback=self._on_questions_loaded,
        )

    def _save_with_optional_image(self, is_update: bool, qid: int, p: dict):
        img_name = p.get("image_name", "")
        img_path = p.get("image_path", "")
        if img_path:
            up = self.network.upload_image(img_path)
            if not up.get("success"):
                return up
            img_name = up["image_name"]

        if is_update:
            return self.network.update_question(
                qid, p["chapter_id"], p["question_type"], p["difficulty"],
                p["content"], p["answers"], img_name
            )
        return self.network.create_question(
            p["chapter_id"], p["question_type"], p["difficulty"],
            p["content"], p["answers"], img_name
        )

    def _run_worker(self, fn, *args, callback):
        if self.worker is not None:
            return
        self.btn_add.setEnabled(False)
        self.btn_filter.setEnabled(False)
        self.btn_reset.setEnabled(False)
        self.worker = QuestionBankWorker(fn, *args, parent=self)
        self.worker.completed.connect(callback)
        self.worker.finished.connect(self._cleanup_worker)
        self.worker.start()

    def _cleanup_worker(self):
        if self.worker is not None:
            self.worker.deleteLater()
            self.worker = None
        self.btn_add.setEnabled(True)
        self.btn_filter.setEnabled(True)
        self.btn_reset.setEnabled(True)
        if self._pending_edit_args is not None and not self.closing:
            qid, payload = self._pending_edit_args
            self._pending_edit_args = None
            self._run_worker(
                self._save_with_optional_image, True, qid, payload,
                callback=self._on_mutation_done
            )
            return
        reload_needed = self._reload_after_request
        self._reload_after_request = False
        if reload_needed and not self.closing:
            self.reload_questions()

    def _on_chapters_loaded(self, res: dict):
        if not res.get("success"):
            self.lbl_status.setText(res.get("message", "Không tải được danh sách môn học."))
            return
        self.chapters = res.get("chapters", [])
        self.cb_course.blockSignals(True)
        self.cb_course.clear()
        self.cb_course.addItem("Tất cả môn học", 0)
        seen = set()
        for ch in self.chapters:
            if ch["course_id"] not in seen:
                seen.add(ch["course_id"])
                self.cb_course.addItem(ch["course_name"], ch["course_id"])
        self.cb_course.blockSignals(False)
        self._reload_after_request = True

    def _on_questions_loaded(self, res: dict):
        if not res.get("success"):
            self.lbl_status.setStyleSheet("color: #b91c1c; font-size: 13px;")
            self.lbl_status.setText(res.get("message", "Không tải được câu hỏi."))
            return
        self.questions = res.get("questions", [])
        self.lbl_status.setStyleSheet("color: #166534; font-size: 13px; font-weight: 600;")
        self.lbl_status.setText(f"Tìm thấy {len(self.questions)} câu hỏi.")
        self._render_table()

    def _render_table(self):
        self.table.setRowCount(0)
        self.table.setRowCount(len(self.questions))
        for row, q in enumerate(self.questions):
            id_item = QTableWidgetItem(str(q["question_id"]))
            id_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 0, id_item)

            course_ch = f"{q['course_name']}\n{q['chapter_title']}"
            ch_item = QTableWidgetItem(course_ch)
            ch_item.setToolTip(f"{q['course_name']} — {q['chapter_title']}")
            self.table.setItem(row, 1, ch_item)

            content_item = QTableWidgetItem(q["content"])
            content_item.setToolTip(q["content"])
            self.table.setItem(row, 2, content_item)

            type_text = TYPE_LABELS.get(q["question_type"], q["question_type"])
            type_item = QTableWidgetItem(type_text)
            type_item.setToolTip(type_text)
            self.table.setItem(row, 3, type_item)

            author_item = QTableWidgetItem(q["author_name"])
            author_item.setToolTip(q["author_name"])
            self.table.setItem(row, 5, author_item)

            d_txt, fg, bg = DIFF_META.get(q["difficulty"], (q["difficulty"], "#334155", "#f1f5f9"))
            badge = QLabel(d_txt)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setMinimumWidth(94)
            badge.setStyleSheet(
                f"background: {bg}; color: {fg}; font-weight: 600; font-size: 12px; "
                "border-radius: 10px; padding: 4px 10px;"
            )
            bwrap = QWidget()
            bl = QHBoxLayout(bwrap)
            bl.setContentsMargins(4, 4, 4, 4)
            bl.addWidget(badge, alignment=Qt.AlignmentFlag.AlignCenter)
            self.table.setCellWidget(row, 4, bwrap)

            awrap = QWidget()
            al = QHBoxLayout(awrap)
            al.setContentsMargins(6, 6, 6, 6)
            al.setSpacing(6)
            btn_e = QPushButton("Sửa")
            btn_d = QPushButton("Xóa")
            btn_e.setObjectName("qbEditBtn")
            btn_d.setObjectName("qbDeleteBtn")
            btn_e.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_d.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_e.setEnabled(q["is_owner"])
            btn_d.setEnabled(q["is_owner"])
            if not q["is_owner"]:
                tip = "Chỉ tác giả tạo câu hỏi mới được chỉnh sửa hoặc xóa"
                btn_e.setToolTip(tip)
                btn_d.setToolTip(tip)
            btn_e.clicked.connect(
                lambda _=False, qid=q["question_id"]: self._run_worker(
                    self.network.get_question, qid, callback=self._on_detail_for_edit
                )
            )
            btn_d.clicked.connect(lambda _=False, qid=q["question_id"]: self._confirm_delete(qid))
            al.addWidget(btn_e)
            al.addWidget(btn_d)
            self.table.setCellWidget(row, 6, awrap)

        self.table.resizeRowsToContents()
        for row in range(len(self.questions)):
            if self.table.rowHeight(row) < 56:
                self.table.setRowHeight(row, 56)

    def _on_row_double_clicked(self, row: int, _col: int):
        if not 0 <= row < len(self.questions) or self.network is None:
            return
        qid = self.questions[row]["question_id"]
        self._run_worker(self.network.get_question, qid, callback=self._on_detail_for_preview)

    def _on_detail_for_preview(self, res: dict):
        if not res.get("success"):
            QMessageBox.warning(self, "Lỗi", res.get("message", "Không tải được chi tiết câu hỏi."))
            return
        q = res["question"]
        dlg = QuestionDetailDialog(q, parent=self)
        dlg.exec()
        if dlg.edit_requested:
            self._open_edit_dialog(q)

    def _open_create_dialog(self):
        if not self.chapters:
            QMessageBox.information(self, "Thông báo", "Chưa có chương học để thêm câu hỏi.")
            return
        dlg = QuestionEditorDialog(self.chapters, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._run_worker(
                self._save_with_optional_image, False, 0, dlg.payload,
                callback=self._on_mutation_done,
            )

    def _on_detail_for_edit(self, res: dict):
        if not res.get("success"):
            QMessageBox.warning(self, "Lỗi", res.get("message", "Không tải được chi tiết câu hỏi."))
            return
        self._open_edit_dialog(res["question"])

    def _open_edit_dialog(self, q: dict):
        dlg = QuestionEditorDialog(self.chapters, question=q, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            if self.worker is not None:
                self._pending_edit_args = (q["question_id"], dlg.payload)
            else:
                self._run_worker(
                    self._save_with_optional_image, True, q["question_id"], dlg.payload,
                    callback=self._on_mutation_done,
                )

    def _confirm_delete(self, qid: int):
        if QMessageBox.question(
            self, "Xác nhận xóa", f"Bạn có chắc muốn xóa câu hỏi #{qid}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        ) == QMessageBox.StandardButton.Yes:
            self._run_worker(self.network.delete_question, qid, callback=self._on_mutation_done)

    def _on_mutation_done(self, res: dict):
        if not res.get("success"):
            QMessageBox.warning(self, "Không thành công", res.get("message", "Thao tác thất bại."))
            return
        self.lbl_status.setStyleSheet("color: #166534; font-size: 13px; font-weight: 600;")
        self.lbl_status.setText(res.get("message", "Thao tác thành công."))
        self._reload_after_request = True

    def wait_for_request(self):
        self.closing = True
        if self.worker is not None:
            self.worker.wait()