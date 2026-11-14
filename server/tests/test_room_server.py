"""Kiểm tra tạo phòng với binary server chính, auth thật và schema/seed dự án.

Chạy từ thư mục gốc: .venv/bin/python server/tests/test_room_server.py
Chỉ DB kiểm thử được đặt trong thư mục tạm; không dùng server/dispatcher giả.
"""
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "client"))
from network import NetworkClient


class RoomServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory(prefix="soictest-main-server-")
        cls.work = Path(cls.folder.name)
        (cls.work / "data").mkdir()
        for name in ("schema.sql", "seed_sample.sql"):
            shutil.copy2(ROOT / "server/data" / name, cls.work / "data" / name)
        # Chọn cổng trống, không chiếm cổng server đang được người dùng sử dụng.
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            cls.port = listener.getsockname()[1]
        cls.output = (cls.work / "server.log").open("w")
        cls.process = subprocess.Popen(
            [str(ROOT / "server/bin/server"), str(cls.port)], cwd=cls.work,
            stdout=cls.output, stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                if cls.process.poll() is not None:
                    raise RuntimeError("Server chính khởi động thất bại")
                try:
                    with socket.create_connection(("127.0.0.1", cls.port), timeout=.2):
                        break
                except OSError:
                    time.sleep(.05)
            else:
                raise RuntimeError("Server chính chưa sẵn sàng")
        except Exception:
            cls.process.terminate()
            cls.process.wait(timeout=3)
            cls.output.close()
            cls.folder.cleanup()
            raise

    @classmethod
    def tearDownClass(cls):
        cls.process.terminate()
        cls.process.wait(timeout=3)
        cls.output.close()
        cls.folder.cleanup()

    def setUp(self):
        self.client = NetworkClient("127.0.0.1", self.port)
        self.assertTrue(self.client.connect())
        self.addCleanup(self.client.close)

    def login_teacher(self):
        result = self.client.login("gv.nam@hust.edu.vn", "password123")
        self.assertTrue(result["success"], result)
        self.assertEqual(result["role"], "teacher")

    def test_teacher_login_and_create_persists_correct_owner(self):
        self.login_teacher()
        result = self.client.create_room("Phòng LTM — server chính", "official", "private")
        self.assertTrue(result["success"], result)
        with sqlite3.connect(self.work / "data/soictest.db") as db:
            row = db.execute("SELECT room_name,type,visibility,managed_by,room_code FROM exam_rooms WHERE room_id=?", (result["room_id"],)).fetchone()
        self.assertEqual(row, ("Phòng LTM — server chính", "official", "private", 2, result["room_code"]))

    def test_unauthenticated_cannot_create(self):
        self.assertEqual(self.client.send_command("CREATE_ROOM|Denied|official|private"), "ERR|UNAUTHENTICATED")

    def test_student_cannot_create(self):
        self.assertTrue(self.client.login("sv.an20230001@sis.hust.edu.vn", "password123")["success"])
        self.assertEqual(self.client.send_command("CREATE_ROOM|Denied|official|private"), "ERR|FORBIDDEN")

    def test_admin_cannot_create(self):
        self.assertTrue(self.client.login("admin@hust.edu.vn", "password123")["success"])
        self.assertEqual(self.client.send_command("CREATE_ROOM|Denied|official|private"), "ERR|FORBIDDEN")

    def test_invalid_name_and_unknown_command_reply(self):
        self.login_teacher()
        self.assertEqual(self.client.send_command("CREATE_ROOM||official|private"), "ERR|INVALID_ROOM_NAME")
        self.assertEqual(self.client.send_command("NO_SUCH_COMMAND"), "ERR|UNKNOWN_COMMAND")

    def test_pipe_login_and_logout(self):
        import hashlib
        digest = hashlib.sha256(b"password123").hexdigest()
        self.assertTrue(self.client.send_command(f"LOGIN|gv.nam@hust.edu.vn|{digest}").startswith("OK|teacher|"))
        self.assertTrue(self.client.send_command("LOGOUT").startswith("OK|LOGGED_OUT|"))
        self.assertEqual(self.client.send_command("CREATE_ROOM|Denied|practice|public"), "ERR|UNAUTHENTICATED")

    def test_split_and_combined_tcp_lines(self):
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
