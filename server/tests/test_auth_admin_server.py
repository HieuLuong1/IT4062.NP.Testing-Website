"""Kiểm thử end-to-end luồng Auth, Session và Admin với binary server chính."""
import hashlib
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "client"))
from network import NetworkClient


class AuthAdminServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory(prefix="soictest-auth-admin-")
        cls.work = Path(cls.folder.name)
        (cls.work / "data").mkdir()
        for name in ("schema.sql", "seed_sample.sql"):
            shutil.copy2(ROOT / "server/data" / name, cls.work / "data" / name)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            cls.port = listener.getsockname()[1]
        cls.output = (cls.work / "server.log").open("w")
        cls.process = subprocess.Popen(
            [str(ROOT / "server/bin/server"), str(cls.port)],
            cwd=cls.work,
            stdout=cls.output,
            stderr=subprocess.STDOUT,
        )
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if cls.process.poll() is not None:
                raise RuntimeError("Server chính khởi động thất bại")
            try:
                with socket.create_connection(("127.0.0.1", cls.port), timeout=0.2):
                    break
            except OSError:
                time.sleep(0.05)
        else:
            cls.process.terminate()
            cls.process.wait(timeout=3)
            cls.output.close()
            cls.folder.cleanup()
            raise RuntimeError("Server chính chưa sẵn sàng")

    @classmethod
    def tearDownClass(cls):
        cls.process.terminate()
        cls.process.wait(timeout=3)
        cls.output.close()
        cls.folder.cleanup()

    def _new_client(self) -> NetworkClient:
        c = NetworkClient("127.0.0.1", self.port)
        self.assertTrue(c.connect())
        self.addCleanup(c.close)
        return c

    def test_register_approval_login_and_logout_flow(self):
        student = self._new_client()
        reg = student.register("sv.new2026@sis.hust.edu.vn", "secret123", "Nguyễn Văn Mới", "student")
        self.assertTrue(reg["success"], reg)

        # Tài khoản mới tạo ở trạng thái pending nên chưa được đăng nhập
        pending_login = student.login("sv.new2026@sis.hust.edu.vn", "secret123")
        self.assertFalse(pending_login["success"])
        self.assertIn("phê duyệt", pending_login["message"])

        # Admin đăng nhập và phê duyệt
        admin = self._new_client()
        admin_login = admin.login("admin@hust.edu.vn", "password123")
        self.assertTrue(admin_login["success"], admin_login)
        self.assertEqual(admin_login["role"], "admin")

        listed = admin.admin_list_users("pending")
        self.assertTrue(listed["success"], listed)
        target = next((u for u in listed["users"] if u["email"] == "sv.new2026@sis.hust.edu.vn"), None)
        self.assertIsNotNone(target)

        approved = admin.admin_user_action("ADMIN_APPROVE", target["user_id"])
        self.assertTrue(approved["success"], approved)

        # Đăng nhập lại sau khi được duyệt
        ok_login = student.login("sv.new2026@sis.hust.edu.vn", "secret123")
        self.assertTrue(ok_login["success"], ok_login)
        self.assertEqual(ok_login["role"], "student")

        # Chống đăng nhập trùng trên thiết bị thứ hai
        second = self._new_client()
        dup = second.login("sv.new2026@sis.hust.edu.vn", "secret123")
        self.assertFalse(dup["success"])
        self.assertIn("thiết bị khác", dup["message"])

        # Đăng xuất xong thì thiết bị thứ hai đăng nhập được
        self.assertTrue(student.logout()["success"])
        ok_second = second.login("sv.new2026@sis.hust.edu.vn", "secret123")
        self.assertTrue(ok_second["success"], ok_second)

    def test_admin_lock_kicks_online_user_and_unlock_restores(self):
        teacher = self._new_client()
        self.assertTrue(teacher.login("gv.huong@hust.edu.vn", "password123")["success"])

        admin = self._new_client()
        admin_info = admin.login("admin@hust.edu.vn", "password123")
        self.assertTrue(admin_info["success"], admin_info)

        listed = admin.admin_list_users("all")
        self.assertTrue(listed["success"], listed)
        target = next(u for u in listed["users"] if u["email"] == "gv.huong@hust.edu.vn")

        # Không được tự khóa chính mình
        self_lock = admin.admin_user_action("ADMIN_LOCK", admin_info["user_id"])
        self.assertFalse(self_lock["success"])

        # Khóa tài khoản giảng viên đang online -> socket giảng viên bị ngắt
        locked = admin.admin_user_action("ADMIN_LOCK", target["user_id"])
        self.assertTrue(locked["success"], locked)

        teacher.sock.settimeout(1.0)
        kicked_msg = teacher.sock.recv(1024).decode("utf-8", errors="ignore")
        self.assertIn("ERR|KICKED|", kicked_msg)

        # Không đăng nhập lại được khi đang bị khóa
        retry = self._new_client()
        self.assertFalse(retry.login("gv.huong@hust.edu.vn", "password123")["success"])

        # Mở khóa -> đăng nhập lại bình thường
        unlocked = admin.admin_user_action("ADMIN_UNLOCK", target["user_id"])
        self.assertTrue(unlocked["success"], unlocked)
        self.assertTrue(retry.login("gv.huong@hust.edu.vn", "password123")["success"])

    def test_non_admin_cannot_call_admin_commands_and_raw_admin_register_blocked(self):
        guest = self._new_client()
        pwd_hash = hashlib.sha256(b"password123").hexdigest()
        raw_resp = guest.send_command(f"REGISTER|hacker@hust.edu.vn|{pwd_hash}|Hacker|admin")
        self.assertTrue(raw_resp.startswith("ERR|INVALID_ROLE|"), raw_resp)

        self.assertTrue(guest.login("sv.binh20230002@sis.hust.edu.vn", "password123")["success"])
        self.assertFalse(guest.admin_list_users("all")["success"])
        self.assertFalse(guest.admin_user_action("ADMIN_APPROVE", 6)["success"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
