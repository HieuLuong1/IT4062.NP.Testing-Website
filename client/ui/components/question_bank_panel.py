"""Giao diện Quản lý Ngân hàng câu hỏi & Cấu trúc Môn/Chương dành cho Giảng viên.

Luồng phối hợp UI <-> Network:
    TeacherView (chọn tab Ngân hàng câu hỏi) -> QuestionBankPanel.activate()
      -> tải song song Danh sách Môn (LIST_COURSES) & Danh sách Chương (LIST_MY_CHAPTERS)
      -> chọn thẻ Môn học (ô vuông) -> chọn pill Chương -> lọc & thêm/sửa/xóa câu hỏi.
"""
import os
from PyQt6.QtCore import Qt, QRect, QSize, QPoint
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLayout, QFrame, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QDialog, QTextEdit, QCheckBox, QButtonGroup, QStackedWidget, QMessageBox,
    QScrollArea, QFileDialog, QInputDialog, QSizePolicy
)
from ui.theme import PRIMARY_BUTTON_STYLE, apply_theme
from ui.components.clean_controls import CleanComboBox, install_auto_row_height, fit_table_rows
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
QFrame#qbCard, QFrame#qbFilterCard, QFrame#qbTableCard {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
}
QFrame#qbCourseCard {
    background-color: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
}
QFrame#qbCourseCard:hover {
    background-color: #eff6ff;
    border-color: #93c5fd;
}
QFrame#qbCourseCardActive {
    background-color: #eff6ff;
    border: 2px solid #1e3c72;
    border-radius: 10px;
}
QLabel#qbFieldLabel {
    color: #475569;
    font-size: 12px;
    font-weight: 600;
}
QLabel#qbSectionLabel {
    color: #1e3c72;
    font-size: 14px;
    font-weight: 700;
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
QPushButton#qbSecondaryBtn {
    background-color: #ffffff;
    color: #1e3c72;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 8px 14px;
    min-height: 20px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#qbSecondaryBtn:hover {
    background-color: #eff6ff;
    border-color: #93c5fd;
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
QPushButton#qbChapPillActive {
    background-color: #1e3c72;
    color: #ffffff;
    border: 1px solid #1e3c72;
    border-radius: 14px;
    padding: 4px 12px;
    min-height: 20px;
    max-height: 28px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#qbChapPillIdle {
    background-color: #f1f5f9;
    color: #334155;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    padding: 4px 12px;
    min-height: 20px;
    max-height: 28px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#qbChapPillIdle:hover {
    background-color: #e2e8f0;
    color: #1e3c72;
}
QPushButton#qbMiniAssignBtn {
    background-color: #ecfdf5;
    color: #15803d;
    border: 1px solid #bbf7d0;
    border-radius: 5px;
    padding: 2px 8px;
    min-height: 18px;
    max-height: 24px;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#qbMiniAssignBtn:hover {
    background-color: #dcfce7;
}
QPushButton#qbMiniDropBtn {
    background-color: transparent;
    color: #64748b;
    border: none;
    padding: 2px 6px;
    min-height: 18px;
    max-height: 22px;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#qbMiniDropBtn:hover {
    color: #b91c1c;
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


