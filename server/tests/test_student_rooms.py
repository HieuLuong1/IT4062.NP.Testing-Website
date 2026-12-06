"""Kiểm tra quyền, danh sách và thành viên qua TCP của server chính.

Chạy: .venv/bin/python server/tests/test_student_rooms.py (build server trước).
Mỗi test chuẩn bị lại nhóm phòng riêng; không sửa database của người dùng.
"""
import sqlite3
import unittest
from server_fixture import MainServerTestCase


class StudentRoomTests(MainServerTestCase):
    def setUp(self):
        """Đặt lại dữ liệu test rồi mở socket chưa đăng nhập cho từng trường hợp."""
        super().setUp()
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("DELETE FROM exam_rooms WHERE room_id>=101")
            rooms = [
                (101, "EXM101", "Thi thật riêng tư", "official", "private"),
                (102, "PUB102", "Luyện tập công khai", "practice", "public"),
                (103, "PRI103", "Luyện tập riêng tư", "practice", "private"),
                (104, "EXM104", "Thi thật công khai", "official", "public"),
                (105, "BAN105", "Phòng đã cấm", "practice", "public"),
                (106, "INV106", "Phòng được mời", "practice", "private"),
            ]
            db.executemany("INSERT INTO exam_rooms(room_id,room_code,room_name,type,visibility,managed_by) VALUES(?,?,?,?,?,2)", rooms)
            db.execute("INSERT INTO room_students VALUES(105,4,'banned')")
            db.execute("INSERT INTO room_students VALUES(106,4,'active')")

    def login_student(self):
        """Tài khoản sinh viên ID 4 có sẵn trong seed, đăng nhập bằng auth thật."""
        result = self.client.login("sv.an20230001@sis.hust.edu.vn", "password123")
        self.assertTrue(result["success"], result)

    def assert_error(self, command, code):
        """Gửi lệnh thô để kiểm tra server, không chỉ kiểm tra validation client."""
        self.assertEqual(self.client.send_command(command), f"ERR|{code}")

    def test_requires_login(self):
        """Cả ba lệnh đều bị từ chối nếu chưa có phiên đăng nhập."""
        for command in ("LIST_ROOMS|MY|0", "JOIN_ROOM|102", "JOIN_ROOM_BY_CODE|EXM101"):
            self.assert_error(command, "UNAUTHENTICATED")

    def test_teacher_and_admin_are_rejected(self):
        """Có tài khoản hợp lệ chưa đủ; các handler này chỉ dành cho student."""
        for email in ("gv.nam@hust.edu.vn", "admin@hust.edu.vn"):
            self.assertTrue(self.client.login(email, "password123")["success"])
            self.assert_error("LIST_ROOMS|MY|0", "FORBIDDEN")
            self.assert_error("JOIN_ROOM_BY_CODE|EXM101", "FORBIDDEN")
            self.client.send_command("LOGOUT")

    def test_lists_obey_visibility_and_do_not_return_codes(self):
        """MY chỉ active; danh sách chung chỉ practice/public và không banned."""
        self.login_student()
        mine = self.client.list_rooms("MY")
        self.assertTrue(mine["success"], mine)
        self.assertEqual({r["room_id"] for r in mine["rooms"]}, {1, 106})
        self.assertTrue(all(r["joined"] for r in mine["rooms"]))
        public = self.client.list_rooms("PUBLIC_PRACTICE")
        self.assertTrue(public["success"], public)
        self.assertEqual({r["room_id"] for r in public["rooms"]}, {2, 102})
        for room in mine["rooms"] + public["rooms"]:
            self.assertNotIn("room_code", room)

    def test_join_official_by_code_is_idempotent_and_does_not_start_exam(self):
        """Mã hợp lệ tạo thành viên đúng ID; gửi lại không tạo trùng hoặc tạo attempt."""
        self.login_student()
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            attempts_before = db.execute("SELECT count(*) FROM attempts").fetchone()[0]
        for _ in range(2):
            self.assertEqual(self.client.join_room_by_code("EXM101"), {"success": True, "room_id": 101})
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            self.assertEqual(db.execute("SELECT student_id,status FROM room_students WHERE room_id=101").fetchall(), [(4, "active")])
            self.assertEqual(db.execute("SELECT count(*) FROM attempts").fetchone()[0], attempts_before)
        self.assertIn(101, {r["room_id"] for r in self.client.list_rooms("MY")["rooms"]})

    def test_join_public_by_id_and_show_joined_flag(self):
        """Phòng luyện tập chung có thể vào bằng ID, rồi được đánh dấu đã tham gia."""
        self.login_student()
        self.assertTrue(self.client.join_public_room(102)["success"])
        rooms = self.client.list_rooms("PUBLIC_PRACTICE")["rooms"]
        self.assertEqual(next(r for r in rooms if r["room_id"] == 102)["joined"], 1)

    def test_cannot_join_official_by_guessing_id(self):
        """Biết ID không thay thế mã tham gia với phòng thi thật, kể cả public."""
        self.login_student()
        for room_id in (101, 104):
            self.assert_error(f"JOIN_ROOM|{room_id}", "ROOM_NOT_PUBLIC")

    def test_private_practice_requires_invitation(self):
        """Phòng riêng tư không cho tự ghi danh; thành viên được mời vẫn truy cập được."""
        self.login_student()
        self.assert_error("JOIN_ROOM_BY_CODE|PRI103", "ROOM_PRIVATE")
        self.assert_error("JOIN_ROOM|103", "ROOM_NOT_PUBLIC")
        self.assertTrue(self.client.join_room_by_code("INV106")["success"])

    def test_banned_membership_is_never_replaced(self):
        """Banned không bị INSERT OR REPLACE thành active, dù biết mã hoặc ID."""
        self.login_student()
        for command in ("JOIN_ROOM|105", "JOIN_ROOM_BY_CODE|BAN105"):
            self.assert_error(command, "ROOM_BANNED")
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            self.assertEqual(db.execute("SELECT status FROM room_students WHERE room_id=105 AND student_id=4").fetchone()[0], "banned")

    def test_invalid_requests_and_unknown_room(self):
        """Server kiểm tra trường thừa, mã sai, ID/cursor âm hoặc tràn số."""
        self.login_student()
        for command in ("LIST_ROOMS|ALL|0", "LIST_ROOMS|MY|-1", "LIST_ROOMS|MY|9223372036854775808", "JOIN_ROOM|0", "JOIN_ROOM|102|4"):
            self.assert_error(command, "INVALID_REQUEST")
        self.assert_error("JOIN_ROOM_BY_CODE|abc", "INVALID_ROOM_CODE")
        self.assert_error("JOIN_ROOM_BY_CODE|ZZZZZZ", "ROOM_NOT_FOUND")

    def test_account_state_is_checked_again(self):
        """Phiên đã login nhưng tài khoản bị khóa trong DB không còn được xem/tham gia."""
        self.login_student()
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            db.execute("UPDATE users SET status='blocked' WHERE user_id=4")
        try:
            self.assert_error("LIST_ROOMS|MY|0", "FORBIDDEN")
            self.assert_error("JOIN_ROOM|102", "FORBIDDEN")
        finally:
            with sqlite3.connect(self.work / "data/soictest.db") as db:
                db.execute("UPDATE users SET status='approved' WHERE user_id=4")

    def test_json_preserves_quotes_pipes_newlines_and_utf8(self):
        """JSON được SQLite escape nên dữ liệu có | hoặc xuống dòng vẫn là một phản hồi."""
        title = 'Ôn tập | "Socket"\nDòng hai'
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            db.execute("UPDATE exam_rooms SET room_name=? WHERE room_id=102", (title,))
        self.login_student()
        result = self.client.list_rooms("PUBLIC_PRACTICE")
        self.assertTrue(result["success"], result)
        self.assertEqual(next(r for r in result["rooms"] if r["room_id"] == 102)["room_name"], title)

    def test_pagination_no_duplicate_or_missing_rooms(self):
        """Theo cursor cho đến hết, không mất phòng hoặc trả trùng giữa các trang."""
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            db.executemany("INSERT INTO exam_rooms(room_id,room_code,room_name,type,visibility,managed_by) VALUES(?,?,?,'practice','public',2)", [(1000+i, f"PG{i:04}", f"Trang {i}") for i in range(25)])
        self.login_student()
        ids, cursor = [], 0
        while True:
            result = self.client.list_rooms("PUBLIC_PRACTICE", cursor)
            self.assertTrue(result["success"], result)
            self.assertLessEqual(len(result["rooms"]), 20)
            ids.extend(r["room_id"] for r in result["rooms"])
            cursor = result["next_cursor"]
            if not cursor:
                break
            self.assertLess(len(ids), 50)  # Tránh test lặp vô hạn nếu cursor lỗi.
        self.assertEqual(ids, [2, 102] + list(range(1000, 1025)))

    def test_oversized_room_data_returns_error_not_partial_json(self):
        """Bản ghi DB quá lớn phải trả lỗi rõ ràng, không gửi danh sách bị cắt."""
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            db.execute("UPDATE exam_rooms SET room_name=? WHERE room_id=102", ("á" * 40000,))
        self.login_student()
        self.assert_error("LIST_ROOMS|PUBLIC_PRACTICE|0", "RESPONSE_TOO_LARGE")

    def test_shared_socket_requests_are_serialized(self):
        """Hai worker gọi cùng client vẫn phải nhận đúng danh sách cho từng scope."""
        from concurrent.futures import ThreadPoolExecutor
        self.login_student()
        scopes = ["MY", "PUBLIC_PRACTICE"] * 5
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(self.client.list_rooms, scopes))
        for scope, result in zip(scopes, results):
            self.assertTrue(result["success"], result)
            ids = {room["room_id"] for room in result["rooms"]}
            self.assertEqual(ids, {1, 106} if scope == "MY" else {2, 102})


if __name__ == "__main__":
    unittest.main(verbosity=2)
