"""Các control phụ trợ cho panel giảng viên, vẽ mũi tên dropdown sắc nét bằng QPainter."""
from PyQt6.QtCore import Qt, QPointF, QObject, QEvent, QTimer
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QComboBox, QDateTimeEdit, QSpinBox, QTableWidget


def _draw_chevron_box(widget, border_color="#e2e8f0", bg_color="#f1f5f9", arrow_color="#475569"):
    """Vẽ vùng nút drop-down bên phải và mũi tên chữ V mượt mà trên QComboBox/QDateTimeEdit."""
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    btn_w = 28
    rect = widget.rect()
    x0 = rect.width() - btn_w
    # Vẽ nền nhẹ bên phải và vạch ngăn tinh tế
    painter.fillRect(x0 + 1, 2, btn_w - 3, rect.height() - 4, QColor(bg_color))
    painter.setPen(QPen(QColor(border_color), 1))
    painter.drawLine(x0, 3, x0, rect.height() - 4)

    # Vẽ chevron hướng xuống (2 nét tạo chữ V)
    cx = x0 + btn_w / 2.0
    cy = rect.height() / 2.0
    pen = QPen(QColor(arrow_color if widget.isEnabled() else "#94a3b8"), 1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.drawPolyline([
        QPointF(cx - 4.5, cy - 2.0),
        QPointF(cx, cy + 2.5),
        QPointF(cx + 4.5, cy - 2.0),
    ])


class CleanComboBox(QComboBox):
    """QComboBox giữ nguyên style QSS chung nhưng luôn hiển thị mũi tên chevron rõ nét."""

    def paintEvent(self, event):
        super().paintEvent(event)
        _draw_chevron_box(self)


class CleanDateTimeEdit(QDateTimeEdit):
    """QDateTimeEdit giữ nguyên calendar popup nhưng hiển thị mũi tên chevron sắc nét."""

    def paintEvent(self, event):
        super().paintEvent(event)
        _draw_chevron_box(self)


class CleanSpinBox(QSpinBox):
    """QSpinBox vẽ cặp chevron lên/xuống rõ nét thay thế phần nút bị QSS làm phẳng."""

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        btn_w = 22
        rect = self.rect()
        x0 = rect.width() - btn_w
        mid_y = rect.height() / 2.0
        painter.setPen(QPen(QColor("#e2e8f0"), 1))
        painter.drawLine(x0, 3, x0, rect.height() - 4)
        painter.drawLine(x0, int(mid_y), rect.width() - 3, int(mid_y))

        cx = x0 + btn_w / 2.0
        pen = QPen(QColor("#475569" if self.isEnabled() else "#94a3b8"), 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        up_y = mid_y / 2.0 + 1.0
        dn_y = mid_y + (rect.height() - mid_y) / 2.0 - 1.0
        painter.drawPolyline([QPointF(cx - 3.5, up_y + 1.8), QPointF(cx, up_y - 1.8), QPointF(cx + 3.5, up_y + 1.8)])
        painter.drawPolyline([QPointF(cx - 3.5, dn_y - 1.8), QPointF(cx, dn_y + 1.8), QPointF(cx + 3.5, dn_y - 1.8)])


class _TableAutoHeightFilter(QObject):
    """Tự động tính lại chiều cao dòng khi bảng hiện ra hoặc đổi kích thước."""

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Type.Show, QEvent.Type.Resize):
            table = self.parent()
            if isinstance(table, QTableWidget):
                QTimer.singleShot(0, lambda tbl=table: fit_table_rows(tbl))
        return super().eventFilter(watched, event)


def install_auto_row_height(
    table: QTableWidget,
    min_row_height: int = 56,
    min_table_height: int = 220,
    max_table_height: int = 440,
) -> None:
    """Cấu hình QTableWidget hiển thị đủ chữ xuống dòng, không cắt '...' theo chiều rộng thật."""
    table.setWordWrap(True)
    table.setTextElideMode(Qt.TextElideMode.ElideNone)
    table.setProperty("_min_row_height", min_row_height)
    table.setProperty("_min_table_height", min_table_height)
    table.setProperty("_max_table_height", max_table_height)
    filt = _TableAutoHeightFilter(table)
    table.setProperty("_auto_row_filter", filt)
    table.viewport().installEventFilter(filt)
    table.horizontalHeader().sectionResized.connect(
        lambda *_args, tbl=table: QTimer.singleShot(0, lambda: fit_table_rows(tbl))
    )


def fit_table_rows(table: QTableWidget) -> None:
    """Tính chiều cao chính xác cho từng dòng dựa trên độ rộng cột thực tế sau layout."""
    row_cnt = table.rowCount()
    min_row_h = int(table.property("_min_row_height") or 56)
    min_tbl_h = int(table.property("_min_table_height") or 220)
    max_tbl_h = int(table.property("_max_table_height") or 440)

    if row_cnt == 0:
        table.setMinimumHeight(min_tbl_h)
        return

    # Tránh tính sai khi cột Stretch chưa được cấp độ rộng thực trước khi show()
    if table.viewport().width() < 200:
        for r in range(row_cnt):
            table.setRowHeight(r, min_row_h)
        QTimer.singleShot(0, lambda tbl=table: fit_table_rows(tbl))
        return

    metrics = table.fontMetrics()
    flags = int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignLeft)
    total_rows_h = 0

    for r in range(row_cnt):
        best_h = min_row_h
        for c in range(table.columnCount()):
            if table.isColumnHidden(c):
                continue
            item = table.item(r, c)
            if item is None or not item.text():
                continue
            col_w = table.columnWidth(c)
            if col_w <= 24:
                continue
            text_w = max(col_w - 20, 48)
            needed = metrics.boundingRect(0, 0, text_w, 4000, flags, item.text()).height() + 26
            if needed > best_h:
                best_h = needed
        table.setRowHeight(r, best_h)
        total_rows_h += best_h

    header_h = max(table.horizontalHeader().height(), 36)
    target_h = max(min_tbl_h, min(total_rows_h + header_h + 10, max_tbl_h))
    table.setMinimumHeight(target_h)