class FlowLayout(QLayout):
    """Layout tự động xuống dòng cho các thẻ/pill Chương khi hẹp ngang."""

    def __init__(self, parent=None, margin: int = 0, spacing: int = 6):
        super().__init__(parent)
        self._items = []
        self._spacing = spacing
        self.setContentsMargins(margin, margin, margin, margin)

    def addItem(self, item):
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect: QRect):
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        eff = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_h = eff.x(), eff.y(), 0
        for item in self._items:
            hint = item.sizeHint()
            next_x = x + hint.width() + self._spacing
            if line_h > 0 and next_x - self._spacing > eff.right():
                x = eff.x()
                y += line_h + self._spacing
                next_x = x + hint.width() + self._spacing
                line_h = 0
            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x = next_x
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y() + m.bottom()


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
        meta.setStyleSheet(
            "color: #64748b; font-size: 13px; background: #ffffff; padding: 10px 12px; "
            "border: 1px solid #e2e8f0; border-radius: 8px;"
        )
        root.addWidget(meta)

        lbl_q = QLabel("Nội dung câu hỏi:")
        lbl_q.setStyleSheet("font-weight: 600; color: #1e3c72;")
        root.addWidget(lbl_q)

        q_box = QLabel(question.get("content", ""))
        q_box.setTextFormat(Qt.TextFormat.PlainText)
        q_box.setWordWrap(True)
        q_box.setStyleSheet(
            "background: #ffffff; color: #1f2937; font-size: 14px; padding: 12px; "
            "border: 1px solid #e2e8f0; border-radius: 8px;"
        )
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
                lbl.setStyleSheet(
                    "background: #dcfce7; color: #166534; font-weight: 600; "
                    "padding: 8px 12px; border: 1px solid #bbf7d0; border-radius: 8px;"
                )
            else:
                lbl.setStyleSheet(
                    "background: #ffffff; color: #334155; padding: 8px 12px; "
                    "border: 1px solid #e2e8f0; border-radius: 8px;"
                )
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

    def __init__(self, chapters: list[dict], question: dict = None, default_chapter_id: int = 0, parent=None):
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

        lbl_chap = QLabel("Môn học / Chương")
        lbl_chap.setObjectName("qbFieldLabel")
        layout.addWidget(lbl_chap)
        self.cb_chapter = CleanComboBox()
        for ch in chapters:
            self.cb_chapter.addItem(f"{ch['course_name']} — {ch['chapter_title']}", ch["chapter_id"])
        if default_chapter_id and (idx := self.cb_chapter.findData(default_chapter_id)) >= 0:
            self.cb_chapter.setCurrentIndex(idx)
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
    """Tab Ngân hàng câu hỏi nhúng trong TeacherView: chọn Môn (thẻ), chọn Chương (pill) và quản lý câu hỏi."""

    def __init__(self, network, parent=None):
        super().__init__(parent)
        self.network = network
        self.worker = None
        self.courses = []
        self.chapters = []
        self.questions = []
        self.selected_course_id = 0
        self.selected_chapter_id = 0
        self._pending_calls = []
        self.closing = False
        self._cards_expanded = True

        self.setObjectName("questionBankPanel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(PANEL_SCOPED_STYLE)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)

        # Bước 1: Thanh tiêu đề + nút Tạo môn mới / Thêm câu hỏi
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("NGÂN HÀNG CÂU HỎI")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1e3c72;")
        subtitle = QLabel("Chọn thẻ môn học và chương bên dưới để xem, lọc hoặc thêm câu hỏi mới.")
        subtitle.setStyleSheet("font-size: 13px; color: #64748b;")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()

        self.btn_new_course = QPushButton("+ Môn mới")
        self.btn_new_course.setObjectName("qbSecondaryBtn")
        self.btn_new_course.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_new_course.clicked.connect(self._create_course_dialog)
        header.addWidget(self.btn_new_course)

        self.btn_new_chapter = QPushButton("+ Chương mới")
        self.btn_new_chapter.setObjectName("qbSecondaryBtn")
        self.btn_new_chapter.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_new_chapter.clicked.connect(self._create_chapter_dialog)
        header.addWidget(self.btn_new_chapter)

        self.btn_add = QPushButton("+ Thêm câu hỏi")
        self.btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_add.setStyleSheet(PRIMARY_BUTTON_STYLE)
        self.btn_add.clicked.connect(self._open_create_dialog)
        header.addWidget(self.btn_add)
        root.addLayout(header)

        # Bước 2: Thẻ Môn học (ô vuông) & Thanh Chương (pill) theo thiết kế trực quan
        self.hierarchy_card = QFrame()
        self.hierarchy_card.setObjectName("qbCard")
        hbox = QVBoxLayout(self.hierarchy_card)
        hbox.setContentsMargins(14, 10, 14, 10)
        hbox.setSpacing(8)

        htop = QHBoxLayout()
        lbl_m = QLabel("Môn học (chọn để lọc hoặc nhận phụ trách)")
        lbl_m.setObjectName("qbSectionLabel")
        htop.addWidget(lbl_m)
        htop.addStretch()
        self.btn_toggle_cards = QPushButton("Thu gọn")
        self.btn_toggle_cards.setObjectName("qbMiniDropBtn")
        self.btn_toggle_cards.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_cards.clicked.connect(self._toggle_course_cards)
        htop.addWidget(self.btn_toggle_cards)
        hbox.addLayout(htop)

        self.courses_wrap = QWidget()
        self.courses_grid = QGridLayout(self.courses_wrap)
        self.courses_grid.setContentsMargins(0, 0, 0, 0)
        self.courses_grid.setSpacing(8)
        hbox.addWidget(self.courses_wrap)

        self.chapters_bar = QWidget()
        self.chapters_lay = FlowLayout(self.chapters_bar, margin=0, spacing=6)
        self.chapters_bar.setContentsMargins(0, 2, 0, 0)
        self.chapters_bar.setVisible(False)
        hbox.addWidget(self.chapters_bar)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        body = QWidget()
        body.setObjectName("qbScrollBody")
        body.setStyleSheet("QWidget#qbScrollBody { background: transparent; }")
        body_lay = QVBoxLayout(body)
        body_lay.setContentsMargins(0, 0, 4, 0)
        body_lay.setSpacing(8)
        body_lay.addWidget(self.hierarchy_card)

        # Bước 3: Thanh lọc gọn trên 1 hàng (vì Môn & Chương đã có thẻ ở trên)
        filter_card = QFrame()
        filter_card.setObjectName("qbFilterCard")
        frow = QHBoxLayout(filter_card)
        frow.setContentsMargins(12, 8, 12, 8)
        frow.setSpacing(10)

        self.cb_type, self.cb_diff = CleanComboBox(), CleanComboBox()
        self.cb_type.addItem("Tất cả dạng bài", "all")
        self.cb_diff.addItem("Tất cả độ khó", "all")
        for k, v in TYPE_LABELS.items():
            self.cb_type.addItem(v, k)
        for k, (v, _, _) in DIFF_META.items():
            self.cb_diff.addItem(v, k)
        self.cb_type.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cb_diff.setCursor(Qt.CursorShape.PointingHandCursor)

        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Tìm theo nội dung câu hỏi...")
        self.txt_search.returnPressed.connect(self.reload_questions)

        self.btn_filter = QPushButton("Lọc / Làm mới")
        self.btn_filter.setObjectName("qbFilterBtn")
        self.btn_filter.setMinimumWidth(118)
        self.btn_filter.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_filter.clicked.connect(self.reload_questions)

        self.btn_reset = QPushButton("Đặt lại")
        self.btn_reset.setObjectName("qbResetBtn")
        self.btn_reset.setMinimumWidth(82)
        self.btn_reset.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset.clicked.connect(self._reset_filters)

        frow.addWidget(self.cb_type, 2)
        frow.addWidget(self.cb_diff, 1)
        frow.addWidget(self.txt_search, 3)
        frow.addWidget(self.btn_filter)
        frow.addWidget(self.btn_reset)
        body_lay.addWidget(filter_card)

        status_row = QHBoxLayout()
        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet("color: #64748b; font-size: 13px;")
        lbl_tip = QLabel("Mẹo: Nhấp đúp vào câu hỏi để xem đầy đủ nội dung và đáp án.")
        lbl_tip.setStyleSheet("color: #64748b; font-size: 12px;")
        status_row.addWidget(self.lbl_status)
        status_row.addStretch()
        status_row.addWidget(lbl_tip)
        body_lay.addLayout(status_row)

        # Bước 4: Bảng câu hỏi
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
        self.table.verticalHeader().setDefaultSectionSize(62)
        self.table.setMinimumHeight(260)
        install_auto_row_height(self.table, min_row_height=62, min_table_height=260, max_table_height=520)
        self.table.setShowGrid(False)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.cellDoubleClicked.connect(self._on_row_double_clicked)

        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 40)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(1, 175)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(3, 112)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(4, 114)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(5, 122)
        hdr.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(6, 132)

        table_lay.addWidget(self.table)
        body_lay.addWidget(table_card, 1)
        scroll.setWidget(body)
        root.addWidget(scroll, 1)

    def _toggle_course_cards(self):
        self._cards_expanded = not self._cards_expanded
        self.courses_wrap.setVisible(self._cards_expanded)
        self.chapters_bar.setVisible(self._cards_expanded and self.selected_course_id > 0)
        self.btn_toggle_cards.setText("Thu gọn" if self._cards_expanded else "Mở rộng thẻ môn")

    def activate(self):
        """Được TeacherView gọi khi tab mở lên: nạp môn, chương rồi tải câu hỏi."""
        if self.network is None or self.closing:
            return
        self._enqueue(self.network.list_courses, (), self._on_courses_loaded)
        self._enqueue(self.network.list_my_chapters, (), self._on_chapters_loaded)
        self._enqueue_reload()

    def deactivate(self):
        pass

    def _reset_filters(self):
        self.selected_course_id = 0
        self.selected_chapter_id = 0
        self.cb_type.setCurrentIndex(0)
        self.cb_diff.setCurrentIndex(0)
        self.txt_search.clear()
        self._render_course_cards()
        self._render_chapter_pills()
        self.reload_questions()

    def _enqueue(self, fn, args, callback):
        if self.network is None or self.closing:
            return
        if self.worker is not None:
            self._pending_calls.append((fn, args, callback))
            return
        self._run_worker(fn, *args, callback=callback)

    def _enqueue_reload(self):
        self._enqueue(
            self.network.list_questions,
            (self.selected_course_id, self.cb_type.currentData() or "all",
             self.cb_diff.currentData() or "all", self.txt_search.text().strip()),
            self._on_questions_loaded,
        )

    def reload_questions(self):
        """Gửi lệnh LIST_QUESTIONS theo thẻ môn đang chọn và bộ lọc hiện tại."""
        if self.network is None or self.closing:
            return
        self.lbl_status.setStyleSheet("color: #64748b; font-size: 13px;")
        self.lbl_status.setText("Đang tải danh sách câu hỏi...")
        self._enqueue_reload()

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
        if self.worker is not None or self.closing:
            return
        for btn in (self.btn_add, self.btn_filter, self.btn_reset, self.btn_new_course, self.btn_new_chapter):
            btn.setEnabled(False)
        self.worker = QuestionBankWorker(fn, *args, parent=self)
        self.worker.completed.connect(callback)
        self.worker.finished.connect(self._cleanup_worker)
        self.worker.start()

    def _cleanup_worker(self):
        if self.worker is not None:
            self.worker.deleteLater()
            self.worker = None
        for btn in (self.btn_add, self.btn_filter, self.btn_reset, self.btn_new_course, self.btn_new_chapter):
            btn.setEnabled(True)
        if not self.closing and self._pending_calls:
            fn, args, cb = self._pending_calls.pop(0)
            self._run_worker(fn, *args, callback=cb)

    def _on_courses_loaded(self, res: dict):
        if not res.get("success"):
            return
        self.courses = res.get("courses", [])
        if self.selected_course_id and not any(
            c["course_id"] == self.selected_course_id and c["is_assigned"] for c in self.courses
        ):
            self.selected_course_id = 0
            self.selected_chapter_id = 0
        self._render_course_cards()

    def _on_chapters_loaded(self, res: dict):
        if not res.get("success"):
            self.lbl_status.setText(res.get("message", "Không tải được danh sách môn học."))
            return
        self.chapters = res.get("chapters", [])
        self._render_chapter_pills()

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    def _render_course_cards(self):
        """Vẽ dãy thẻ ô vuông cho Tất cả môn và từng Môn học trong hệ thống."""
        self._clear_layout(self.courses_grid)
        cols = 4
        cards_data = [{"course_id": 0, "course_name": "Tất cả môn phụ trách",
                       "is_assigned": True,
                       "chapter_count": len(self.chapters),
                       "question_count": sum(c["question_count"] for c in self.courses if c["is_assigned"])}]
        cards_data.extend(self.courses)

        for idx, c in enumerate(cards_data):
            cid = c["course_id"]
            is_active = (cid == self.selected_course_id)
            card = QFrame()
            card.setObjectName("qbCourseCardActive" if is_active else "qbCourseCard")
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            card.setMinimumWidth(0)
            card.setMinimumHeight(58)
            clay = QVBoxLayout(card)
            clay.setContentsMargins(9, 7, 9, 7)
            clay.setSpacing(2)

            top = QHBoxLayout()
            top.setSpacing(4)
            lbl_name = QLabel(c["course_name"])
            lbl_name.setWordWrap(True)
            lbl_name.setStyleSheet(
                f"font-size: 13px; font-weight: 700; color: {'#1e3c72' if c['is_assigned'] else '#64748b'};"
            )
            top.addWidget(lbl_name, 1)

            if cid > 0 and c["is_assigned"]:
                btn_drop = QPushButton("×")
                btn_drop.setObjectName("qbMiniDropBtn")
                btn_drop.setToolTip("Bỏ phụ trách môn này")
                btn_drop.clicked.connect(lambda _=False, target=cid: self._toggle_course(target, False))
                top.addWidget(btn_drop, 0, Qt.AlignmentFlag.AlignTop)
            clay.addLayout(top)

            bot = QHBoxLayout()
            bot.setSpacing(6)
            lbl_meta = QLabel(f"{c['chapter_count']} chương • {c['question_count']} câu")
            lbl_meta.setStyleSheet("font-size: 11px; color: #64748b;")
            bot.addWidget(lbl_meta, 1)
            if cid > 0 and not c["is_assigned"]:
                btn_take = QPushButton("+ Nhận dạy")
                btn_take.setObjectName("qbMiniAssignBtn")
                btn_take.setCursor(Qt.CursorShape.PointingHandCursor)
                btn_take.clicked.connect(lambda _=False, target=cid: self._toggle_course(target, True))
                bot.addWidget(btn_take)
            clay.addLayout(bot)

            if c["is_assigned"]:
                card.mousePressEvent = lambda event, target=cid: (
                    self._select_course(target) if event.button() == Qt.MouseButton.LeftButton else None
                )
            self.courses_grid.addWidget(card, idx // cols, idx % cols)

    def _render_chapter_pills(self):
        """Vẽ dãy pill chọn Chương khi đã chọn một Môn học cụ thể."""
        self._clear_layout(self.chapters_lay)
        if not self._cards_expanded or self.selected_course_id <= 0:
            self.chapters_bar.setVisible(False)
            return
        self.chapters_bar.setVisible(True)

        lbl = QLabel("Chương:")
        lbl.setObjectName("qbFieldLabel")
        self.chapters_lay.addWidget(lbl)

        course_chaps = [ch for ch in self.chapters if ch["course_id"] == self.selected_course_id]
        items = [{"chapter_id": 0, "chapter_title": f"Tất cả ({len(course_chaps)} chương)"}] + course_chaps
        for ch in items:
            chid = ch["chapter_id"]
            btn = QPushButton(ch["chapter_title"].replace("&", "&&"))
            btn.setObjectName("qbChapPillActive" if chid == self.selected_chapter_id else "qbChapPillIdle")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, target=chid: self._select_chapter(target))
            self.chapters_lay.addWidget(btn)

    def _select_course(self, course_id: int):
        self.selected_course_id = course_id
        self.selected_chapter_id = 0
        self._render_course_cards()
        self._render_chapter_pills()
        self.reload_questions()

    def _select_chapter(self, chapter_id: int):
        self.selected_chapter_id = chapter_id
        self._render_chapter_pills()
        self._render_table()

    def _toggle_course(self, course_id: int, assign: bool):
        self._enqueue(self.network.toggle_teacher_course, (course_id, assign), self._on_structure_changed)

    def _create_course_dialog(self):
        if self.network is None:
            return
        name, ok = QInputDialog.getText(self, "Tạo môn học mới", "Tên môn học (VD: IT4409 - Công nghệ Web):")
        if ok and name.strip():
            self._enqueue(self.network.create_course, (name.strip(),), self._on_structure_changed)

    def _create_chapter_dialog(self):
        if self.network is None:
            return
        assigned = [c for c in self.courses if c["is_assigned"]]
        if not assigned:
            QMessageBox.information(self, "Chưa có môn phụ trách", "Hãy tạo mới hoặc bấm '+ Nhận dạy' ở một thẻ môn học trước.")
            return
        target_cid = self.selected_course_id
        if target_cid <= 0:
            items = [f"{c['course_id']} - {c['course_name']}" for c in assigned]
            choice, ok = QInputDialog.getItem(self, "Chọn môn học", "Thêm chương vào môn:", items, 0, False)
            if not ok:
                return
            target_cid = int(choice.split(" - ", 1)[0])
        title, ok = QInputDialog.getText(self, "Thêm chương mới", "Tên chương học (VD: Chương 1: Giới thiệu):")
        if ok and title.strip():
            self._enqueue(self.network.create_chapter, (target_cid, title.strip()), self._on_structure_changed)

    def _on_structure_changed(self, res: dict):
        if not res.get("success"):
            QMessageBox.warning(self, "Không thành công", res.get("message", "Thao tác thất bại."))
            return
        self.lbl_status.setStyleSheet("color: #166534; font-size: 13px; font-weight: 600;")
        self.lbl_status.setText(res.get("message", "Đã cập nhật môn/chương."))
        if "course_id" in res and res.get("assigned", True):
            self.selected_course_id = res["course_id"]
            self.selected_chapter_id = 0
        self.activate()

    def _on_questions_loaded(self, res: dict):
        if not res.get("success"):
            self.lbl_status.setStyleSheet("color: #b91c1c; font-size: 13px;")
            self.lbl_status.setText(res.get("message", "Không tải được câu hỏi."))
            return
        self.questions = res.get("questions", [])
        self._render_table()

    def _visible_questions(self) -> list[dict]:
        if self.selected_chapter_id <= 0:
            return self.questions
        target_title = next(
            (ch["chapter_title"] for ch in self.chapters if ch["chapter_id"] == self.selected_chapter_id),
            None,
        )
        if not target_title:
            return self.questions
        return [q for q in self.questions if q["chapter_title"] == target_title]

    def _render_table(self):
        rows = self._visible_questions()
        self.lbl_status.setStyleSheet("color: #166534; font-size: 13px; font-weight: 600;")
        self.lbl_status.setText(f"Tìm thấy {len(rows)} câu hỏi.")
        self.table.setRowCount(0)
        self.table.setRowCount(len(rows))
        for row, q in enumerate(rows):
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
                lambda _=False, qid=q["question_id"]: self._enqueue(
                    self.network.get_question, (qid,), self._on_detail_for_edit
                )
            )
            btn_d.clicked.connect(lambda _=False, qid=q["question_id"]: self._confirm_delete(qid))
            al.addWidget(btn_e)
            al.addWidget(btn_d)
            self.table.setCellWidget(row, 6, awrap)

        fit_table_rows(self.table)

    def _on_row_double_clicked(self, row: int, _col: int):
        rows = self._visible_questions()
        if not 0 <= row < len(rows) or self.network is None:
            return
        qid = rows[row]["question_id"]
        self._enqueue(self.network.get_question, (qid,), self._on_detail_for_preview)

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
            QMessageBox.information(
                self, "Chưa có chương học",
                "Hãy tạo môn học hoặc bấm '+ Chương mới' để thêm chương trước khi tạo câu hỏi."
            )
            return
        default_ch = self.selected_chapter_id
        if not default_ch and self.selected_course_id > 0:
            match = next((ch["chapter_id"] for ch in self.chapters if ch["course_id"] == self.selected_course_id), 0)
            default_ch = match
        dlg = QuestionEditorDialog(self.chapters, default_chapter_id=default_ch, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._enqueue(
                self._save_with_optional_image,
                (False, 0, dlg.payload),
                self._on_mutation_done,
            )

    def _on_detail_for_edit(self, res: dict):
        if not res.get("success"):
            QMessageBox.warning(self, "Lỗi", res.get("message", "Không tải được chi tiết câu hỏi."))
            return
        self._open_edit_dialog(res["question"])

    def _open_edit_dialog(self, q: dict):
        dlg = QuestionEditorDialog(self.chapters, question=q, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._enqueue(
                self._save_with_optional_image,
                (True, q["question_id"], dlg.payload),
                self._on_mutation_done,
            )

    def _confirm_delete(self, qid: int):
        if QMessageBox.question(
            self, "Xác nhận xóa", f"Bạn có chắc muốn xóa câu hỏi #{qid}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        ) == QMessageBox.StandardButton.Yes:
            self._enqueue(self.network.delete_question, (qid,), self._on_mutation_done)

    def _on_mutation_done(self, res: dict):
        if not res.get("success"):
            QMessageBox.warning(self, "Không thành công", res.get("message", "Thao tác thất bại."))
            return
        self.lbl_status.setStyleSheet("color: #166534; font-size: 13px; font-weight: 600;")
        self.lbl_status.setText(res.get("message", "Thao tác thành công."))
        self._enqueue(self.network.list_courses, (), self._on_courses_loaded)
        self._enqueue_reload()

    def wait_for_request(self):
        self.closing = True
        self._pending_calls.clear()
        if self.worker is not None:
            self.worker.wait()