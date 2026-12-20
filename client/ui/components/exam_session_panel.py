"""Giao diện Tạo Đề thi & Mở Ca thi dành cho Giảng viên.

Luồng phối hợp UI <-> Network:
    TeacherView (chọn tab Đề thi & Ca thi) -> ExamSessionPanel.activate()
      -> QuestionBankWorker (luồng phụ dùng chung) -> NetworkClient -> Server C (exam_manager.c)
      -> nhận tín hiệu completed(dict) -> hiển thị danh sách Đề / Ca và thao tác Mở/Đóng ca thi.
"""
from PyQt6.QtCore import Qt, QDateTime
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel, QComboBox, QLineEdit,
    QSpinBox, QDateTimeEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QMessageBox, QStackedWidget
)
from ui.theme import PRIMARY_BUTTON_STYLE
from ui.components.clean_controls import CleanComboBox, CleanDateTimeEdit, CleanSpinBox
from workers.question_worker import QuestionBankWorker

STATUS_BADGE = {
    "draft": ("Bản nháp", "#475569", "#e2e8f0"),
    "published": ("Sẵn sàng", "#166534", "#dcfce7"),
    "scheduled": ("Chờ mở", "#9a3412", "#ffedd5"),
    "running": ("Đang thi", "#166534", "#dcfce7"),
    "completed": ("Đã kết thúc", "#1e3c72", "#dbeafe"),
    "cancelled": ("Đã hủy", "#991b1b", "#fee2e2"),
}

PANEL_SCOPED_STYLE = """
QWidget#examSessionPanel {
    background-color: #f7f9fa;
}
QFrame#esCard, QFrame#esSwitchCard {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 12px;
}
QLabel#esSectionTitle {
    font-size: 16px;
    font-weight: 700;
    color: #1e3c72;
}
QLabel#esFieldLabel {
    color: #475569;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#esPillActive {
    background-color: #1e3c72;
    color: #ffffff;
    border: none;
    border-radius: 6px;
    padding: 8px 16px;
    min-height: 20px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#esPillIdle {
    background-color: #f1f5f9;
    color: #334155;
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    padding: 8px 16px;
    min-height: 20px;
    font-size: 13px;
    font-weight: 600;
}
QPushButton#esPillIdle:hover {
    background-color: #e2e8f0;
    color: #1e3c72;
}
QWidget#examSessionPanel QComboBox,
QWidget#examSessionPanel QDateTimeEdit {
    padding: 8px 30px 8px 12px;
    min-height: 20px;
    font-size: 13px;
}
QWidget#examSessionPanel QComboBox::drop-down,
QWidget#examSessionPanel QDateTimeEdit::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 28px;
    border: none;
    background: transparent;
}
QWidget#examSessionPanel QComboBox::down-arrow,
QWidget#examSessionPanel QDateTimeEdit::down-arrow {
    image: none;
    width: 0px;
    height: 0px;
}
QWidget#examSessionPanel QLineEdit {
    padding: 8px 12px;
    min-height: 20px;
    font-size: 13px;
}
QWidget#examSessionPanel QSpinBox {
    padding: 8px 28px 8px 12px;
    min-height: 20px;
    font-size: 13px;
}
QWidget#examSessionPanel QSpinBox::up-button,
QWidget#examSessionPanel QSpinBox::down-button {
    width: 22px;
    border-left: 1px solid #e2e8f0;
    background-color: #f1f5f9;
}
QWidget#examSessionPanel QSpinBox::up-button:hover,
QWidget#examSessionPanel QSpinBox::down-button:hover {
    background-color: #e2e8f0;
}
QPushButton#esOpenBtn {
    background-color: #1e3c72;
    color: #ffffff;
    border: 1px solid #1e3c72;
    border-radius: 5px;
    padding: 4px 10px;
    min-height: 22px;
    max-height: 28px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#esOpenBtn:hover {
    background-color: #2a5298;
    border-color: #2a5298;
}
QPushButton#esCloseBtn {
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
QPushButton#esCloseBtn:hover {
    background-color: #dbeafe;
}
QPushButton#esCancelBtn {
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
QPushButton#esCancelBtn:hover {
    background-color: #fee2e2;
}
QTableWidget#esTable {
    border: none;
    gridline-color: #f1f5f9;
}
QTableWidget#esTable::item {
    padding: 8px 10px;
    border-bottom: 1px solid #f1f5f9;
}
"""


