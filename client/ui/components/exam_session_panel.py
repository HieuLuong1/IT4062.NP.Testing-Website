"""Giao diện Tạo Đề thi & Mở Ca thi dành cho Giảng viên.

Luồng phối hợp UI <-> Network:
    TeacherView (chọn tab Đề thi & Ca thi) -> ExamSessionPanel.activate()
      -> QuestionBankWorker (luồng phụ dùng chung) -> NetworkClient -> Server C (exam_manager.c)
      -> nhận tín hiệu completed(dict) -> hiển thị danh sách Đề / Ca và thao tác Mở/Đóng ca thi.
"""
from PyQt6.QtCore import Qt, QDateTime
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel, QComboBox, QLineEdit,
    QSpinBox, QDateTimeEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QMessageBox
)
from ui.theme import PRIMARY_BUTTON_STYLE
from workers.question_worker import QuestionBankWorker

STATUS_BADGE = {
    "draft": ("Bản nháp", "#475569"), "published": ("Sẵn sàng", "#166534"),
    "scheduled": ("Chờ mở", "#9a3412"), "running": ("Đang thi", "#166534"),
    "completed": ("Đã kết thúc", "#1e3c72"), "cancelled": ("Đã hủy", "#991b1b"),
}


class ExamSessionPanel(QWidget):
    """Bảng điều khiển giúp Giảng viên tạo Đề thi và mở/đóng Ca thi gắn vào Phòng thi."""

    def __init__(self, network, parent=None):
        """Khởi tạo 2 khối chức năng song song: Tạo & xem Đề thi (trái) và Tạo & mở Ca thi (phải).

        Args:
            network: Đối tượng NetworkClient đang kết nối tới Server.
            parent:  Widget cha (TeacherView).
        """
        super().__init__(parent)
        self.network = network
        self._workers = []

        root = QHBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(14)
        root.addWidget(self._build_exam_card(), 5)
        root.addWidget(self._build_session_card(), 7)

    @staticmethod
    def _make_card(title_text: str) -> tuple[QFrame, QVBoxLayout]:
        """Hàm phụ trợ dựng khung thẻ trắng tiêu chuẩn tránh lặp code style."""
        card = QFrame()
        card.setObjectName("card")
        box = QVBoxLayout(card)
        box.setContentsMargins(16, 14, 16, 14)
        box.setSpacing(10)
        lbl = QLabel(title_text)
        lbl.setStyleSheet("font-size: 16px; font-weight: 700; color: #1e3c72;")
        box.addWidget(lbl)
        return card, box

    @staticmethod
    def _make_table(headers: list[str]) -> QTableWidget:
        """Hàm phụ trợ dựng QTableWidget chỉ đọc, giãn đều các cột tiêu đề."""
        tbl = QTableWidget(0, len(headers))
        tbl.setHorizontalHeaderLabels(headers)
        tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        tbl.verticalHeader().setVisible(False)
        tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        return tbl

    def _build_exam_card(self) -> QFrame:
        """Dựng khối bên trái: Form tạo đề thi mới + bảng danh sách đề thi hiện có."""
        card, box = self._make_card("1. Tạo & Quản lý Đề thi")
        self.cb_course, self.txt_exam_title = QComboBox(), QLineEdit()
        self.txt_exam_title.setPlaceholderText("VD: Đề giữa kỳ Lập trình mạng")

        # Hàng cấu hình: Thời lượng (phút) + Số câu hỏi + Trạng thái đề
        cfg = QHBoxLayout()
        self.spin_dur, self.spin_qcount = QSpinBox(), QSpinBox()
        self.spin_dur.setRange(1, 300); self.spin_dur.setValue(30); self.spin_dur.setSuffix(" phút")
        self.spin_qcount.setRange(1, 200); self.spin_qcount.setValue(3); self.spin_qcount.setSuffix(" câu")
        self.cb_exam_status = QComboBox()
        self.cb_exam_status.addItem("Xuất bản (published)", "published")
        self.cb_exam_status.addItem("Bản nháp (draft)", "draft")
        cfg.addWidget(self.spin_dur); cfg.addWidget(self.spin_qcount); cfg.addWidget(self.cb_exam_status)

        btn_create_exam = QPushButton("+ Tạo đề thi")
        btn_create_exam.setStyleSheet(PRIMARY_BUTTON_STYLE)
        btn_create_exam.clicked.connect(self._on_create_exam)

        self.tbl_exams = self._make_table(["ID", "Môn học", "Tiêu đề đề thi", "Thời lượng / Số câu", "Trạng thái"])
        box.addWidget(QLabel("Môn học (từ ngân hàng câu hỏi của bạn):"))
        box.addWidget(self.cb_course)
        box.addWidget(self.txt_exam_title)
        box.addLayout(cfg)
        box.addWidget(btn_create_exam)
        box.addWidget(self.tbl_exams, 1)
        return card

    def _build_session_card(self) -> QFrame:
        """Dựng khối bên phải: Form tạo ca thi (gắn Phòng + Đề) + bảng Mở/Đóng ca thi."""
        card, box = self._make_card("2. Tạo & Mở Ca thi trong Phòng")

        # Hàng 1: Chọn Phòng thi của tôi & Đề thi đã xuất bản
        top = QHBoxLayout()
        self.cb_room, self.cb_exam = QComboBox(), QComboBox()
        top.addWidget(QLabel("Phòng:"), 0); top.addWidget(self.cb_room, 1)
        top.addWidget(QLabel("Đề (published):"), 0); top.addWidget(self.cb_exam, 1)

        # Hàng 2: Nhập Tên ca thi + Mốc Bắt đầu / Kết thúc
        self.txt_session_name = QLineEdit()
        self.txt_session_name.setPlaceholderText("VD: Ca thi sáng thứ 2 (08:00 - 09:00)")
        times = QHBoxLayout()
        now = QDateTime.currentDateTime()
        self.dt_start, self.dt_end = QDateTimeEdit(now), QDateTimeEdit(now.addSecs(3600))
        for dt in (self.dt_start, self.dt_end):
            dt.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
            dt.setCalendarPopup(True)
        btn_create_sess = QPushButton("+ Tạo ca thi")
        btn_create_sess.setStyleSheet(PRIMARY_BUTTON_STYLE)
        btn_create_sess.clicked.connect(self._on_create_session)
        btn_reload = QPushButton("Làm mới")
        btn_reload.clicked.connect(self.reload_all)
        times.addWidget(QLabel("Từ:")); times.addWidget(self.dt_start)
        times.addWidget(QLabel("Đến:")); times.addWidget(self.dt_end)
        times.addWidget(btn_create_sess); times.addWidget(btn_reload)

        self.tbl_sessions = self._make_table(["ID", "Phòng", "Ca thi & Đề", "Khung giờ", "Trạng thái", "Thao tác"])
        box.addLayout(top)
        box.addWidget(self.txt_session_name)
        box.addLayout(times)
        box.addWidget(self.tbl_sessions, 1)
        return card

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
        self.tbl_exams.setRowCount(len(exams))
        prev_exam = self.cb_exam.currentData()
        self.cb_exam.clear()
        for r, ex in enumerate(exams):
            label, color = STATUS_BADGE.get(ex["status"], (ex["status"], "#334155"))
            vals = [str(ex["exam_id"]), ex["course_name"], ex["title"],
                    f"{ex['duration_minute']}p / {ex['question_count']} câu (kho: {ex['bank_count']})", label]
            for c, txt in enumerate(vals):
                item = QTableWidgetItem(txt)
                if c == 4:
                    item.setForeground(QColor(color))
                self.tbl_exams.setItem(r, c, item)
            if ex["status"] == "published":
                self.cb_exam.addItem(f"#{ex['exam_id']} - {ex['title']} ({ex['question_count']} câu)", ex["exam_id"])
        if prev_exam is not None and (idx := self.cb_exam.findData(prev_exam)) >= 0:
            self.cb_exam.setCurrentIndex(idx)

    def _on_sessions_loaded(self, res: dict):
        """Hiển thị danh sách ca thi kèm nút thao tác Mở thi (running) / Đóng ca (completed) / Hủy."""
        if not res.get("success"):
            return
        sessions = res.get("sessions", [])
        self.tbl_sessions.setRowCount(len(sessions))
        for r, s in enumerate(sessions):
            label, color = STATUS_BADGE.get(s["status"], (s["status"], "#334155"))
            cells = [str(s["session_id"]), f"{s['room_code']} - {s['room_name']}",
                     f"{s['session_name']} (Đề #{s['exam_id']})", f"{s['start_time']} -> {s['end_time']}", label]
            for c, txt in enumerate(cells):
                item = QTableWidgetItem(txt)
                if c == 4:
                    item.setForeground(QColor(color))
                self.tbl_sessions.setItem(r, c, item)
            self.tbl_sessions.setCellWidget(r, 5, self._make_session_actions(s["session_id"], s["status"]))

    def _make_session_actions(self, session_id: int, status: str) -> QWidget:
        """Tạo widget nút chuyển trạng thái phù hợp với trạng thái hiện tại của ca thi."""
        box = QWidget()
        lay = QHBoxLayout(box)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(4)
        if status == "scheduled":
            b_open = QPushButton("Mở thi")
            b_open.setStyleSheet(PRIMARY_BUTTON_STYLE)
            b_open.clicked.connect(lambda: self._on_change_status(session_id, "running"))
            lay.addWidget(b_open)
        elif status == "running":
            b_done = QPushButton("Đóng ca")
            b_done.clicked.connect(lambda: self._on_change_status(session_id, "completed"))
            lay.addWidget(b_done)
        if status in ("scheduled", "running"):
            b_cancel = QPushButton("Hủy")
            b_cancel.clicked.connect(lambda: self._on_change_status(session_id, "cancelled"))
            lay.addWidget(b_cancel)
        else:
            lay.addWidget(QLabel("—"))
        return box

    def _on_create_exam(self):
        """Đọc form bên trái và gửi lệnh CREATE_EXAM lên Server."""
        cid = self.cb_course.currentData()
        if not cid:
            QMessageBox.warning(self, "Thiếu thông tin", "Bạn chưa được phân công môn học có chương.")
            return
        self._run_async(self.network.create_exam, self._on_mutation_done,
                        int(cid), self.txt_exam_title.text(), self.spin_dur.value(),
                        self.spin_qcount.value(), self.cb_exam_status.currentData())

    def _on_create_session(self):
        """Đọc form bên phải và gửi lệnh CREATE_SESSION lên Server."""
        rid, eid = self.cb_room.currentData(), self.cb_exam.currentData()
        if not rid or not eid:
            QMessageBox.warning(self, "Thiếu thông tin", "Cần có ít nhất 1 phòng thi và 1 đề thi trạng thái published.")
            return
        st = self.dt_start.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        en = self.dt_end.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        self._run_async(self.network.create_session, self._on_mutation_done,
                        int(rid), int(eid), self.txt_session_name.text(), st, en)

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
