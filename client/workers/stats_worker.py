from PyQt6.QtCore import QThread, pyqtSignal


class LoadRoomsStatsWorker(QThread):
    completed = pyqtSignal(dict)

    def __init__(self, network, parent=None):
        super().__init__(parent)
        self.network = network

    def run(self):
        self.completed.emit(self.network.list_result_rooms())


class LoadRoomDetailWorker(QThread):
    completed = pyqtSignal(dict)

    def __init__(self, network, room_code: str, parent=None):
        super().__init__(parent)
        self.network = network
        self.room_code = room_code

    def run(self):
        self.completed.emit(self.network.export_room_detail(self.room_code)) # Gọi đến hàm gửi câu lệnh ở network