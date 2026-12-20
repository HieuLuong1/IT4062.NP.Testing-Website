"""Giao diện phần phòng thi theo mẫu card, bảng và badge của các panel Hiển."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QFrame, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget
from ui.theme import apply_theme, BASE_STYLE

ROOM_STYLE = """
QWidget[roomPanel="true"] { background: #f7f9fa; }
QFrame#roomCard, QFrame#roomForm, QFrame#joinRoomForm, QFrame#questionNavigator {
    background: white; border: 1px solid #e2e8f0; border-radius: 12px;
}
QLabel#roomFieldLabel { color: #475569; font-size: 12px; font-weight: 600; }
QLabel#roomSectionTitle { color: #1e3c72; font-size: 16px; font-weight: 700; }
QWidget[roomPanel="true"] QLineEdit {
    color: #1f2937; background: #fafafa; border: 1px solid #dcdcdc;
    border-radius: 6px; padding: 8px 12px; min-height: 20px; font-size: 13px;
}
QWidget[roomPanel="true"] QComboBox {
    color: #1f2937; background: #fafafa; border: 1px solid #dcdcdc;
    border-radius: 6px; padding: 8px 30px 8px 12px; min-height: 20px; font-size: 13px;
}
QWidget[roomPanel="true"] QComboBox::drop-down {
    subcontrol-origin: padding; subcontrol-position: top right;
    width: 28px; border: none; background: transparent;
}
QWidget[roomPanel="true"] QComboBox::down-arrow { image: none; width: 0; height: 0; }
QWidget[roomPanel="true"] QComboBox QAbstractItemView {
    background: white; color: #334155; border: 1px solid #e2e8f0;
    selection-background-color: #e8eef8; selection-color: #1e3c72;
}
QWidget[roomPanel="true"] QLineEdit:focus,
QWidget[roomPanel="true"] QComboBox:focus { border-color: #1e3c72; }
QWidget[roomPanel="true"] QLineEdit:disabled,
QWidget[roomPanel="true"] QComboBox:disabled { background: #f1f5f9; color: #94a3b8; }
QWidget[roomPanel="true"] QPushButton {
    font-size: 13px; min-height: 20px; padding: 8px 14px;
}
QTableWidget#roomTable {
    border: none; border-radius: 0; gridline-color: #f1f5f9;
    background: white; alternate-background-color: #f8fafc;
}
QTableWidget#roomTable::item { padding: 8px 10px; border-bottom: 1px solid #f1f5f9; }
QTableWidget#roomTable QHeaderView::section {
    background: #eef3fb; color: #1e3c72; border: none;
    border-bottom: 1px solid #e2e8f0; padding: 10px; font-size: 12px; font-weight: 600;
}
QTabBar#roomScopeTabs::tab {
    background: #f1f5f9; color: #334155; border: 1px solid #e2e8f0;
    border-radius: 6px; padding: 8px 16px; margin-right: 6px; font-size: 13px;
}
QTabBar#roomScopeTabs::tab:selected { background: #1e3c72; color: white; border-color: #1e3c72; }
QTabBar#roomScopeTabs::tab:hover:!selected { background: #e2e8f0; color: #1e3c72; }
"""

BADGE_COLORS = {
    "green": ("#166534", "#dcfce7"), "blue": ("#1e3c72", "#dbeafe"),
    "orange": ("#9a3412", "#ffedd5"), "red": ("#991b1b", "#fee2e2"),
    "gray": ("#475569", "#f1f5f9"),
}


class RoomSessionTable(QTableWidget):
    """Tên đề nhận phần chiều rộng còn lại; cửa sổ nhỏ thì cuộn ngang."""

    def __init__(self, rows, columns, parent=None):
        super().__init__(rows, columns, parent)
        self._fitting_columns = False
        self.horizontalHeader().geometriesChanged.connect(self._fit_exam_column)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_exam_column()

    def _fit_exam_column(self):
        if self._fitting_columns or self.columnCount() < 3:
            return
        self._fitting_columns = True
        try:
            # Không tính các cột đang ẩn ở vai trò sinh viên.
            other_width = sum(self.columnWidth(column) for column in range(self.columnCount())
                              if column != 2 and not self.isColumnHidden(column))
            width = max(220, self.viewport().width() - other_width)
            if self.columnWidth(2) != width:
                self.setColumnWidth(2, width)
        finally:
            self._fitting_columns = False


def apply_room_theme(widget):
    """Chỉ áp dụng cho màn hình thuộc phần phòng; không đổi style module khác."""
    apply_theme(widget)
    widget.setProperty("roomPanel", True)
    widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    widget.setStyleSheet(BASE_STYLE + ROOM_STYLE)


def make_room_card(margins=(10, 10, 10, 10)):
    card = QFrame()
    card.setObjectName("roomCard")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(*margins)
    layout.setSpacing(8)
    return card, layout


def style_room_table(table):
    """Giữ nguyên cột và dữ liệu, chỉ đổi cách trình bày bảng theo panel của Hiển."""
    table.setObjectName("roomTable")
    table.setShowGrid(False)
    table.setAlternatingRowColors(True)
    table.setWordWrap(True)
    table.setFocusPolicy(Qt.FocusPolicy.NoFocus)


def set_room_badge(table, row, column, text, tone="gray"):
    """Badge căn giữa, cập nhật tại chỗ để đồng hồ theo dõi không tạo widget mỗi giây."""
    # Giữ item để tính chiều rộng cột, nhưng chỉ vẽ chữ trên nhãn màu một lần.
    item = table.item(row, column)
    if item is not None:
        item.setForeground(QColor("transparent"))
    container = table.cellWidget(row, column)
    label = container.findChild(QLabel, "roomStatusBadge") if container is not None else None
    if label is None:
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(6, 6, 6, 6)
        label = QLabel()
        label.setObjectName("roomStatusBadge")
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setMargin(0)
        label.setIndent(0)
        layout.addWidget(label, alignment=Qt.AlignmentFlag.AlignCenter)
        table.setCellWidget(row, column, container)
    label.setText(text)
    label.setToolTip(text)
    if label.property("badgeTone") != tone:
        foreground, background = BADGE_COLORS[tone]
        label.setStyleSheet(f"color: {foreground}; background: {background}; "
                           "font-size: 12px; font-weight: 600; border: none; "
                           "border-radius: 10px; padding: 4px 10px;")
        label.setProperty("badgeTone", tone)
    # Đo sau khi áp dụng font/style; chừa cả padding để Qt không cắt hai đầu chữ.
    label.ensurePolished()
    metrics = label.fontMetrics()
    label.setFixedSize(metrics.horizontalAdvance(text) + 28, max(28, metrics.height() + 12))
    container.setMinimumSize(label.width() + 12, label.height() + 12)
    table.setRowHeight(row, max(table.rowHeight(row), container.minimumHeight()))
