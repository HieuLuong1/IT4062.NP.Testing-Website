"""Giao diện Quản trị viên: duyệt đăng ký, khóa/mở khóa tài khoản người dùng."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QMessageBox
)
from ui.components.custom_inputs import StyledLineEdit, PrimaryButton
from workers.admin_worker import AdminListWorker, AdminActionWorker


STATUS_META = {
    "pending": ("Chờ duyệt", "#92400e", "#fef3c7"),
    "approved": ("Đã duyệt", "#166534", "#dcfce7"),
    "blocked": ("Đã khóa", "#b91c1c", "#fee2e2"),
    "rejected": ("Từ chối", "#475569", "#e2e8f0"),
}

ROLE_LABELS = {
    "admin": "Quản trị viên",
    "teacher": "Giảng viên",
    "student": "Sinh viên",
}

FILTER_ACTIVE_STYLE = """
    QPushButton {
        background-color: #1e3c72;
        color: #ffffff;
        font-size: 13px;
        font-weight: 600;
        padding: 7px 14px;
        border-radius: 6px;
        border: none;
    }
"""

FILTER_IDLE_STYLE = """
    QPushButton {
        background-color: #f1f5f9;
        color: #334155;
        font-size: 13px;
        font-weight: 600;
        padding: 7px 14px;
        border-radius: 6px;
        border: 1px solid #e2e8f0;
    }
    QPushButton:hover {
        background-color: #e2e8f0;
        color: #1e3c72;
    }
