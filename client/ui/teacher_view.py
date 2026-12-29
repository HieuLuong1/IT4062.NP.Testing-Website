from ui.theme import apply_theme, PRIMARY_BUTTON_STYLE
import os
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFrame, QScrollArea,
    QTabWidget, QComboBox, QPushButton, QLabel, QTableWidget,
    QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from ui.components.room_form import RoomForm
from ui.components.teacher_rooms import TeacherRooms
from ui.components.question_bank_panel import QuestionBankPanel
from ui.components.exam_session_panel import ExamSessionPanel
from workers.create_room_worker import CreateRoomWorker
from workers.stats_worker import LoadRoomsStatsWorker, LoadRoomDetailWorker


class TeacherView(QWidget):
    def __init__(self, network, parent=None, auto_load=True):
        super().__init__(parent)
        self.network = network
        self.worker = None          # Giữ luồng phụ tạo phòng (None = chưa có yêu cầu nào đang chạy)
        self.rooms_worker = None
        self.detail_worker = None
        self.current_detail = None

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("teacherView")
        apply_theme(self)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 12, 16, 16)
        main_layout.setSpacing(10)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("teacherTabs")
        self.tabs.setUsesScrollButtons(True)
        tab_bar = self.tabs.tabBar()
        tab_bar.setExpanding(False)
        tab_bar.setElideMode(Qt.TextElideMode.ElideNone)
        tab_bar.setDrawBase(False)
        self.tabs.setStyleSheet("""
            QTabWidget#teacherTabs::tab-bar {
                alignment: left;
            }
            QTabWidget#teacherTabs > QTabBar::tab {
                padding: 9px 15px;
                margin-right: 4px;
            }
        """)
        main_layout.addWidget(self.tabs)

        tab_create = QWidget()
        create_layout = QVBoxLayout(tab_create)
        create_layout.setContentsMargins(12, 12, 12, 12)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: #f7f9fa; }")
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        scroll.setWidget(content)
        create_layout.addWidget(scroll, 1)

        # ==================
        # Khởi tạo form tạo phòng và nối "chuông báo" create_requested -> hàm _create_room
        self.form = RoomForm()
        self.form.create_requested.connect(self._create_room)  # Bấm nút "Tạo phòng" trong RoomForm -> chạy _create_room()
        content_layout.addWidget(self.form)
        content_layout.addStretch()

        self.browser = TeacherRooms(network)
        self.tabs.addTab(self.browser, "Phòng của tôi")
        self.tabs.addTab(tab_create, "Tạo phòng thi")

        self.tab_stats = self._build_stats_tab()
        self.tabs.addTab(self.tab_stats, "Thống kê && Xuất kết quả")
        self.question_bank = QuestionBankPanel(network)
        self.tabs.addTab(self.question_bank, "Ngân hàng câu hỏi")
        self.exam_sessions = ExamSessionPanel(network)
        self.tabs.addTab(self.exam_sessions, "Đề thi && Ca thi")
        self.tabs.currentChanged.connect(self._on_tab_changed) # Kết nối khi bấm vào các nút trên
        # Chỉ nối điều hướng vào các widget/API sẵn có của hai tab.
        self._pending_session_room = None
        self._pending_stats_code = None
        self._stats_waiting_worker = None
        self.browser.create_session_requested.connect(self._navigate_create_session)
        self.browser.room_stats_requested.connect(self._navigate_room_stats)
        self.exam_sessions.cb_room.model().rowsInserted.connect(
            lambda *_: QTimer.singleShot(0, self._select_session_room))
        if auto_load:
            QTimer.singleShot(0, self.browser.activate)

    def _build_stats_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        top_bar = QHBoxLayout()
        top_bar.addWidget(QLabel("Chọn phòng thi:"))

        self.room_combo = QComboBox()
        self.room_combo.setMinimumWidth(340)
        self.room_combo.currentIndexChanged.connect(self._on_room_selected) # Gọi đến hàm on_room_selected
        top_bar.addWidget(self.room_combo)

        top_bar.addWidget(QLabel("Lọc ca thi:"))
        self.session_combo = QComboBox()
        self.session_combo.setMinimumWidth(200)
        self.session_combo.addItem("Tất cả các ca", None)
        self.session_combo.currentIndexChanged.connect(self._apply_session_filter)
        top_bar.addWidget(self.session_combo)

        self.btn_refresh = QPushButton("Làm mới")
        self.btn_refresh.clicked.connect(self._load_rooms_list)
        top_bar.addWidget(self.btn_refresh)

        top_bar.addStretch()

        self.btn_export_csv = QPushButton("Xuất CSV (2 bảng)")
        self.btn_export_csv.setStyleSheet(PRIMARY_BUTTON_STYLE)
        self.btn_export_csv.clicked.connect(self._export_csv)
        top_bar.addWidget(self.btn_export_csv)

        self.btn_export_png = QPushButton("Lưu ảnh đồ thị (.png)")
        self.btn_export_png.setStyleSheet(PRIMARY_BUTTON_STYLE)
        self.btn_export_png.clicked.connect(self._export_chart_png)
        top_bar.addWidget(self.btn_export_png)

        layout.addLayout(top_bar)

        summary_bar = QHBoxLayout()
        self.lbl_summary = QLabel("Chưa có dữ liệu phòng thi.")
        self.lbl_summary.setStyleSheet("font-size: 13px; font-weight: 600; color: #1e293b; background: #ffffff; padding: 10px 14px; border: 1px solid #e2e8f0; border-radius: 6px;")
        summary_bar.addWidget(self.lbl_summary)
        layout.addLayout(summary_bar)

        body = QHBoxLayout()
        body.setSpacing(14)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            "Ca thi", "Họ tên", "Email", "Số câu đúng", "Điểm", "Vi phạm", "Trạng thái"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        body.addWidget(self.table, 3)

        chart_box = QFrame()
        chart_box.setStyleSheet("background: #ffffff; border: 1px solid #e2e8f0; border-radius: 6px;")
        chart_layout = QVBoxLayout(chart_box)
        self.figure = Figure(figsize=(4.5, 3.6), dpi=100)
        self.canvas = FigureCanvas(self.figure)
        chart_layout.addWidget(self.canvas)
        body.addWidget(chart_box, 2)

        layout.addLayout(body, 1)
        self._draw_score_chart([])
        return page

    def _on_tab_changed(self, index: int):
        if index == 0:
            self.browser.activate()
        else:
            self.browser.deactivate()
        if index == 2 and self.room_combo.count() == 0:
            self._load_rooms_list()
        if index == 3:
            self.question_bank.activate()
        else:
            self.question_bank.deactivate()
        if index == 4:
            self.exam_sessions.activate()

    def _load_rooms_list(self):
        if self.network is None or self.rooms_worker is not None:
            return
        self.btn_refresh.setEnabled(False)
        self.rooms_worker = LoadRoomsStatsWorker(self.network, self)
        self.rooms_worker.completed.connect(self._on_rooms_loaded)
        self.rooms_worker.finished.connect(self._clear_rooms_worker)
        self.rooms_worker.start()

    def _on_rooms_loaded(self, res: dict):
        self.room_combo.blockSignals(True)
        self.room_combo.clear()
        seen_codes = set()
        if res.get("success"):
            for r in res.get("rooms", []):
                code = r["room_code"]
                if code in seen_codes:
                    continue
                seen_codes.add(code)
                self.room_combo.addItem(f"{code} - {r['room_name']}", r)
        else:
            QMessageBox.warning(self, "Thông báo", res.get("message", "Không tải được danh sách phòng."))
        self.room_combo.blockSignals(False)
        if self.room_combo.count() > 0:
            self._on_room_selected(0)

    def _on_room_selected(self, index: int):
        room_data = self.room_combo.itemData(index)
        if not room_data or self.network is None or self.detail_worker is not None:
            return
        self.detail_worker = LoadRoomDetailWorker(self.network, room_data["room_code"], self) # Với mã code truyền vào, ta gọi đến hàm network để gửi tin nhắn
        self.detail_worker.completed.connect(self._on_room_detail_loaded) 
        self.detail_worker.finished.connect(self._clear_detail_worker)
        self.detail_worker.start()

    def _on_room_detail_loaded(self, res: dict):
        if not res.get("success"):
            QMessageBox.warning(self, "Lỗi", res.get("message", "Không tải được dữ liệu phòng."))
            return

        self.current_detail = res
        records = res.get("records", [])

        # Nạp danh sách ca thi duy nhất vào dropdown lọc
        self.session_combo.blockSignals(True)
        self.session_combo.clear()
        self.session_combo.addItem("Tất cả các ca", None)
        seen_sessions = set()
        for rec in records:
            s_id = rec.get("session_id")
            s_name = rec.get("session_name", "")
            key = s_id if s_id is not None else s_name
            if key not in seen_sessions:
                seen_sessions.add(key)
                self.session_combo.addItem(s_name, key)
        self.session_combo.blockSignals(False)

        self._apply_session_filter()

    def _apply_session_filter(self):
        if not self.current_detail:
            return
        all_records = self.current_detail.get("records", [])
        selected_key = self.session_combo.currentData()

        if selected_key is None:
            records = all_records
        else:
            records = [
                r for r in all_records
                if (r.get("session_id") if r.get("session_id") is not None else r.get("session_name", "")) == selected_key
            ]

        self.table.setRowCount(len(records))
        submitted_scores = []

        for row_idx, rec in enumerate(records):
            self.table.setItem(row_idx, 0, QTableWidgetItem(rec["session_name"]))
            self.table.setItem(row_idx, 1, QTableWidgetItem(rec["fullname"]))
            self.table.setItem(row_idx, 2, QTableWidgetItem(rec["email"]))
            self.table.setItem(row_idx, 3, QTableWidgetItem(f"{rec['correct_count']}/{rec['question_count']}"))
            self.table.setItem(row_idx, 4, QTableWidgetItem(f"{rec['score']:.2f}"))
            self.table.setItem(row_idx, 5, QTableWidgetItem(str(rec["violation_count"])))
            self.table.setItem(row_idx, 6, QTableWidgetItem(rec["status"]))
            if rec["status"] == "submitted":
                submitted_scores.append(rec["score"])

        if submitted_scores:
            avg_s = sum(submitted_scores) / len(submitted_scores)
            max_s = max(submitted_scores)
            min_s = min(submitted_scores)
            self.lbl_summary.setText(
                f"Đã nộp: {len(submitted_scores)}/{len(records)} lượt   |   "
                f"Điểm TB: {avg_s:.2f}   |   Cao nhất: {max_s:.2f}   |   Thấp nhất: {min_s:.2f}"
            )
        else:
            self.lbl_summary.setText(f"Tổng lượt thi: {len(records)} (Chưa có bài nộp)")

        self._draw_score_chart(submitted_scores)

    def _draw_score_chart(self, scores: list[float]):
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        bins = ["0 - <4", "4 - <5.5", "5.5 - <7", "7 - <8.5", "8.5 - 10"]
        counts = [0, 0, 0, 0, 0]
        for s in scores:
            if s < 4.0:
                counts[0] += 1
            elif s < 5.5:
                counts[1] += 1
            elif s < 7.0:
                counts[2] += 1
            elif s < 8.5:
                counts[3] += 1
            else:
                counts[4] += 1

        bars = ax.bar(bins, counts, color="#1e3c72", width=0.55)
        ax.set_title("Phổ điểm phòng thi", fontsize=11, fontweight="bold")
        ax.set_xlabel("Khoảng điểm", fontsize=9)
        ax.set_ylabel("Số sinh viên", fontsize=9)
        ax.yaxis.get_major_locator().set_params(integer=True)
        ax.grid(axis="y", linestyle="--", alpha=0.4)

        for bar, val in zip(bars, counts):
            if val > 0:
                ax.text(bar.get_x() + bar.get_width() / 2, val + 0.05, str(val),
                        ha="center", va="bottom", fontsize=9, fontweight="bold")

        self.figure.tight_layout()
        self.canvas.draw()

    def _export_csv(self):
        if not self.current_detail:
            QMessageBox.information(self, "Thông báo", "Chưa có dữ liệu phòng thi để xuất.")
            return
        room_data = self.room_combo.currentData()
        room_code = room_data["room_code"] if room_data else "phong_thi"

        default_path = os.path.join(os.path.expanduser("~"), "Downloads", f"{room_code}_ket_qua.csv")
        path, _ = QFileDialog.getSaveFileName(
            self, "Lưu báo cáo kết quả thi", default_path, "CSV Files (*.csv)"
        )
        if not path:
            return

        max_q = self.current_detail.get("max_question_count", 0)
        records = self.current_detail.get("records", [])
        self.network.save_room_detail_csv(path, max_q, records)
        QMessageBox.information(self, "Thành công", f"Đã xuất báo cáo CSV tại:\n{path}")

    def _export_chart_png(self):
        room_data = self.room_combo.currentData()
        room_code = room_data["room_code"] if room_data else "phong_thi"
        default_path = os.path.join(os.path.expanduser("~"), "Downloads", f"{room_code}_pho_diem.png")
        path, _ = QFileDialog.getSaveFileName(
            self, "Lưu ảnh đồ thị phổ điểm", default_path, "PNG Images (*.png)"
        )
        if not path:
            return
        self.figure.savefig(path, dpi=150)
        QMessageBox.information(self, "Thành công", f"Đã lưu ảnh đồ thị tại:\n{path}")

    def _clear_rooms_worker(self):
        if self.rooms_worker is not None:
            self.rooms_worker.deleteLater()
            self.rooms_worker = None
        self.btn_refresh.setEnabled(True)

    def _clear_detail_worker(self):
        if self.detail_worker is not None:
            self.detail_worker.deleteLater()
            self.detail_worker = None

    def _navigate_create_session(self, room_id):
        """Mở tab của Hiển và chọn phòng bằng ID; giữ nguyên luồng tạo/mở kíp."""
        self._pending_session_room = room_id
        self.exam_sessions._switch_page(1)
        self.tabs.setCurrentWidget(self.exam_sessions)
        self._select_session_room()
        self.exam_sessions.txt_session_name.setFocus()

    def _select_session_room(self):
        """Chờ dropdown tải xong; không chọn theo tên vì tên phòng có thể trùng."""
        if self._pending_session_room is None:
            return
        if self.tabs.currentWidget() is not self.exam_sessions:
            self._pending_session_room = None
            return
        combo = self.exam_sessions.cb_room
        index = combo.findData(self._pending_session_room)
        if index >= 0:
            combo.setCurrentIndex(index)
            self._pending_session_room = None

    def _navigate_room_stats(self, room_code):
        """Đi đến thống kê của phòng; các hàm tải/chấm/xuất của Hiếu giữ nguyên."""
        self._pending_stats_code = room_code
        self.tabs.setCurrentWidget(self.tab_stats)
        if self.rooms_worker is None:
            self._load_rooms_list()
        self._select_stats_room()

    def _select_stats_room(self):
        """Đợi yêu cầu cũ dọn xong rồi chọn phòng, tránh bỏ qua vì detail_worker bận."""
        if self._pending_stats_code is None:
            return
        if self.tabs.currentWidget() is not self.tab_stats:
            self._pending_stats_code = None
            return
        worker = self.rooms_worker or self.detail_worker
        if worker is not None:
            if self._stats_waiting_worker is not worker:
                self._stats_waiting_worker = worker
                worker.finished.connect(self._resume_stats_navigation)
            # Worker có thể vừa phát finished trước khi nối signal điều hướng.
            if worker.isFinished():
                QTimer.singleShot(0, self._select_stats_room)
            return
        code = self._pending_stats_code
        self._pending_stats_code = None
        for index in range(self.room_combo.count()):
            data = self.room_combo.itemData(index)
            if data and data.get("room_code") == code:
                # Đổi lựa chọn gọi đúng handler hiện có; dữ liệu vừa được tải lại ở trên.
                if self.room_combo.currentIndex() == index:
                    self._on_room_selected(index)
                else:
                    self.room_combo.setCurrentIndex(index)
                return
        QMessageBox.information(self, "Thống kê phòng", "Chưa tải được phòng này trong danh sách thống kê.")

    def _resume_stats_navigation(self):
        self._stats_waiting_worker = None
        # Các callback dọn worker hiện có chạy xong trước lượt điều hướng tiếp theo.
        QTimer.singleShot(0, self._select_stats_room)

    def _create_room(self):
        """Chụp form và gửi yêu cầu tạo phòng ở luồng phụ."""
        if self.worker is not None:
            return
        if self.network is None:
            self.form.show_result({"success": False, "message": "Chưa có kết nối mạng."})
            return
        self._room_values = self.form.get_values()
        self.form.set_busy(True)
        self.worker = CreateRoomWorker(self.network, **self._room_values, parent=self)
        self.worker.completed.connect(self._show_result)
        self.worker.finished.connect(self._finish_request)
        self.worker.start()

    def _show_result(self, result):
        """Form lo hiển thị; view chỉ chuyển kết quả và cấu hình đã gửi."""
        self.form.show_result(result, self._room_values)

    def _finish_request(self):
        """Dọn worker rồi mở form và cập nhật danh sách phòng."""
        self.worker.deleteLater()
        self.worker = None
        self.form.set_busy(False)
        self.browser.reload_rooms()

    def wait_for_request(self):
        self.browser.wait_for_request()
        self.question_bank.wait_for_request()
        self.exam_sessions.wait_for_request()
        if self.worker is not None:
            self.worker.wait()  # Chờ luồng phụ tạo phòng chạy xong trước khi đóng view
        if self.rooms_worker is not None:
            self.rooms_worker.wait()
        if self.detail_worker is not None:
            self.detail_worker.wait()