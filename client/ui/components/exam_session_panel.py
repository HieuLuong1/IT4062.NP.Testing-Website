"""Giao diện Tạo Đề thi (Thi thật / Luyện tập) & Mở Ca thi dành cho Giảng viên.

Luồng phối hợp UI <-> Network:
    TeacherView -> ExamSessionPanel.activate()
      -> tải Môn/Chương, Phòng thi, Đề thi và Ca thi
      -> hỗ trợ Thi thật (có thời lượng & lịch mở/đóng) và Luyện tập (không áp dụng thời lượng/lịch)
      -> hỗ trợ chọn phạm vi chương và phân bổ số câu theo độ khó (tùy chọn thu gọn).
"""
from PyQt6.QtCore import Qt, QDateTime
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFrame, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QMessageBox, QStackedWidget, QCheckBox, QScrollArea, QSizePolicy, QComboBox
)
from ui.theme import PRIMARY_BUTTON_STYLE
from ui.components.clean_controls import (
    CleanComboBox, CleanDateTimeEdit, CleanSpinBox,
    install_auto_row_height, fit_table_rows,
)
from workers.question_worker import QuestionBankWorker

STATUS_BADGE = {
    "draft": ("Bản nháp", "#475569", "#e2e8f0"),
    "published": ("Sẵn sàng", "#166534", "#dcfce7"),
    "scheduled": ("Chờ mở", "#9a3412", "#ffedd5"),
    "running": ("Đang thi", "#166534", "#dcfce7"),
    "completed": ("Đã kết thúc", "#1e3c72", "#dbeafe"),
    "cancelled": ("Đã hủy", "#991b1b", "#fee2e2"),
}