class ExamSessionPanel(QWidget):
    """Bảng điều khiển giúp Giảng viên tạo Đề thi và mở/đóng Ca thi gắn vào Phòng thi."""

    def __init__(self, network, parent=None):
        """Khởi tạo 2 khu vực rộng rãi theo quy trình 2 bước: (1) Đề thi và (2) Ca thi.

        Args:
            network: Đối tượng NetworkClient đang kết nối tới Server.
            parent:  Widget cha (TeacherView).
        """
        super().__init__(parent)
        self.network = network
        self._workers = []
        self._current_page = 0

        self.setObjectName("examSessionPanel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(PANEL_SCOPED_STYLE)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        # 1. Header đồng bộ với Ngân hàng câu hỏi & AdminView
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("ĐỀ THI & CA THI")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1e3c72;")
        subtitle = QLabel("Bước 1: Tạo đề thi theo môn học   •   Bước 2: Gắn đề vào phòng thi và mở ca thi.")
        subtitle.setStyleSheet("font-size: 13px; color: #64748b;")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()

        self.btn_reload = QPushButton("Làm mới dữ liệu")
        self.btn_reload.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reload.clicked.connect(self.reload_all)
        header.addWidget(self.btn_reload)
        root.addLayout(header)

        # 2. Thanh chuyển nhanh giữa 2 bước (mỗi bước dùng trọn chiều rộng cửa sổ, không bị bóp 5:7)
        switch_card = QFrame()
        switch_card.setObjectName("esSwitchCard")
        switch_lay = QHBoxLayout(switch_card)
        switch_lay.setContentsMargins(12, 10, 14, 10)
        switch_lay.setSpacing(8)

        self.btn_tab_exams = QPushButton("1. Quản lý Đề thi (0)")
        self.btn_tab_sessions = QPushButton("2. Quản lý && Mở Ca thi (0)")
        for idx, btn in enumerate((self.btn_tab_exams, self.btn_tab_sessions)):
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=idx: self._switch_page(i))
            switch_lay.addWidget(btn)

        switch_lay.addStretch()
        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet("font-size: 13px; color: #64748b;")
        switch_lay.addWidget(self.lbl_status)
        root.addWidget(switch_card)

        # 3. Stack 2 trang rộng rãi
        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_exams_page())
        self.pages.addWidget(self._build_sessions_page())
        root.addWidget(self.pages, 1)

        self._switch_page(0)

    def _switch_page(self, index: int):
        """Chuyển qua lại giữa trang Đề thi (0) và trang Ca thi (1), cập nhật style nút active."""
        self._current_page = index
        self.pages.setCurrentIndex(index)
        self.btn_tab_exams.setObjectName("esPillActive" if index == 0 else "esPillIdle")
        self.btn_tab_sessions.setObjectName("esPillActive" if index == 1 else "esPillIdle")
        self.setStyleSheet(PANEL_SCOPED_STYLE)

    @staticmethod
    def _make_card(title_text: str) -> tuple[QFrame, QVBoxLayout]:
        """Dựng thẻ trắng chuẩn có viền mảnh và tiêu đề rõ ràng."""
        card = QFrame()
        card.setObjectName("esCard")
        box = QVBoxLayout(card)
        box.setContentsMargins(16, 12, 16, 12)
        box.setSpacing(8)
        lbl = QLabel(title_text)
        lbl.setObjectName("esSectionTitle")
        box.addWidget(lbl)
        return card, box

    @staticmethod
    def _labeled_field(label_text: str, widget: QWidget) -> QVBoxLayout:
        """Gắn nhãn phía trên từng ô nhập liệu theo chuẩn form rõ ràng."""
        col = QVBoxLayout()
        col.setSpacing(4)
        lbl = QLabel(label_text)
        lbl.setObjectName("esFieldLabel")
        col.addWidget(lbl)
        col.addWidget(widget)
        return col

    @staticmethod
    def _make_table(headers: list[str], row_height: int = 50) -> QTableWidget:
        """Dựng QTableWidget chỉ đọc, không kẻ ô dọc rối mắt và có chiều cao dòng thoáng."""
        tbl = QTableWidget(0, len(headers))
        tbl.setObjectName("esTable")
        tbl.setHorizontalHeaderLabels(headers)
        tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        tbl.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        tbl.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        tbl.setAlternatingRowColors(True)
        tbl.setShowGrid(False)
        tbl.setWordWrap(True)
        tbl.verticalHeader().setVisible(False)
        tbl.verticalHeader().setDefaultSectionSize(row_height)
        return tbl

    @staticmethod
    def _make_badge_widget(text: str, fg: str, bg: str, min_w: int = 96) -> QWidget:
        """Tạo badge trạng thái dạng pill căn giữa ô bảng."""
        badge = QLabel(text)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setMinimumWidth(min_w)
        badge.setStyleSheet(
            f"background: {bg}; color: {fg}; font-weight: 600; font-size: 12px; "
            "border-radius: 10px; padding: 4px 10px;"
        )
        wrap = QWidget()
        lay = QHBoxLayout(wrap)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.addWidget(badge, alignment=Qt.AlignmentFlag.AlignCenter)
        return wrap

    def _build_exams_page(self) -> QWidget:
        """Trang 1: Form tạo Đề thi gọn 2 hàng + Bảng danh sách Đề thi toàn chiều ngang."""
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        # Form card
        form_card, fbox = self._make_card("Tạo Đề thi mới")
        self.cb_course = CleanComboBox()
        self.cb_course.setCursor(Qt.CursorShape.PointingHandCursor)
        self.txt_exam_title = QLineEdit()
        self.txt_exam_title.setPlaceholderText("VD: Đề giữa kỳ Lập trình mạng")

        row1 = QHBoxLayout()
        row1.setSpacing(12)
        row1.addLayout(self._labeled_field("Môn học (từ ngân hàng câu hỏi của bạn)", self.cb_course), 2)
        row1.addLayout(self._labeled_field("Tiêu đề đề thi", self.txt_exam_title), 3)
        fbox.addLayout(row1)

        self.spin_dur, self.spin_qcount = CleanSpinBox(), CleanSpinBox()
        self.spin_dur.setRange(1, 300)
        self.spin_dur.setValue(30)
        self.spin_dur.setSuffix(" phút")
        self.spin_qcount.setRange(1, 200)
        self.spin_qcount.setValue(3)
        self.spin_qcount.setSuffix(" câu")

        self.cb_exam_status = CleanComboBox()
        self.cb_exam_status.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cb_exam_status.addItem("Xuất bản (published)", "published")
        self.cb_exam_status.addItem("Bản nháp (draft)", "draft")

        btn_create_exam = QPushButton("+ Tạo đề thi")
        btn_create_exam.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_create_exam.setStyleSheet(PRIMARY_BUTTON_STYLE)
        btn_create_exam.clicked.connect(self._on_create_exam)

        row2 = QHBoxLayout()
        row2.setSpacing(12)
        row2.addLayout(self._labeled_field("Thời lượng làm bài", self.spin_dur), 1)
        row2.addLayout(self._labeled_field("Số lượng câu hỏi", self.spin_qcount), 1)
        row2.addLayout(self._labeled_field("Trạng thái phát hành", self.cb_exam_status), 2)

        btn_col = QVBoxLayout()
        btn_col.setSpacing(4)
        lbl_sp = QLabel(" ")
        lbl_sp.setObjectName("esFieldLabel")
        btn_col.addWidget(lbl_sp)
        btn_col.addWidget(btn_create_exam)
        row2.addLayout(btn_col, 1)
        fbox.addLayout(row2)
        lay.addWidget(form_card)

        # Table card
        tbl_card, tbox = self._make_card("Danh sách Đề thi")
        self.tbl_exams = self._make_table(
            ["ID", "Môn học", "Tiêu đề đề thi", "Thời lượng / Số câu", "Trạng thái"],
            row_height=48,
        )
        eh = self.tbl_exams.horizontalHeader()
        eh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.tbl_exams.setColumnWidth(0, 52)
        eh.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.tbl_exams.setColumnWidth(1, 240)
        eh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        eh.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.tbl_exams.setColumnWidth(3, 220)
        eh.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.tbl_exams.setColumnWidth(4, 130)
        tbox.addWidget(self.tbl_exams, 1)
        lay.addWidget(tbl_card, 1)
        return page

    def _build_sessions_page(self) -> QWidget:
        """Trang 2: Form tạo Ca thi 2 hàng thoáng + Bảng Ca thi đầy đủ thao tác Mở/Đóng/Hủy."""
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        # Form card
        form_card, fbox = self._make_card("Tạo Ca thi mới trong Phòng")
        self.cb_room, self.cb_exam = CleanComboBox(), CleanComboBox()
        self.cb_room.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cb_exam.setCursor(Qt.CursorShape.PointingHandCursor)
        self.txt_session_name = QLineEdit()
        self.txt_session_name.setPlaceholderText("VD: Ca thi sáng thứ 2 (08:00 - 09:00)")

        row1 = QHBoxLayout()
        row1.setSpacing(12)
        row1.addLayout(self._labeled_field("Phòng thi", self.cb_room), 2)
        row1.addLayout(self._labeled_field("Đề thi (đã xuất bản)", self.cb_exam), 2)
        row1.addLayout(self._labeled_field("Tên ca thi / kíp thi", self.txt_session_name), 2)
        fbox.addLayout(row1)

        now = QDateTime.currentDateTime()
        self.dt_start, self.dt_end = CleanDateTimeEdit(now), CleanDateTimeEdit(now.addSecs(3600))
        for dt in (self.dt_start, self.dt_end):
            dt.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
            dt.setCalendarPopup(True)

        btn_create_sess = QPushButton("+ Tạo ca thi")
        btn_create_sess.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_create_sess.setStyleSheet(PRIMARY_BUTTON_STYLE)
        btn_create_sess.clicked.connect(self._on_create_session)

        row2 = QHBoxLayout()
        row2.setSpacing(12)
        row2.addLayout(self._labeled_field("Thời gian bắt đầu", self.dt_start), 2)
        row2.addLayout(self._labeled_field("Thời gian kết thúc", self.dt_end), 2)

        btn_col = QVBoxLayout()
        btn_col.setSpacing(4)
        lbl_sp = QLabel(" ")
        lbl_sp.setObjectName("esFieldLabel")
        btn_col.addWidget(lbl_sp)
        btn_col.addWidget(btn_create_sess)
        row2.addLayout(btn_col, 1)
        fbox.addLayout(row2)
        lay.addWidget(form_card)

        # Table card
        tbl_card, tbox = self._make_card("Danh sách Ca thi & Điều khiển mở thi")
        self.tbl_sessions = self._make_table(
            ["ID", "Phòng thi", "Ca thi & Đề", "Khung giờ", "Trạng thái", "Thao tác"],
            row_height=56,
        )
        sh = self.tbl_sessions.horizontalHeader()
        sh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.tbl_sessions.setColumnWidth(0, 50)
        sh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        sh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        sh.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.tbl_sessions.setColumnWidth(3, 215)
        sh.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.tbl_sessions.setColumnWidth(4, 122)
        sh.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.tbl_sessions.setColumnWidth(5, 164)
        tbox.addWidget(self.tbl_sessions, 1)
        lay.addWidget(tbl_card, 1)
        return page

    def _run_async(self, fn, callback, *args):
        """Chạy 1 hàm NetworkClient trên luồng phụ (tái sử dụng QuestionBankWorker)."""
        if self.network is None:
            return
        w = QuestionBankWorker(fn, *args, parent=self)
        self._workers.append(w)
        w.completed.connect(callback)
        w.finished.connect(lambda wk=w: (self._workers.remove(wk) if wk in self._workers else None, wk.deleteLater()))
        w.start()

    def activate(self):
        """Gọi khi Giảng viên chuyển sang tab Đề thi & Ca thi để đồng bộ dữ liệu mới nhất."""
        self.reload_all()

    def reload_all(self):
        """Tải đồng thời Môn học, Phòng thi của tôi, Đề thi và Danh sách Ca thi từ Server."""
        if self.network is None:
            return
        self.lbl_status.setStyleSheet("font-size: 13px; color: #64748b;")
        self.lbl_status.setText("Đang đồng bộ dữ liệu...")
        self._run_async(self.network.list_my_chapters, self._on_courses_loaded)
        self._run_async(self._fetch_all_my_rooms, self._on_rooms_loaded)
        self._run_async(self.network.list_exams, self._on_exams_loaded, 0)
        self._run_async(self.network.list_my_sessions, self._on_sessions_loaded, 0)

    def _fetch_all_my_rooms(self) -> dict:
        """Gom đủ các trang phòng thi do Giảng viên quản lý thông qua list_teacher_rooms."""
        rooms, cursor = [], 0
        while True:
            res = self.network.list_teacher_rooms(cursor)
            if not res.get("success"):
                return res
            rooms.extend(res.get("rooms", []))
            cursor = res.get("next_cursor", 0)
            if not cursor:
                return {"success": True, "rooms": rooms}

    def _on_courses_loaded(self, res: dict):
        """Lọc danh sách môn duy nhất GV phụ trách để đổ vào ComboBox tạo đề thi."""
        if not res.get("success"):
            return
        prev = self.cb_course.currentData()
        self.cb_course.clear()
        seen = set()
        for ch in res.get("chapters", []):
            cid = ch["course_id"]
            if cid not in seen:
                seen.add(cid)
                self.cb_course.addItem(ch["course_name"], cid)
        if prev is not None and (idx := self.cb_course.findData(prev)) >= 0:
            self.cb_course.setCurrentIndex(idx)

    def _on_rooms_loaded(self, res: dict):
        """Đổ danh sách phòng thi do Giảng viên quản lý vào ComboBox chọn phòng mở ca."""
        if not res.get("success"):
            return
        prev = self.cb_room.currentData()
        self.cb_room.clear()
        for r in res.get("rooms", []):
            self.cb_room.addItem(f"[{r['room_code']}] {r['room_name']}", r["room_id"])
        if prev is not None and (idx := self.cb_room.findData(prev)) >= 0:
            self.cb_room.setCurrentIndex(idx)

    def _on_exams_loaded(self, res: dict):
        """Hiển thị bảng đề thi và chỉ nạp các đề 'published' sang ComboBox chọn đề cho ca thi."""
        if not res.get("success"):
            return
        exams = res.get("exams", [])
        self.btn_tab_exams.setText(f"1. Quản lý Đề thi ({len(exams)})")
        self.tbl_exams.setRowCount(0)
        self.tbl_exams.setRowCount(len(exams))
        prev_exam = self.cb_exam.currentData()
        self.cb_exam.clear()
        for r, ex in enumerate(exams):
            label, fg, bg = STATUS_BADGE.get(ex["status"], (ex["status"], "#334155", "#f1f5f9"))
            id_item = QTableWidgetItem(str(ex["exam_id"]))
            id_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tbl_exams.setItem(r, 0, id_item)

            course_item = QTableWidgetItem(ex["course_name"])
            course_item.setToolTip(ex["course_name"])
            self.tbl_exams.setItem(r, 1, course_item)

            title_item = QTableWidgetItem(ex["title"])
            title_item.setToolTip(ex["title"])
            self.tbl_exams.setItem(r, 2, title_item)

            info_txt = f"{ex['duration_minute']} phút • {ex['question_count']} câu (kho: {ex['bank_count']})"
            info_item = QTableWidgetItem(info_txt)
            info_item.setToolTip(info_txt)
            self.tbl_exams.setItem(r, 3, info_item)

            self.tbl_exams.setCellWidget(r, 4, self._make_badge_widget(label, fg, bg, min_w=92))
            if ex["status"] == "published":
                self.cb_exam.addItem(f"#{ex['exam_id']} - {ex['title']} ({ex['question_count']} câu)", ex["exam_id"])
        if prev_exam is not None and (idx := self.cb_exam.findData(prev_exam)) >= 0:
            self.cb_exam.setCurrentIndex(idx)
        self.lbl_status.setStyleSheet("font-size: 13px; color: #166534; font-weight: 600;")
        self.lbl_status.setText("Dữ liệu đã sẵn sàng.")

    def _on_sessions_loaded(self, res: dict):
        """Hiển thị danh sách ca thi kèm nút thao tác Mở thi (running) / Đóng ca (completed) / Hủy."""
        if not res.get("success"):
            return
        sessions = res.get("sessions", [])
        self.btn_tab_sessions.setText(f"2. Quản lý && Mở Ca thi ({len(sessions)})")
        self.tbl_sessions.setRowCount(0)
        self.tbl_sessions.setRowCount(len(sessions))
        for r, s in enumerate(sessions):
            label, fg, bg = STATUS_BADGE.get(s["status"], (s["status"], "#334155", "#f1f5f9"))

            id_item = QTableWidgetItem(str(s["session_id"]))
            id_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tbl_sessions.setItem(r, 0, id_item)

            room_txt = f"[{s['room_code']}] {s['room_name']}"
            room_item = QTableWidgetItem(room_txt)
            room_item.setToolTip(room_txt)
            self.tbl_sessions.setItem(r, 1, room_item)

            sess_txt = f"{s['session_name']} (Đề #{s['exam_id']})"
            sess_item = QTableWidgetItem(sess_txt)
            sess_item.setToolTip(sess_txt)
            self.tbl_sessions.setItem(r, 2, sess_item)

            time_txt = f"Từ: {s['start_time']}\nĐến: {s['end_time']}"
            time_item = QTableWidgetItem(time_txt)
            time_item.setToolTip(f"{s['start_time']} -> {s['end_time']}")
            self.tbl_sessions.setItem(r, 3, time_item)

            self.tbl_sessions.setCellWidget(r, 4, self._make_badge_widget(label, fg, bg, min_w=96))
            self.tbl_sessions.setCellWidget(r, 5, self._make_session_actions(s["session_id"], s["status"]))

        self.tbl_sessions.resizeRowsToContents()
        for r in range(len(sessions)):
            if self.tbl_sessions.rowHeight(r) < 56:
                self.tbl_sessions.setRowHeight(r, 56)

    def _make_session_actions(self, session_id: int, status: str) -> QWidget:
        """Tạo widget nút chuyển trạng thái gọn gàng, không bị ép chiều cao/chiều ngang."""
        box = QWidget()
        lay = QHBoxLayout(box)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(6)
        if status == "scheduled":
            b_open = QPushButton("Mở thi")
            b_open.setObjectName("esOpenBtn")
            b_open.setCursor(Qt.CursorShape.PointingHandCursor)
            b_open.clicked.connect(lambda: self._on_change_status(session_id, "running"))
            lay.addWidget(b_open)
        elif status == "running":
            b_done = QPushButton("Đóng ca")
            b_done.setObjectName("esCloseBtn")
            b_done.setCursor(Qt.CursorShape.PointingHandCursor)
            b_done.clicked.connect(lambda: self._on_change_status(session_id, "completed"))
            lay.addWidget(b_done)
        if status in ("scheduled", "running"):
            b_cancel = QPushButton("Hủy")
            b_cancel.setObjectName("esCancelBtn")
            b_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
            b_cancel.clicked.connect(lambda: self._on_change_status(session_id, "cancelled"))
            lay.addWidget(b_cancel)
        else:
            lbl = QLabel("—")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet("color: #94a3b8;")
            lay.addWidget(lbl)
        return box

    def _on_create_exam(self):
        """Đọc form Đề thi và gửi lệnh CREATE_EXAM lên Server."""
        cid = self.cb_course.currentData()
        if not cid:
            QMessageBox.warning(self, "Thiếu thông tin", "Bạn chưa được phân công môn học có chương.")
            return
        self._run_async(
            self.network.create_exam, self._on_mutation_done,
            int(cid), self.txt_exam_title.text(), self.spin_dur.value(),
            self.spin_qcount.value(), self.cb_exam_status.currentData(),
        )

    def _on_create_session(self):
        """Đọc form Ca thi và gửi lệnh CREATE_SESSION lên Server."""
        rid, eid = self.cb_room.currentData(), self.cb_exam.currentData()
        if not rid or not eid:
            QMessageBox.warning(self, "Thiếu thông tin", "Cần có ít nhất 1 phòng thi và 1 đề thi trạng thái published.")
            return
        st = self.dt_start.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        en = self.dt_end.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        self._run_async(
            self.network.create_session, self._on_mutation_done,
            int(rid), int(eid), self.txt_session_name.text(), st, en,
        )

    def _on_change_status(self, session_id: int, new_status: str):
        """Gửi lệnh UPDATE_SESSION_STATUS để mở thi / đóng ca / hủy ca."""
        self._run_async(self.network.update_session_status, self._on_mutation_done, session_id, new_status)

    def _on_mutation_done(self, res: dict):
        """Xử lý phản hồi sau mỗi thao tác tạo/cập nhật: báo lỗi hoặc làm mới bảng."""
        if not res.get("success"):
            QMessageBox.warning(self, "Thao tác thất bại", res.get("message", "Không thể thực hiện yêu cầu."))
            return
        if "exam_id" in res:
            self.txt_exam_title.clear()
        if "session_id" in res and "status" not in res:
            self.txt_session_name.clear()
        self.reload_all()

    def wait_for_request(self):
        """Đợi các luồng phụ hoàn tất trước khi đóng ứng dụng hoặc chạy test teardown."""
        for w in list(self._workers):
            w.wait()
