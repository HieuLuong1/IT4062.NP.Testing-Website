"""Fixture dùng chung: chạy binary server chính với DB tạm theo schema/seed dự án.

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


class MainServerTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Chuẩn bị DB tạm theo schema/seed thật và chạy binary server chính.

        Chạy một lần cho cả lớp; chọn cổng trống và chờ server sẵn sàng tối đa
        5 giây. Không khởi chạy server giả, không ghi DB chính của người dùng."""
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
        """Dừng server kiểm thử, đóng log và xóa thư mục DB tạm sau cả lớp."""
        cls.process.terminate()
        cls.process.wait(timeout=3)
        cls.output.close()
        cls.folder.cleanup()

    def setUp(self):
        """Mở kết nối mới cho mỗi test và đăng ký tự đóng socket khi test kết thúc."""
        self.client = NetworkClient("127.0.0.1", self.port)
        self.assertTrue(self.client.connect())
        self.addCleanup(self.client.close)
