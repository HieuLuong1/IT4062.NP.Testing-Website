"""Lịch sử và bài luyện tập chỉ đọc; dữ liệu lấy từ lượt đã nộp của chính sinh viên."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QScrollArea, QWidget, QPushButton
from ui.components.room_appearance import apply_room_theme, make_room_card


def show_practice_review(parent, result):
    """Hiển thị bản chụp khi nộp bài, không tạo lại các ô nhập có thể sửa."""
    dialog = QDialog(parent)
    dialog.setWindowTitle("Kết quả luyện tập")
    dialog.resize(760, 600)
    apply_room_theme(dialog)
    layout = QVBoxLayout(dialog)
    title = QLabel(f"{result['session_name']} — {result['score']:.2f}/10")
    title.setTextFormat(Qt.TextFormat.PlainText)
    title.setWordWrap(True)
    layout.addWidget(title)
    layout.addWidget(QLabel(f"Lượt #{result['attempt_id']} • Nộp lúc: {result['submit_at']}"))
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    content = QWidget()
    body = QVBoxLayout(content)
    for number, question in enumerate(result.get("review") or [], 1):
        card, column = make_room_card()
        lines = [f"Câu {number}. {question['content']}",
                 "Đúng" if question['is_correct'] else "Sai / Chưa trả lời"]
        if question['options']:
            for option in question['options']:
                marks = []
                if option['selected']:
                    marks.append("Bạn đã chọn")
                if option['is_correct']:
                    marks.append("Đáp án đúng")
                suffix = f" ({'; '.join(marks)})" if marks else ""
                lines.append(f"• {option['content']}{suffix}")
        else:
            lines.append(f"Bạn điền: {question['answer_text'] or '(Chưa điền)'}")
            lines.append("Đáp án đúng: " + "; ".join(question['correct_texts']))
        label = QLabel("\n".join(lines))
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        label.setWordWrap(True)
        column.addWidget(label)
        body.addWidget(card)
    body.addStretch()
    scroll.setWidget(content)
    layout.addWidget(scroll)
    close = QPushButton("Đóng")
    close.clicked.connect(dialog.accept)
    layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)
    dialog.exec()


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
