"""Kiểm tra tạo phòng bằng server chính, đăng nhập thật và DB tạm độc lập."""
import sqlite3
import unittest
from server_fixture import MainServerTestCase


class RoomServerTests(MainServerTestCase):
    def login_teacher(self):
        """Đăng nhập bằng giáo viên ID 2 trong seed và xác nhận vai trò teacher."""
        result = self.client.login("gv.nam@hust.edu.vn", "password123")
        self.assertTrue(result["success"], result)
        self.assertEqual(result["role"], "teacher")

    def test_teacher_login_and_create_persists_correct_owner(self):
        """Tạo phòng qua TCP rồi SELECT DB để kiểm tra nội dung và managed_by=2."""
        self.login_teacher()
        result = self.client.create_room("Phòng LTM — server chính", "official", "private")
        self.assertTrue(result["success"], result)
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            row = db.execute("SELECT room_name,type,visibility,managed_by,room_code FROM exam_rooms WHERE room_id=?", (result["room_id"],)).fetchone()
        self.assertEqual(row, ("Phòng LTM — server chính", "official", "private", 2, result["room_code"]))

    def test_unauthenticated_cannot_create(self):
        """Kết nối chưa login phải nhận UNAUTHENTICATED khi tạo phòng."""
        self.assertEqual(self.client.send_command("CREATE_ROOM|Denied|official|private"), "ERR|UNAUTHENTICATED")

    def test_student_cannot_create(self):
        """Sinh viên đăng nhập thành công vẫn không có quyền tạo phòng."""
        self.assertTrue(self.client.login("sv.an20230001@sis.hust.edu.vn", "password123")["success"])
        self.assertEqual(self.client.send_command("CREATE_ROOM|Denied|official|private"), "ERR|FORBIDDEN")

    def test_admin_cannot_create(self):
        """Kiểm tra chính sách hiện tại: admin không được tạo phòng thay giáo viên."""
        self.assertTrue(self.client.login("admin@hust.edu.vn", "password123")["success"])
        self.assertEqual(self.client.send_command("CREATE_ROOM|Denied|official|private"), "ERR|FORBIDDEN")

    def test_invalid_name_and_unknown_command_reply(self):
        """Tên rỗng và lệnh lạ phải nhận phản hồi lỗi, không chờ đến timeout."""
        self.login_teacher()
        self.assertEqual(self.client.send_command("CREATE_ROOM||official|private"), "ERR|INVALID_ROOM_NAME")
        self.assertEqual(self.client.send_command("NO_SUCH_COMMAND"), "ERR|UNKNOWN_COMMAND")

    def test_pipe_login_and_logout(self):
        """Kiểm tra LOGIN dạng |, LOGOUT rồi từ chối CREATE_ROOM sau logout."""
        import hashlib
        digest = hashlib.sha256(b"password123").hexdigest()
        self.assertTrue(self.client.send_command(f"LOGIN|gv.nam@hust.edu.vn|{digest}").startswith("OK|teacher|"))
        self.assertTrue(self.client.send_command("LOGOUT").startswith("OK|LOGGED_OUT|"))
        self.assertEqual(self.client.send_command("CREATE_ROOM|Denied|practice|public"), "ERR|UNAUTHENTICATED")

    def test_split_and_combined_tcp_lines(self):
        """Kiểm tra parser TCP của server chính với bản tin chia nhỏ và dính dòng."""
        self.login_teacher()
        # Dùng socket đang đăng nhập thật; gửi một lệnh thành nhiều phần và
        # ghép lệnh thứ hai vào cùng lần gửi với phần cuối lệnh thứ nhất.
        self.client.sock.sendall("CREATE_ROOM|Phòng".encode())
        self.client.sock.sendall(b" TCP|practice|public\nCREATE_ROOM|Second|official|private\n")
        data = b""
        while data.count(b"\n") < 2:
            chunk = self.client.sock.recv(1024)
            self.assertTrue(chunk)
            data += chunk
        replies = data.splitlines()
        self.assertEqual(len(replies), 2)
        self.assertTrue(all(reply.startswith(b"OK|CREATE_ROOM|") for reply in replies))


if __name__ == "__main__":
    unittest.main(verbosity=2)
