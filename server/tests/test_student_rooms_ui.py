"""Smoke test PyQt -> NetworkClient -> server chính -> SQLite, không dùng mock.

Chạy: QT_QPA_PLATFORM=offscreen .venv/bin/python server/tests/test_student_rooms_ui.py
Cần PyQt6 và binary đã build. Dữ liệu nằm trong DB tạm, không đổi DB chính.
"""
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from server_fixture import MainServerTestCase, NetworkClient
from PyQt6.QtWidgets import QApplication
from ui.app_window import AppWindow


class StudentRoomUITests(MainServerTestCase):
    @classmethod
    def setUpClass(cls):
        """Chạy server chính và giữ một QApplication cho toàn bộ bài kiểm tra."""
        super().setUpClass()
        cls.app = QApplication.instance() or QApplication([])

    def wait_until(self, condition):
        """Bơm sự kiện Qt cho worker/signal chạy rồi kiểm tra, giới hạn 8 giây."""
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            self.app.processEvents()
            if condition():
                return
            time.sleep(.01)
        self.fail("Giao diện không đạt trạng thái mong đợi sau 8 giây")

    def test_student_can_browse_join_and_paginate(self):
        """Dùng form/menu/nút thật để tham gia bằng ID và mã; kiểm tra bản ghi DB."""
        teacher = NetworkClient("127.0.0.1", self.port)
        try:
            self.assertTrue(teacher.connect())
            self.assertTrue(teacher.login("gv.nam@hust.edu.vn", "password123")["success"])
            created = teacher.create_room("Phòng LTM — giao diện", "official", "private")
            self.assertTrue(created["success"], created)
        finally:
            teacher.close()
        login = self.client.login("sv.an20230001@sis.hust.edu.vn", "password123")
        self.assertTrue(login["success"], login)
        window = AppWindow(self.client, login)
        self.addCleanup(window.close)
        window.show()
        view = window.student_view
        self.wait_until(lambda: view.worker is None and len(view.room_list.rooms) == 1)

        # Menu chung chuyển sang danh sách công khai và nút tham gia dùng ID thật.
        window.nav_bar.btn_hamburger.menu.actions()[1].trigger()
        self.wait_until(lambda: view.worker is None and view.scope == "PUBLIC_PRACTICE")
        index = next(i for i, room in enumerate(view.room_list.rooms) if room["room_id"] == 2)
        view.room_list.table.selectRow(index)
        self.assertTrue(view.room_list.join_button.isEnabled())
        view.room_list.join_button.click()
        self.wait_until(lambda: view.worker is None and view.scope == "MY"
                        and any(room["room_id"] == 2 for room in view.room_list.rooms))

        # Mã do giáo viên vừa tạo được nhập vào component JoinRoomForm.
        view.join_form.code_input.setText(created["room_code"])
        view.join_form.join_button.click()
        self.wait_until(lambda: view.worker is None and any(
            room["room_id"] == created["room_id"] for room in view.room_list.rooms))
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            self.assertEqual(db.execute("SELECT status FROM room_students WHERE room_id=? AND student_id=4", (created["room_id"],)).fetchone(), ("active",))
        window.grab().save(str(Path(tempfile.gettempdir()) / "soictest-student-rooms.png"))

        # Sai mã phải hiện lỗi, không xóa danh sách đã tham gia.
        count = len(view.room_list.rooms)
        view.join_form.code_input.setText("12")
        view.join_form.join_button.click()
        self.wait_until(lambda: view.worker is None and "6 ký tự" in view.status_label.text())
        self.assertEqual(len(view.room_list.rooms), count)

        # Thêm >20 phòng để kiểm tra nút trang trước/sau trên cùng server/DB.
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            db.executemany("INSERT INTO exam_rooms(room_code,room_name,type,visibility,managed_by) VALUES(?,?,'practice','public',2)",
                           [(f"P{i:05d}", f"Luyện tập {i}") for i in range(25)])
        view.room_list.tabs.setCurrentIndex(1)
        self.wait_until(lambda: view.worker is None and view.scope == "PUBLIC_PRACTICE" and view.next_cursor > 0)
        view.room_list.next_button.click()
        self.wait_until(lambda: view.worker is None and len(view.cursor_history) == 2)
        view.room_list.previous_button.click()
        self.wait_until(lambda: view.worker is None and len(view.cursor_history) == 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
