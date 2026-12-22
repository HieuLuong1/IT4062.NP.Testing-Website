"""Lịch sử và bài luyện tập chỉ đọc; dữ liệu lấy từ lượt đã nộp của chính sinh viên."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QScrollArea, QWidget, QPushButton
from ui.components.room_appearance import apply_room_theme, make_room_card


def show_practice_review(parent, result):
    """Dùng chung PracticeReviewDialog để thống nhất giao diện xem lại bài và lịch sử."""
    from ui.components.room_lobby import PracticeReviewDialog
    PracticeReviewDialog(result, parent).exec()


def choose_practice_attempt(parent, history):
    """Chọn lượt cũ; trả ID sau khi đóng dialog rồi mới gửi yêu cầu mạng."""
    dialog = QDialog(parent)
    dialog.setWindowTitle("Lịch sử luyện tập")
    dialog.resize(600, 450)
    apply_room_theme(dialog)
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("Các lượt đã nộp (mới nhất trước)"))
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    content = QWidget()
    rows = QVBoxLayout(content)
    selected = []
    for attempt in history:
        button = QPushButton(f"#{attempt['attempt_id']} • {attempt['submit_at']} • {attempt['score']:.2f}/10 — Xem bài")
        def pick(checked=False, attempt_id=attempt['attempt_id']):
            selected.append(attempt_id)
            dialog.accept()
        button.clicked.connect(pick)
        rows.addWidget(button)
    if len(history) == 20:
        older = QPushButton("Các lượt cũ hơn →")
        def next_page():
            selected.append(("older", history[-1]["attempt_id"]))
            dialog.accept()
        older.clicked.connect(next_page)
        rows.addWidget(older)
    if not history:
        rows.addWidget(QLabel("Không còn lượt đã nộp ở trang này."))
    rows.addStretch()
    scroll.setWidget(content)
    layout.addWidget(scroll)
    dialog.exec()
    return selected[0] if selected else None