MODE_BADGE = {
    "official": ("Thi thật", "#1e3c72", "#dbeafe"),
    "practice": ("Luyện tập", "#0f766e", "#ccfbf1"),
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
QFrame#esSubBox {
    background-color: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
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
QLabel#esHintPill {
    background-color: #f0fdfa;
    color: #0f766e;
    border: 1px solid #99f6e4;
    border-radius: 6px;
    padding: 8px 12px;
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
QPushButton#esToggleAdvBtn {
    background-color: #f8fafc;
    color: #1e3c72;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 7px 14px;
    min-height: 20px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#esToggleAdvBtn:hover {
    background-color: #eff6ff;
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
    """Bảng điều khiển giúp Giảng viên tạo Đề thi (Thi thật / Luyện tập) và mở/đóng Ca thi."""

    def __init__(self, network, parent=None):
        super().__init__(parent)
        self.network = network
        self._workers = []
        self._current_page = 0
        self._chapters = []
        self._chapter_checks = []
        self._all_exams = []
        self._rooms = []
        self._adv_open = False

        self.setObjectName("examSessionPanel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(PANEL_SCOPED_STYLE)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)

        # 1. Header
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("ĐỀ THI & CA THI")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1e3c72;")
        subtitle = QLabel("Bước 1: Tạo đề thi (Thi thật / Luyện tập, chọn chương & phân bổ độ khó)   •   Bước 2: Mở ca trong phòng.")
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

        # 2. Thanh chuyển bước
        switch_card = QFrame()
        switch_card.setObjectName("esSwitchCard")
        switch_lay = QHBoxLayout(switch_card)
        switch_lay.setContentsMargins(12, 8, 14, 8)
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

        # 3. 2 trang rộng rãi
        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_exams_page())
        self.pages.addWidget(self._build_sessions_page())
        root.addWidget(self.pages, 1)

        self._switch_page(0)
        self._on_exam_mode_changed()

    def _switch_page(self, index: int):
        self._current_page = index
        self.pages.setCurrentIndex(index)
        self.btn_tab_exams.setObjectName("esPillActive" if index == 0 else "esPillIdle")
        self.btn_tab_sessions.setObjectName("esPillActive" if index == 1 else "esPillIdle")
        self.setStyleSheet(PANEL_SCOPED_STYLE)

    @staticmethod
    def _make_card(title_text: str) -> tuple[QFrame, QVBoxLayout]:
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
        col = QVBoxLayout()
        col.setSpacing(4)
        lbl = QLabel(label_text)
        lbl.setObjectName("esFieldLabel")
        col.addWidget(lbl)
        col.addWidget(widget)
        return col

    @staticmethod
    def _make_table(headers: list[str], row_height: int = 50) -> QTableWidget:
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
        install_auto_row_height(tbl, min_row_height=row_height, min_table_height=230, max_table_height=480)
        return tbl

    @staticmethod
    def _make_badge_widget(text: str, fg: str, bg: str, min_w: int = 86) -> QWidget:
        badge = QLabel(text)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setMinimumWidth(min_w)
        badge.setStyleSheet(
            f"background: {bg}; color: {fg}; font-weight: 600; font-size: 12px; "
            "border-radius: 10px; padding: 4px 10px; border: none;"
        )
        wrap = QWidget()
        lay = QHBoxLayout(wrap)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.addWidget(badge, alignment=Qt.AlignmentFlag.AlignCenter)
        return wrap

    def _build_exams_page(self) -> QWidget:
        """Trang 1: Form tạo đề thông minh (Thi thật / Luyện tập, chọn chương, độ khó) + Bảng đề thi."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        page = QWidget()
        page.setObjectName("esScrollBody")
        page.setStyleSheet("QWidget#esScrollBody { background: transparent; }")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 4, 0)
        lay.setSpacing(10)

        form_card, fbox = self._make_card("Tạo Đề thi mới")
        form_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        # Hàng 1: Môn học + Chế độ đề + Tiêu đề
        self.cb_course = CleanComboBox()
        self.cb_course.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cb_course.currentIndexChanged.connect(self._render_exam_chapter_checks)

        self.cb_exam_mode = CleanComboBox()
        self.cb_exam_mode.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cb_exam_mode.addItem("Thi thật (Official)", "official")
        self.cb_exam_mode.addItem("Luyện tập (Practice)", "practice")
        self.cb_exam_mode.currentIndexChanged.connect(self._on_exam_mode_changed)

        self.txt_exam_title = QLineEdit()
        self.txt_exam_title.setPlaceholderText("VD: Đề giữa kỳ hoặc Luyện tập Chương 1")

        row1 = QHBoxLayout()
        row1.setSpacing(12)
        row1.addLayout(self._labeled_field("Môn học", self.cb_course), 2)
        row1.addLayout(self._labeled_field("Chế độ đề", self.cb_exam_mode), 2)
        row1.addLayout(self._labeled_field("Tiêu đề đề thi", self.txt_exam_title), 3)
        fbox.addLayout(row1)

        # Hàng 2: Thời lượng (ẩn khi practice) + Số câu + Trạng thái + Phạm vi chương
        self.spin_dur, self.spin_qcount = CleanSpinBox(), CleanSpinBox()
        self.spin_dur.setRange(1, 300)
        self.spin_dur.setValue(30)
        self.spin_dur.setSuffix(" phút")
        self.spin_qcount.setRange(1, 200)
        self.spin_qcount.setValue(3)
        self.spin_qcount.setSuffix(" câu")
        self.spin_qcount.valueChanged.connect(self._update_diff_summary)

        self.dur_wrap = QWidget()
        dur_lay = self._labeled_field("Thời lượng làm bài", self.spin_dur)
        dur_lay.setContentsMargins(0, 0, 0, 0)
        self.dur_wrap.setLayout(dur_lay)

        self.practice_dur_hint = QWidget()
        pd_pill = QLabel("Không giới hạn thời lượng")
        pd_pill.setObjectName("esHintPill")
        pd_pill.setFixedHeight(38)
        pd_lay = self._labeled_field("Thời lượng (Luyện tập)", pd_pill)
        pd_lay.setContentsMargins(0, 0, 0, 0)
        self.practice_dur_hint.setLayout(pd_lay)
        self.practice_dur_hint.setVisible(False)

        self.cb_exam_status = CleanComboBox()
        self.cb_exam_status.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cb_exam_status.addItem("Xuất bản (published)", "published")
        self.cb_exam_status.addItem("Bản nháp (draft)", "draft")

        self.cb_scope = CleanComboBox()
        self.cb_scope.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cb_scope.addItem("Toàn bộ môn học", "all")
        self.cb_scope.addItem("Chọn theo chương", "chapters")
        self.cb_scope.currentIndexChanged.connect(self._on_scope_changed)

        row2 = QHBoxLayout()
        row2.setSpacing(12)
        row2.addWidget(self.dur_wrap, 1)
        row2.addWidget(self.practice_dur_hint, 1)
        row2.addLayout(self._labeled_field("Số lượng câu hỏi", self.spin_qcount), 1)
        row2.addLayout(self._labeled_field("Phạm vi kiến thức", self.cb_scope), 2)
        row2.addLayout(self._labeled_field("Trạng thái phát hành", self.cb_exam_status), 2)
        fbox.addLayout(row2)

        # Khung chọn các Chương (chỉ hiện khi chọn "Chọn theo chương")
        self.chapter_box = QFrame()
        self.chapter_box.setObjectName("esSubBox")
        self.chapter_box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        cbox_lay = QVBoxLayout(self.chapter_box)
        cbox_lay.setContentsMargins(12, 8, 12, 8)
        cbox_lay.setSpacing(6)
        lbl_ch = QLabel("Chọn 1 chương (luyện tập theo chủ đề) hoặc nhiều chương (đề tổng hợp):")
        lbl_ch.setObjectName("esFieldLabel")
        cbox_lay.addWidget(lbl_ch)
        self.chapter_grid_wrap = QWidget()
        self.chapter_grid = QGridLayout(self.chapter_grid_wrap)
        self.chapter_grid.setContentsMargins(0, 0, 0, 0)
        self.chapter_grid.setSpacing(6)
        cbox_lay.addWidget(self.chapter_grid_wrap)
        self.chapter_box.setVisible(False)
        fbox.addWidget(self.chapter_box)

        # Khung tùy chọn phân bổ độ khó & chia đều chương (thu gọn mặc định)
        self.adv_box = QFrame()
        self.adv_box.setObjectName("esSubBox")
        self.adv_box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        adv_lay = QVBoxLayout(self.adv_box)
        adv_lay.setContentsMargins(12, 10, 12, 10)
        adv_lay.setSpacing(8)

        adv_top = QHBoxLayout()
        lbl_adv = QLabel("Phân bổ số câu theo độ khó (để 0 nếu muốn random tự do):")
        lbl_adv.setObjectName("esFieldLabel")
        self.lbl_diff_summary = QLabel("Đã chỉ định: 0 / 3 câu")
        self.lbl_diff_summary.setStyleSheet("font-size: 12px; font-weight: 600; color: #1e3c72;")
        adv_top.addWidget(lbl_adv)
        adv_top.addStretch()
        adv_top.addWidget(self.lbl_diff_summary)
        adv_lay.addLayout(adv_top)

        diff_row = QHBoxLayout()
        diff_row.setSpacing(10)
        self.spin_easy, self.spin_medium, self.spin_hard, self.spin_very_hard = (
            CleanSpinBox(), CleanSpinBox(), CleanSpinBox(), CleanSpinBox()
        )
        for sp, label in (
            (self.spin_easy, "Dễ"),
            (self.spin_medium, "Trung bình"),
            (self.spin_hard, "Khó"),
            (self.spin_very_hard, "Cực khó"),
        ):
            sp.setRange(0, 200)
            sp.setValue(0)
            sp.setSuffix(" câu")
            sp.valueChanged.connect(self._update_diff_summary)
            diff_row.addLayout(self._labeled_field(label, sp), 1)
        adv_lay.addLayout(diff_row)

        self.chk_balance = QCheckBox("Chia đều số câu còn lại giữa các chương đã chọn")
        self.chk_balance.setStyleSheet("font-size: 12px; color: #334155; font-weight: 600;")
        adv_lay.addWidget(self.chk_balance)
        self.adv_box.setVisible(False)
        fbox.addWidget(self.adv_box)

        # Hàng nút cuối form
        act_row = QHBoxLayout()
        self.btn_toggle_adv = QPushButton("▸ Tùy chọn phân bổ độ khó && chia đều chương")
        self.btn_toggle_adv.setObjectName("esToggleAdvBtn")
        self.btn_toggle_adv.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_adv.clicked.connect(self._toggle_advanced)
        act_row.addWidget(self.btn_toggle_adv)
        act_row.addStretch()

        btn_create_exam = QPushButton("+ Tạo đề thi")
        btn_create_exam.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_create_exam.setMinimumWidth(150)
        btn_create_exam.setStyleSheet(PRIMARY_BUTTON_STYLE)
        btn_create_exam.clicked.connect(self._on_create_exam)
        act_row.addWidget(btn_create_exam)
        fbox.addLayout(act_row)
        lay.addWidget(form_card)

        # Bảng Đề thi
        tbl_card, tbox = self._make_card("Danh sách Đề thi")
        self.tbl_exams = self._make_table(
            ["ID", "Môn học", "Tiêu đề đề thi", "Chế độ", "Phạm vi", "Thời lượng / Số câu", "Trạng thái"],
            row_height=52,
        )
        self.tbl_exams.setMinimumHeight(230)
        eh = self.tbl_exams.horizontalHeader()
        eh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.tbl_exams.setColumnWidth(0, 42)
        eh.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        self.tbl_exams.setColumnWidth(1, 170)
        eh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        eh.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.tbl_exams.setColumnWidth(3, 106)
        eh.setSectionResizeMode(4, QHeaderView.ResizeMode.Interactive)
        self.tbl_exams.setColumnWidth(4, 205)
        eh.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.tbl_exams.setColumnWidth(5, 170)
        eh.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.tbl_exams.setColumnWidth(6, 112)
        tbox.addWidget(self.tbl_exams, 1)
        lay.addWidget(tbl_card, 1)
        scroll.setWidget(page)
        return scroll

    def _build_sessions_page(self) -> QWidget:
        """Trang 2: Form tạo Ca thi (hỗ trợ bỏ lịch cho phòng Luyện tập) + Bảng điều khiển Ca thi."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        page = QWidget()
        page.setObjectName("esScrollBody")
        page.setStyleSheet("QWidget#esScrollBody { background: transparent; }")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 4, 0)
        lay.setSpacing(10)

        form_card, fbox = self._make_card("Tạo Ca thi mới trong Phòng")
        form_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.cb_room, self.cb_exam = CleanComboBox(), CleanComboBox()
        self.cb_room.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.cb_exam.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.cb_room.setMinimumWidth(180)
        self.cb_exam.setMinimumWidth(180)
        self.cb_room.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cb_exam.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cb_room.currentIndexChanged.connect(self._on_room_changed)
        self.cb_room.currentTextChanged.connect(self.cb_room.setToolTip)
        self.cb_exam.currentTextChanged.connect(self.cb_exam.setToolTip)
        self.txt_session_name = QLineEdit()
        self.txt_session_name.setMinimumWidth(160)
        self.txt_session_name.setPlaceholderText("VD: Ca thi sáng thứ 2 hoặc Luyện tập Chương 1")

        row1 = QHBoxLayout()
        row1.setSpacing(12)
        row1.addLayout(self._labeled_field("Phòng thi", self.cb_room), 2)
        row1.addLayout(self._labeled_field("Đề thi (đã xuất bản & khớp chế độ)", self.cb_exam), 2)
        row1.addLayout(self._labeled_field("Tên ca thi / kíp thi", self.txt_session_name), 2)
        fbox.addLayout(row1)

        now = QDateTime.currentDateTime()
        self.dt_start, self.dt_end = CleanDateTimeEdit(now), CleanDateTimeEdit(now.addSecs(3600))
        for dt in (self.dt_start, self.dt_end):
            dt.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
            dt.setCalendarPopup(True)

        self.start_wrap = QWidget()
        sw_lay = self._labeled_field("Thời gian bắt đầu", self.dt_start)
        sw_lay.setContentsMargins(0, 0, 0, 0)
        self.start_wrap.setLayout(sw_lay)

        self.end_wrap = QWidget()
        ew_lay = self._labeled_field("Thời gian kết thúc", self.dt_end)
        ew_lay.setContentsMargins(0, 0, 0, 0)
        self.end_wrap.setLayout(ew_lay)

        self.practice_sched_hint = QLabel(
            "Phòng luyện tập không giới hạn lịch mở/đóng — giảng viên chủ động bấm Mở thi, Đóng ca hoặc Hủy."
        )
        self.practice_sched_hint.setObjectName("esHintPill")
        self.practice_sched_hint.setWordWrap(True)
        self.practice_sched_hint.setVisible(False)

        btn_create_sess = QPushButton("+ Tạo ca thi")
        btn_create_sess.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_create_sess.setStyleSheet(PRIMARY_BUTTON_STYLE)
        btn_create_sess.clicked.connect(self._on_create_session)

        row2 = QHBoxLayout()
        row2.setSpacing(12)
        row2.addWidget(self.start_wrap, 2)
        row2.addWidget(self.end_wrap, 2)
        row2.addWidget(self.practice_sched_hint, 4)

        btn_col = QVBoxLayout()
        btn_col.setSpacing(4)
        lbl_sp = QLabel(" ")
        lbl_sp.setObjectName("esFieldLabel")
        btn_col.addWidget(lbl_sp)
        btn_col.addWidget(btn_create_sess)
        row2.addLayout(btn_col, 1)
        fbox.addLayout(row2)
        lay.addWidget(form_card)

        tbl_card, tbox = self._make_card("Danh sách Ca thi & Điều khiển mở thi")
        self.tbl_sessions = self._make_table(
            ["ID", "Phòng thi", "Ca thi & Đề", "Khung giờ", "Trạng thái", "Thao tác"],
            row_height=56,
        )
        sh = self.tbl_sessions.horizontalHeader()
        sh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.tbl_sessions.setColumnWidth(0, 48)
        sh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        sh.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        sh.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.tbl_sessions.setColumnWidth(3, 215)
        sh.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.tbl_sessions.setColumnWidth(4, 120)
        sh.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.tbl_sessions.setColumnWidth(5, 164)
        tbox.addWidget(self.tbl_sessions, 1)
        self.tbl_sessions.setMinimumHeight(250)
        lay.addWidget(tbl_card, 1)
        scroll.setWidget(page)
        return scroll

    def _on_exam_mode_changed(self):
        is_practice = (self.cb_exam_mode.currentData() == "practice")
        self.dur_wrap.setVisible(not is_practice)
        self.practice_dur_hint.setVisible(is_practice)

    def _on_scope_changed(self):
        show_chaps = (self.cb_scope.currentData() == "chapters")
        self.chapter_box.setVisible(show_chaps)
        if show_chaps:
            self._render_exam_chapter_checks()

    def _toggle_advanced(self):
        self._adv_open = not self._adv_open
        self.adv_box.setVisible(self._adv_open)
        self.btn_toggle_adv.setText(
            ("▾ " if self._adv_open else "▸ ") + "Tùy chọn phân bổ độ khó && chia đều chương"
        )

    def _update_diff_summary(self):
        total = self.spin_qcount.value()
        assigned = (self.spin_easy.value() + self.spin_medium.value()
                    + self.spin_hard.value() + self.spin_very_hard.value())
        over = assigned > total
        self.lbl_diff_summary.setStyleSheet(
            f"font-size: 12px; font-weight: 600; color: {'#b91c1c' if over else '#1e3c72'};"
        )
        pct = int(round((assigned / total) * 100)) if total > 0 else 0
        self.lbl_diff_summary.setText(f"Đã chỉ định: {assigned} / {total} câu ({pct}%)")

    def _render_exam_chapter_checks(self):
        while self.chapter_grid.count():
            item = self.chapter_grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self._chapter_checks = []
        cid = self.cb_course.currentData()
        chaps = [ch for ch in self._chapters if ch["course_id"] == cid]
        if not chaps:
            lbl = QLabel("Môn học này chưa có chương nào.")
            lbl.setStyleSheet("color: #64748b; font-size: 12px;")
            self.chapter_grid.addWidget(lbl, 0, 0)
            return
        for idx, ch in enumerate(chaps):
            chk = QCheckBox(ch["chapter_title"].replace("&", "&&"))
            chk.setProperty("chapter_id", ch["chapter_id"])
            chk.setChecked(idx == 0)
            self._chapter_checks.append(chk)
            self.chapter_grid.addWidget(chk, idx // 3, idx % 3)

    def _on_room_changed(self):
        """Khi đổi phòng thi: tự lọc danh sách đề phù hợp (official/practice) và ẩn lịch nếu là phòng practice."""
        room_info = self._selected_room()
        is_practice = bool(room_info and room_info.get("type") == "practice")
        self.start_wrap.setVisible(not is_practice)
        self.end_wrap.setVisible(not is_practice)
        self.practice_sched_hint.setVisible(is_practice)
        self._refresh_exam_combo()

    def _selected_room(self) -> dict | None:
        rid = self.cb_room.currentData()
        return next((r for r in self._rooms if r["room_id"] == rid), None)

    def _refresh_exam_combo(self):
        room_info = self._selected_room()
        target_mode = room_info.get("type", "official") if room_info else None
        prev_exam = self.cb_exam.currentData()
        self.cb_exam.clear()
        for ex in self._all_exams:
            if ex["status"] != "published":
                continue
            if target_mode and ex.get("mode", "official") != target_mode:
                continue
            mode_txt = "Luyện tập" if ex.get("mode") == "practice" else "Thi thật"
            self.cb_exam.addItem(f"#{ex['exam_id']} - {ex['title']} ({ex['question_count']} câu • {mode_txt})", ex["exam_id"])
        if prev_exam is not None and (idx := self.cb_exam.findData(prev_exam)) >= 0:
            self.cb_exam.setCurrentIndex(idx)

    def _run_async(self, fn, callback, *args):
        if self.network is None:
            return
        w = QuestionBankWorker(fn, *args, parent=self)
        self._workers.append(w)
        w.completed.connect(callback)
        w.finished.connect(lambda wk=w: (self._workers.remove(wk) if wk in self._workers else None, wk.deleteLater()))
        w.start()

    def activate(self):
        self.reload_all()

    def reload_all(self):
        if self.network is None:
            return
        self.lbl_status.setStyleSheet("font-size: 13px; color: #64748b;")
        self.lbl_status.setText("Đang đồng bộ dữ liệu...")
        self._run_async(self.network.list_my_chapters, self._on_courses_loaded)
        self._run_async(self._fetch_all_my_rooms, self._on_rooms_loaded)
        self._run_async(self.network.list_exams, self._on_exams_loaded, 0)
        self._run_async(self.network.list_my_sessions, self._on_sessions_loaded, 0)

    def _fetch_all_my_rooms(self) -> dict:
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
        if not res.get("success"):
            return
        self._chapters = res.get("chapters", [])
        prev = self.cb_course.currentData()
        self.cb_course.blockSignals(True)
        self.cb_course.clear()
        seen = set()
        for ch in self._chapters:
            cid = ch["course_id"]
            if cid not in seen:
                seen.add(cid)
                self.cb_course.addItem(ch["course_name"], cid)
        if prev is not None and (idx := self.cb_course.findData(prev)) >= 0:
            self.cb_course.setCurrentIndex(idx)
        self.cb_course.blockSignals(False)
        self._render_exam_chapter_checks()

    def _on_rooms_loaded(self, res: dict):
        if not res.get("success"):
            return
        self._rooms = res.get("rooms", [])
        prev = self.cb_room.currentData()
        self.cb_room.blockSignals(True)
        self.cb_room.clear()
        for r in self._rooms:
            tag = "Luyện tập" if r.get("type") == "practice" else "Thi thật"
            self.cb_room.addItem(f"[{r['room_code']}] {r['room_name']} ({tag})", r["room_id"])
        if prev is not None and (idx := self.cb_room.findData(prev)) >= 0:
            self.cb_room.setCurrentIndex(idx)
        self.cb_room.blockSignals(False)
        self._on_room_changed()

    def _on_exams_loaded(self, res: dict):
        if not res.get("success"):
            return
        exams = res.get("exams", [])
        self._all_exams = exams
        self.btn_tab_exams.setText(f"1. Quản lý Đề thi ({len(exams)})")
        self.tbl_exams.setRowCount(0)
        self.tbl_exams.setRowCount(len(exams))
        for r, ex in enumerate(exams):
            label, fg, bg = STATUS_BADGE.get(ex["status"], (ex["status"], "#334155", "#f1f5f9"))
            mode = ex.get("mode", "official")
            m_label, m_fg, m_bg = MODE_BADGE.get(mode, (mode, "#334155", "#f1f5f9"))

            id_item = QTableWidgetItem(str(ex["exam_id"]))
            id_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.tbl_exams.setItem(r, 0, id_item)

            course_item = QTableWidgetItem(ex["course_name"])
            course_item.setToolTip(ex["course_name"])
            self.tbl_exams.setItem(r, 1, course_item)

            title_item = QTableWidgetItem(ex["title"])
            title_item.setToolTip(ex["title"])
            self.tbl_exams.setItem(r, 2, title_item)

            self.tbl_exams.setCellWidget(r, 3, self._make_badge_widget(m_label, m_fg, m_bg, min_w=82))

            scope_txt = ex.get("chapter_names") or "Toàn môn"
            if ex.get("balance_chapters"):
                scope_txt += " (chia đều)"
            scope_item = QTableWidgetItem(scope_txt)
            scope_item.setToolTip(scope_txt)
            self.tbl_exams.setItem(r, 4, scope_item)

            dur_txt = "Không giới hạn" if mode == "practice" else f"{ex['duration_minute']} phút"
            info_txt = f"{dur_txt} • {ex['question_count']} câu (kho: {ex['bank_count']})"
            info_item = QTableWidgetItem(info_txt)
            info_item.setToolTip(info_txt)
            self.tbl_exams.setItem(r, 5, info_item)

            self.tbl_exams.setCellWidget(r, 6, self._make_badge_widget(label, fg, bg, min_w=88))

        fit_table_rows(self.tbl_exams)
        self._refresh_exam_combo()
        self.lbl_status.setStyleSheet("font-size: 13px; color: #166534; font-weight: 600;")
        self.lbl_status.setText("Dữ liệu đã sẵn sàng.")

    def _on_sessions_loaded(self, res: dict):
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

            tag = "Luyện tập" if s.get("room_type") == "practice" else "Thi thật"
            room_txt = f"[{s['room_code']}] {s['room_name']}\n({tag})"
            room_item = QTableWidgetItem(room_txt)
            room_item.setToolTip(room_txt)
            self.tbl_sessions.setItem(r, 1, room_item)

            sess_txt = f"{s['session_name']} (Đề #{s['exam_id']})"
            sess_item = QTableWidgetItem(sess_txt)
            sess_item.setToolTip(sess_txt)
            self.tbl_sessions.setItem(r, 2, sess_item)

            if s.get("room_type") == "practice" or not s.get("start_time"):
                time_txt = "Không giới hạn\n(Phòng luyện tập)"
            else:
                time_txt = f"Từ: {s['start_time']}\nĐến: {s['end_time']}"
            time_item = QTableWidgetItem(time_txt)
            time_item.setToolTip(time_txt)
            self.tbl_sessions.setItem(r, 3, time_item)

            self.tbl_sessions.setCellWidget(r, 4, self._make_badge_widget(label, fg, bg, min_w=92))
            self.tbl_sessions.setCellWidget(r, 5, self._make_session_actions(s["session_id"], s["status"]))

        fit_table_rows(self.tbl_sessions)

    def _make_session_actions(self, session_id: int, status: str) -> QWidget:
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
        cid = self.cb_course.currentData()
        if not cid:
            QMessageBox.warning(self, "Thiếu thông tin", "Bạn chưa được phân công môn học có chương.")
            return
        mode = self.cb_exam_mode.currentData() or "official"
        chapter_ids = ""
        if self.cb_scope.currentData() == "chapters":
            picked = [str(chk.property("chapter_id")) for chk in self._chapter_checks if chk.isChecked()]
            if not picked:
                QMessageBox.warning(self, "Chưa chọn chương", "Vui lòng chọn ít nhất 1 chương hoặc chuyển sang 'Toàn bộ môn học'.")
                return
            chapter_ids = ",".join(picked)
        dur = 0 if mode == "practice" else self.spin_dur.value()
        self._run_async(
            self.network.create_exam, self._on_mutation_done,
            int(cid), self.txt_exam_title.text(), dur,
            self.spin_qcount.value(), self.cb_exam_status.currentData(),
            mode, chapter_ids,
            self.spin_easy.value(), self.spin_medium.value(),
            self.spin_hard.value(), self.spin_very_hard.value(),
            self.chk_balance.isChecked(),
        )

    def _on_create_session(self):
        rid, eid = self.cb_room.currentData(), self.cb_exam.currentData()
        if not rid or not eid:
            QMessageBox.warning(self, "Thiếu thông tin", "Cần có ít nhất 1 phòng thi và 1 đề thi published phù hợp chế độ phòng.")
            return
        room_info = self._selected_room()
        is_practice = bool(room_info and room_info.get("type") == "practice")
        st = "" if is_practice else self.dt_start.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        en = "" if is_practice else self.dt_end.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        self._run_async(
            self.network.create_session, self._on_mutation_done,
            int(rid), int(eid), self.txt_session_name.text(), st, en,
        )

    def _on_change_status(self, session_id: int, new_status: str):
        self._run_async(self.network.update_session_status, self._on_mutation_done, session_id, new_status)

    def _on_mutation_done(self, res: dict):
        if not res.get("success"):
            QMessageBox.warning(self, "Thao tác thất bại", res.get("message", "Không thể thực hiện yêu cầu."))
            return
        if "exam_id" in res:
            self.txt_exam_title.clear()
        if "session_id" in res and "status" not in res:
            self.txt_session_name.clear()
        self.reload_all()

    def wait_for_request(self):
        for w in list(self._workers):
            w.wait()
