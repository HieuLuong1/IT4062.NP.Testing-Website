"""Worker luồng phụ cho các thao tác quản trị tài khoản của Admin."""
from PyQt6.QtCore import QThread, pyqtSignal


class AdminListWorker(QThread):
    """Tải danh sách tài khoản từ server trên luồng phụ."""
    completed = pyqtSignal(dict)

    def __init__(self, network, status_filter: str = "all", parent=None):
        super().__init__(parent)
        self.network = network
        self.status_filter = status_filter

    def run(self):
        try:
            result = self.network.admin_list_users(self.status_filter)
        except Exception:
            result = {"success": False, "message": "Không thể tải danh sách tài khoản."}
        self.completed.emit(result)


class AdminActionWorker(QThread):
    """Thực thi duyệt / từ chối / khóa / mở khóa tài khoản trên luồng phụ."""
    completed = pyqtSignal(dict)

    def __init__(self, network, action: str, user_id: int, parent=None):
        super().__init__(parent)
        self.network = network
        self.action = action
        self.user_id = user_id

    def run(self):
        try:
            result = self.network.admin_user_action(self.action, self.user_id)
        except Exception:
            result = {"success": False, "message": "Không thể thực hiện thao tác quản trị."}
        self.completed.emit(result)
