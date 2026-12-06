"""Hai cửa sổ teacher/student thật: đọc lịch có sẵn và polling phòng chờ qua TCP.

Chạy: QT_QPA_PLATFORM=offscreen .venv/bin/python server/tests/test_room_lobby_ui.py
Dùng binary server chính và DB tạm, không sửa database người dùng.
"""
import tempfile
import sqlite3
import time
import unittest
from pathlib import Path
from PyQt6.QtWidgets import QApplication
from server_fixture import MainServerTestCase, NetworkClient
from ui.app_window import AppWindow


class RoomLobbyUITests(MainServerTestCase):
    @classmethod
    def setUpClass(cls):
        """Giữ một QApplication và server cho cả bài kiểm tra hai cửa sổ."""
        super().setUpClass()
        cls.app = QApplication.instance() or QApplication([])

    def wait_until(self, predicate):
        """Chạy event loop để worker/polling hoạt động, tối đa 10 giây mỗi bước."""
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            self.app.processEvents()
            if predicate():
                return
            time.sleep(.01)
        self.fail("Giao diện/phòng chờ không cập nhật sau 10 giây")

    def test_room_code_remains_available_after_reopening_teacher_list(self):
        from ui.components.teacher_rooms import TeacherRooms
        self.assertTrue(self.client.login("gv.nam@hust.edu.vn", "password123")["success"])
        created = self.client.create_room("Phòng lấy lại mã", "official", "private")
        self.assertTrue(created["success"], created)
        for _ in range(2):
            browser = TeacherRooms(self.client)
            try:
                browser.show()
                browser.activate()
                self.wait_until(lambda: browser.worker is None and bool(browser.rooms))
                row = next(i for i, room in enumerate(browser.rooms) if room["room_id"] == created["room_id"])
                self.assertEqual(browser.table.item(row, 1).text(), created["room_code"])
                browser.table.selectRow(row)
                self.assertTrue(browser.copy_code_button.isEnabled())
                browser.copy_code_button.click()
                self.assertEqual(self.app.clipboard().text(), created["room_code"])
            finally:
                browser.wait_for_request()
                browser.close()

    def test_teacher_and_student_read_existing_session_updates(self):
        """Xác nhận hai client đọc thay đổi lịch/trạng thái từ module phụ trách kíp."""
        teacher = NetworkClient("127.0.0.1", self.port)
        self.addCleanup(teacher.close)
        self.assertTrue(teacher.connect())
        teacher_login = teacher.login("gv.nam@hust.edu.vn", "password123")
        self.assertTrue(teacher_login["success"])
        created = teacher.create_room("Phòng LTM — quản lý kíp", "official", "private")
        self.assertTrue(created["success"], created)
        student_login = self.client.login("sv.an20230001@sis.hust.edu.vn", "password123")
        self.assertTrue(student_login["success"])
        self.assertTrue(self.client.join_room_by_code(created["room_code"])["success"])
        teacher_window = AppWindow(teacher, teacher_login)
        self.addCleanup(teacher_window.close)
        student_window = AppWindow(self.client, student_login)
        self.addCleanup(student_window.close)
        teacher_window.show()
        student_window.show()
        browser = teacher_window.teacher_view.browser
        view = student_window.student_view
        self.wait_until(lambda: browser.worker is None and any(r["room_id"] == created["room_id"] for r in browser.rooms))
        index = next(i for i, r in enumerate(browser.rooms) if r["room_id"] == created["room_id"])
        browser.table.selectRow(index)
        browser.open_button.click()
        self.wait_until(lambda: browser.lobby is not None and browser.lobby.worker is None and browser.lobby.access_ok)
        management = browser.lobby
        self.assertFalse(hasattr(management, "create_box"))
        self.wait_until(lambda: view.worker is None and any(r["room_id"] == created["room_id"] for r in view.room_list.rooms))
        index = next(i for i, r in enumerate(view.room_list.rooms) if r["room_id"] == created["room_id"])
        view.room_list.table.selectRow(index)
        view.room_list.open_button.click()
        self.wait_until(lambda: view.lobby is not None and view.lobby.worker is None and view.lobby.access_ok)
        waiting = view.lobby
        self.assertFalse(hasattr(waiting, "start_button"))
        self.assertIn("chưa có kíp", waiting.waiting.text())

        with sqlite3.connect(self.work / "data/soictest.db") as db:
            session_id = db.execute(
                "INSERT INTO sessions(room_id,exam_id,session_name,start_time,end_time,status) "
                "VALUES(?,1,'Kíp sáng',datetime('now','localtime','-1 minute'),"
                "datetime('now','localtime','+1 hour'),'scheduled')", (created["room_id"],)).lastrowid
        management.refresh()
        self.wait_until(lambda: management.worker is None and len(management.sessions) == 1)
        self.wait_until(lambda: waiting.worker is None and len(waiting.sessions) == 1)
        self.assertEqual(waiting.sessions[0]["status"], "scheduled")
        self.assertIn("Lập trình mạng", waiting.sessions[0]["course_name"])
        self.assertEqual(waiting.sessions[0]["duration_minute"], 15)
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            db.execute("UPDATE sessions SET status='running' WHERE session_id=?", (session_id,))
        management.refresh()
        self.wait_until(lambda: management.worker is None and management.sessions[0]["status"] == "running")
        self.wait_until(lambda: waiting.worker is None and waiting.sessions[0]["status"] == "running")
        self.assertIn("đang diễn ra", waiting.waiting.text())
        teacher_window.grab().save(str(Path(tempfile.gettempdir()) / "soictest-teacher-lobby.png"))
        student_window.grab().save(str(Path(tempfile.gettempdir()) / "soictest-student-lobby.png"))
        waiting.back_button.click()
        self.assertIs(view.stack.currentWidget(), view.list_page)
        self.assertFalse(waiting.timer.isActive())


if __name__ == "__main__":
    unittest.main(verbosity=2)
