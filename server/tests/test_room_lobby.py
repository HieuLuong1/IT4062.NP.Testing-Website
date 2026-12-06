"""Phòng/kíp/phòng chờ qua server chính; timestamp dựa trên giờ máy chủ localhost."""
from datetime import datetime, timedelta
import sqlite3
import unittest
from server_fixture import MainServerTestCase

class RoomLobbyTests(MainServerTestCase):
    def setUp(self):
        """Phòng mới riêng cho mỗi test; DB nằm trong thư mục tạm của fixture."""
        super().setUp()
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("DELETE FROM exam_rooms WHERE room_id>=101")
            db.executemany("INSERT INTO exam_rooms VALUES(?,?,?,'official','private',?)",
                           [(101, "LOB101", "Phòng của Nam", 2), (102, "LOB102", "Phòng của Hương", 3)])
            db.execute("INSERT INTO room_students VALUES(101,4,'active')")
        self.start = (datetime.now() - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S")
        self.end = (datetime.now() + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")

    def teacher(self):
        """Đăng nhập teacher ID 2 bằng module auth thật."""
        self.assertTrue(self.client.login("gv.nam@hust.edu.vn", "password123")["success"])

    def student(self, email="sv.an20230001@sis.hust.edu.vn"):
        """Sinh viên mặc định ID 4 đã active trong phòng 101."""
        self.assertTrue(self.client.login(email, "password123")["success"])

    def create(self):
        """Nạp lịch có sẵn để test phần chỉ đọc, không qua API quản lý kíp."""
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            return db.execute("INSERT INTO sessions(room_id,exam_id,session_name,start_time,end_time,status) "
                              "VALUES(101,1,'Kíp 1',?,?,'scheduled')", (self.start, self.end)).lastrowid

    def test_teacher_sees_only_owned_rooms_and_codes(self):
        self.teacher()
        result = self.client.list_teacher_rooms()
        self.assertTrue(result["success"], result)
        self.assertIn(101, [room["room_id"] for room in result["rooms"]])
        self.assertNotIn(102, [room["room_id"] for room in result["rooms"]])
        self.assertEqual(next(room["room_code"] for room in result["rooms"] if room["room_id"] == 101), "LOB101")

    def test_details_contains_course_duration_schedule_without_answers(self):
        self.teacher()
        session_id = self.create()
        result = self.client.get_room_details(101)
        self.assertTrue(result["success"], result)
        details = result["details"]
        self.assertEqual(details["can_manage"], 1)
        self.assertEqual(details["member_count"], 1)
        self.assertEqual(details["sessions"][0]["session_id"], session_id)
        self.assertEqual(details["sessions"][0]["duration_minute"], 15)
        self.assertIn("Lập trình mạng", details["sessions"][0]["course_name"])
        self.assertEqual(details["sessions"][0]["start_time"], self.start)
        self.assertNotIn("exams", details)
        self.assertNotIn("questions", details)

    def test_student_lobby_reads_updated_session_status(self):
        self.teacher()
        session_id = self.create()
        self.client.send_command("LOGOUT")
        self.student()
        before = self.client.get_room_details(101)
        self.assertTrue(before["success"], before)
        self.assertEqual(before["details"]["can_manage"], 0)
        self.assertNotIn("exams", before["details"])
        self.assertEqual(before["details"]["sessions"][0]["status"], "scheduled")
        self.client.send_command("LOGOUT")
        self.teacher()
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            db.execute("UPDATE sessions SET status='running' WHERE session_id=?", (session_id,))
        self.client.send_command("LOGOUT")
        self.student()
        self.assertEqual(self.client.get_room_details(101)["details"]["sessions"][0]["status"], "running")

    def test_other_teacher_and_unjoined_student_cannot_read_room(self):
        self.teacher()
        self.assertEqual(self.client.send_command("GET_ROOM_DETAILS|102"), "ERR|FORBIDDEN")
        self.client.send_command("LOGOUT")
        self.student("sv.binh20230002@sis.hust.edu.vn")
        self.assertEqual(self.client.send_command("GET_ROOM_DETAILS|101"), "ERR|ROOM_NOT_JOINED")

    def test_student_cannot_manage_and_banned_cannot_enter_lobby(self):
        self.student()
        self.assertEqual(self.client.send_command("LIST_TEACHER_ROOMS|0"), "ERR|FORBIDDEN")
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            db.execute("UPDATE room_students SET status='banned' WHERE room_id=101 AND student_id=4")
        self.assertEqual(self.client.send_command("GET_ROOM_DETAILS|101"), "ERR|ROOM_BANNED")



    def test_teacher_pagination_has_no_missing_or_duplicate_rooms(self):
        self.teacher()
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            db.executemany(
                "INSERT INTO exam_rooms VALUES(?,?,?,'practice','public',2)",
                [(200 + i, f"PG{i:04d}", f"Phòng {i}") for i in range(45)],
            )
            expected = [row[0] for row in db.execute(
                "SELECT room_id FROM exam_rooms WHERE managed_by=2 ORDER BY room_id")]
        ids, cursor = [], 0
        for _ in range(10):
            result = self.client.list_teacher_rooms(cursor)
            self.assertTrue(result["success"], result)
            ids.extend(room["room_id"] for room in result["rooms"])
            cursor = result["next_cursor"]
            if not cursor:
                break
        self.assertEqual(cursor, 0)
        self.assertEqual(ids, expected)



    def test_reading_details_does_not_change_session_status(self):
        self.teacher()
        session_id = self.create()
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            db.execute("UPDATE sessions SET start_time='2020-01-01 08:00:00', "
                       "end_time='2020-01-01 09:00:00',status='running' WHERE session_id=?", (session_id,))
        result = self.client.get_room_details(101)
        self.assertTrue(result["success"], result)
        self.assertEqual(result["details"]["sessions"][0]["status"], "running")
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            self.assertEqual(db.execute("SELECT status FROM sessions WHERE session_id=?",
                                       (session_id,)).fetchone()[0], "running")

    def test_practice_room_has_no_automatic_demo_or_exam_data(self):
        self.student()
        self.assertTrue(self.client.join_public_room(2)["success"])
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            before = [db.execute("SELECT count(*) FROM " + table).fetchone()[0]
                      for table in ("sessions", "exams", "attempts")]
        details = self.client.get_room_details(2)
        self.assertTrue(details["success"], details)
        self.assertEqual(details["details"]["sessions"], [])
        self.assertEqual(self.client.send_command("PRACTICE_DEMO|2"), "ERR|UNKNOWN_COMMAND")
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            after = [db.execute("SELECT count(*) FROM " + table).fetchone()[0]
                     for table in ("sessions", "exams", "attempts")]
        self.assertEqual(before, after)

    def test_requires_login(self):
        self.assertEqual(self.client.send_command("GET_ROOM_DETAILS|101"), "ERR|UNAUTHENTICATED")

if __name__ == "__main__":
    unittest.main(verbosity=2)