"""


def _action_button_style(bg: str, hover: str) -> str:
    return f"""
        QPushButton {{
            background-color: {bg};
            color: #ffffff;
            font-size: 12px;
            font-weight: 600;
            padding: 5px 10px;
            border-radius: 5px;
            border: none;
        }}
        QPushButton:hover {{ background-color: {hover}; }}
        QPushButton:disabled {{ background-color: #cbd5e1; color: #f8fafc; }}
    """


class AdminView(QWidget):
    """Màn hình quản trị tài khoản người dùng dành cho Admin."""

    def __init__(self, network, user_info=None, parent=None):
        super().__init__(parent)
        self.network = network
        self.user_info = user_info or {}
        self.worker = None
        self._users = []
        self._current_filter = "all"
        self._reload_after_action = False

        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("adminView")
        self.setStyleSheet("QWidget#adminView { background-color: #f7f9fa; }")

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)

        # 1. Tiêu đề + 4 thẻ thống kê nhanh
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("QUẢN TRỊ TÀI KHOẢN")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1e3c72;")
        subtitle = QLabel("Phê duyệt yêu cầu đăng ký mới và quản lý trạng thái hoạt động của tài khoản.")
        subtitle.setStyleSheet("font-size: 13px; color: #64748b;")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()

        self.btn_refresh = PrimaryButton("Làm mới")
        self.btn_refresh.setFixedHeight(38)
        self.btn_refresh.setStyleSheet(self.btn_refresh.styleSheet() + """
            QPushButton { padding: 7px 18px; font-size: 13px; }
            QPushButton:disabled { background-color: #a7b6cd; color: #ffffff; }
        """)
        self.btn_refresh.clicked.connect(self.load_users)
        header.addWidget(self.btn_refresh)
        root.addLayout(header)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)
        self.stat_total = self._make_stat_card("Tổng tài khoản", "0", "#1e3c72")
        self.stat_pending = self._make_stat_card("Chờ duyệt", "0", "#b45309")
        self.stat_approved = self._make_stat_card("Đang hoạt động", "0", "#15803d")
        self.stat_locked = self._make_stat_card("Đã khóa / Từ chối", "0", "#b91c1c")
        for card, _ in (self.stat_total, self.stat_pending, self.stat_approved, self.stat_locked):
            stats_row.addWidget(card)
        root.addLayout(stats_row)

        # 2. Thanh lọc trạng thái + ô tìm kiếm
        toolbar_card = QFrame()
        toolbar_card.setObjectName("adminCard")
        toolbar_card.setStyleSheet("""
            QFrame#adminCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 10px;
            }
        """)
        toolbar = QHBoxLayout(toolbar_card)
        toolbar.setContentsMargins(14, 10, 14, 10)
        toolbar.setSpacing(8)

        self.filter_buttons = {}
        for key, label in (
            ("all", "Tất cả"),
            ("pending", "Chờ duyệt"),
            ("approved", "Đã duyệt"),
            ("blocked", "Đã khóa"),
            ("rejected", "Từ chối"),
        ):
            btn = QPushButton(label)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, k=key: self._set_filter(k))
            self.filter_buttons[key] = btn
            toolbar.addWidget(btn)

        toolbar.addStretch()
        self.search_input = StyledLineEdit("Tìm theo email hoặc họ tên...")
        self.search_input.setFixedWidth(260)
        self.search_input.setStyleSheet(self.search_input.styleSheet() + "QLineEdit { padding: 7px 12px; font-size: 13px; }")
        self.search_input.textChanged.connect(self._render_table)
        toolbar.addWidget(self.search_input)
        root.addWidget(toolbar_card)

        # 3. Thông báo trạng thái
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("font-size: 13px; color: #64748b;")
        root.addWidget(self.status_label)

        # 4. Bảng danh sách tài khoản
        table_card = QFrame()
        table_card.setObjectName("adminTableCard")
        table_card.setStyleSheet("""
            QFrame#adminTableCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 12px;
            }
        """)
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(12, 12, 12, 12)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels([
            "ID", "Email", "Họ và tên", "Vai trò", "Trạng thái", "Ngày tạo", "Thao tác"
        ])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setStyleSheet("""
            QTableWidget {
                background-color: #ffffff;
                alternate-background-color: #f8fafc;
                border: none;
                font-size: 13px;
                color: #1f2937;
            }
            QHeaderView::section {
                background-color: #f1f5f9;
                color: #334155;
                font-weight: bold;
                font-size: 13px;
                padding: 10px 8px;
                border: none;
                border-bottom: 1px solid #e2e8f0;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #f1f5f9;
            }
        """)

        header_view = self.table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header_view.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header_view.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(6, 170)

        table_layout.addWidget(self.table)
        root.addWidget(table_card, 1)

        self._update_filter_styles()

    def _make_stat_card(self, title: str, value: str, accent: str):
        card = QFrame()
        card.setObjectName("statCard")
        card.setStyleSheet("""
            QFrame#statCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 10px;
            }
        """)
        box = QVBoxLayout(card)
        box.setContentsMargins(16, 12, 16, 12)
        box.setSpacing(4)
        lbl_title = QLabel(title)
        lbl_title.setStyleSheet("font-size: 12px; color: #64748b; font-weight: 600;")
        lbl_val = QLabel(value)
        lbl_val.setStyleSheet(f"font-size: 22px; color: {accent}; font-weight: bold;")
        box.addWidget(lbl_title)
        box.addWidget(lbl_val)
        return card, lbl_val

    def _update_filter_styles(self):
        for key, btn in self.filter_buttons.items():
            btn.setStyleSheet(FILTER_ACTIVE_STYLE if key == self._current_filter else FILTER_IDLE_STYLE)

    def _set_filter(self, filter_key: str):
        self._current_filter = filter_key
        self._update_filter_styles()
        self._render_table()

    def _set_busy(self, busy: bool, message: str = ""):
        self.btn_refresh.setEnabled(not busy)
        if message:
            self.status_label.setStyleSheet("font-size: 13px; color: #64748b;")
            self.status_label.setText(message)

    def load_users(self):
        """Tải toàn bộ danh sách tài khoản để đồng bộ cả bảng lẫn thẻ thống kê."""
        if self.worker is not None:
            return
        if self.network is None:
            self.status_label.setStyleSheet("font-size: 13px; color: #b91c1c;")
            self.status_label.setText("Chưa có kết nối mạng tới Server.")
            return
        self._set_busy(True, "Đang tải danh sách tài khoản từ Server...")
        self.worker = AdminListWorker(self.network, "all", self)
        self.worker.completed.connect(self._on_list_loaded)
        self.worker.finished.connect(self._cleanup_worker)
        self.worker.start()

    def _on_list_loaded(self, result: dict):
        if result.get("success"):
            self._users = result.get("users", [])
            self._update_stats()
            self._render_table()
            self.status_label.setStyleSheet("font-size: 13px; color: #166534;")
            self.status_label.setText(f"Đã đồng bộ {len(self._users)} tài khoản từ hệ thống.")
        else:
            self.status_label.setStyleSheet("font-size: 13px; color: #b91c1c;")
            self.status_label.setText(result.get("message", "Không tải được danh sách tài khoản."))

    def _update_stats(self):
        total = len(self._users)
        pending = sum(1 for u in self._users if u.get("status") == "pending")
        approved = sum(1 for u in self._users if u.get("status") == "approved")
        locked = sum(1 for u in self._users if u.get("status") in ("blocked", "rejected"))
        self.stat_total[1].setText(str(total))
        self.stat_pending[1].setText(str(pending))
        self.stat_approved[1].setText(str(approved))
        self.stat_locked[1].setText(str(locked))

    def _render_table(self):
        keyword = self.search_input.text().strip().lower()
        filtered = []
        for u in self._users:
            if self._current_filter != "all" and u.get("status") != self._current_filter:
                continue
            if keyword and keyword not in u.get("email", "").lower() and keyword not in u.get("fullname", "").lower():
                continue
            filtered.append(u)

        self.table.setRowCount(len(filtered))
        current_uid = self.user_info.get("user_id", 0)
        current_email = (self.user_info.get("email") or "").lower()

        for row, user in enumerate(filtered):
            self.table.setRowHeight(row, 46)
            uid = user["user_id"]
            email = user["email"]
            status = user["status"]
            role = user["role"]

            id_item = QTableWidgetItem(str(uid))
            id_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 0, id_item)
            self.table.setItem(row, 1, QTableWidgetItem(email))
            self.table.setItem(row, 2, QTableWidgetItem(user["fullname"]))

            role_item = QTableWidgetItem(ROLE_LABELS.get(role, role))
            role_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 3, role_item)

            # Badge trạng thái
            status_text, fg, bg = STATUS_META.get(status, (status, "#334155", "#f1f5f9"))
            badge = QLabel(status_text)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setStyleSheet(f"""
                background-color: {bg}; color: {fg};
                font-size: 12px; font-weight: 600;
                border-radius: 10px; padding: 3px 10px;
            """)
            badge_wrap = QWidget()
            badge_layout = QHBoxLayout(badge_wrap)
            badge_layout.setContentsMargins(6, 4, 6, 4)
            badge_layout.addWidget(badge, alignment=Qt.AlignmentFlag.AlignCenter)
            self.table.setCellWidget(row, 4, badge_wrap)

            date_item = QTableWidgetItem(user.get("created_at", ""))
            date_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row, 5, date_item)

            # Nút thao tác theo trạng thái
            actions_widget = QWidget()
            actions_layout = QHBoxLayout(actions_widget)
            actions_layout.setContentsMargins(6, 4, 6, 4)
            actions_layout.setSpacing(6)

            is_self = (uid == current_uid) or (current_email and email.lower() == current_email)
            if is_self:
                lbl_self = QLabel("Tài khoản hiện tại")
                lbl_self.setStyleSheet("color: #94a3b8; font-size: 12px; font-style: italic;")
                actions_layout.addWidget(lbl_self, alignment=Qt.AlignmentFlag.AlignCenter)
            elif status == "pending":
                btn_approve = QPushButton("Duyệt")
                btn_approve.setCursor(Qt.CursorShape.PointingHandCursor)
                btn_approve.setStyleSheet(_action_button_style("#16a34a", "#15803d"))
                btn_approve.clicked.connect(lambda _c=False, u=user: self._run_action("ADMIN_APPROVE", u))
                btn_reject = QPushButton("Từ chối")
                btn_reject.setCursor(Qt.CursorShape.PointingHandCursor)
                btn_reject.setStyleSheet(_action_button_style("#dc2626", "#b91c1c"))
                btn_reject.clicked.connect(lambda _c=False, u=user: self._run_action("ADMIN_REJECT", u))
                actions_layout.addWidget(btn_approve)
                actions_layout.addWidget(btn_reject)
            elif status == "approved":
                btn_lock = QPushButton("Khóa")
                btn_lock.setCursor(Qt.CursorShape.PointingHandCursor)
                btn_lock.setStyleSheet(_action_button_style("#dc2626", "#b91c1c"))
                btn_lock.clicked.connect(lambda _c=False, u=user: self._run_action("ADMIN_LOCK", u))
                actions_layout.addWidget(btn_lock)
            else:
                btn_unlock = QPushButton("Mở khóa")
                btn_unlock.setCursor(Qt.CursorShape.PointingHandCursor)
                btn_unlock.setStyleSheet(_action_button_style("#2563eb", "#1d4ed8"))
                btn_unlock.clicked.connect(lambda _c=False, u=user: self._run_action("ADMIN_UNLOCK", u))
                actions_layout.addWidget(btn_unlock)

            self.table.setCellWidget(row, 6, actions_widget)

    def _run_action(self, action: str, user: dict):
        if self.worker is not None:
            return
        if action in ("ADMIN_LOCK", "ADMIN_REJECT"):
            verb = "khóa" if action == "ADMIN_LOCK" else "từ chối"
            ans = QMessageBox.question(
                self,
                "Xác nhận thao tác",
                f"Bạn có chắc muốn {verb} tài khoản {user['email']}?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                return

        self._set_busy(True, f"Đang xử lý yêu cầu cho {user['email']}...")
        self.worker = AdminActionWorker(self.network, action, user["user_id"], self)
        self.worker.completed.connect(self._on_action_done)
        self.worker.finished.connect(self._cleanup_worker)
        self.worker.start()

    def _on_action_done(self, result: dict):
        self._reload_after_action = bool(result.get("success"))
        if result.get("success"):
            self.status_label.setStyleSheet("font-size: 13px; color: #166534;")
            self.status_label.setText(result.get("message", "Thao tác thành công."))
        else:
            self.status_label.setStyleSheet("font-size: 13px; color: #b91c1c;")
            self.status_label.setText(result.get("message", "Thao tác thất bại."))

    def _cleanup_worker(self):
        if self.worker is not None:
            should_reload = isinstance(self.worker, AdminActionWorker) and self._reload_after_action
            self._reload_after_action = False
            self.worker.deleteLater()
            self.worker = None
            self._set_busy(False)
            if should_reload:
                self.load_users()

    def wait_for_request(self):
        """Chờ worker kết thúc trước khi đóng cửa sổ."""
        if self.worker is not None:
            self.worker.wait()
