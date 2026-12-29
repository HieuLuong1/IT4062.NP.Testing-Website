from PyQt6.QtCore import QThread, pyqtSignal


class LoadRoomsStatsWorker(QThread):
    completed = pyqtSignal(dict)

    def __init__(self, network, parent=None):
        super().__init__(parent)
        self.network = network

    def run(self):
        self.completed.emit(self.network.list_result_rooms())


class LoadRoomResultWorker(QThread):
    completed = pyqtSignal(dict)

    def __init__(self, network, room_code: str, parent=None):
        super().__init__(parent)
        self.network = network
        self.room_code = room_code

    def run(self):
        self.completed.emit(self.network.list_result_room(self.room_code))


class ExportRoomDetailWorker(QThread):
    completed = pyqtSignal(dict)

    def __init__(self, network, room_code: str, path: str, parent=None):
        super().__init__(parent)
        self.network = network
        self.room_code = room_code
        self.path = path

    def run(self):
        res = self.network.export_room_detail(self.room_code)
        if res.get("success"):
            self.network.save_room_detail_csv(
                self.path,
                res.get("max_question_count", 0),
                res.get("records", []),
            )
            res["path"] = self.path
        self.completed.emit(res)