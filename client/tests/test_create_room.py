"""Kiểm thử hợp đồng TCP tạo phòng, không cần PyQt6 hay server đang chạy."""
import socket
import unittest
from unittest.mock import Mock

from network import NetworkClient


class CreateRoomTests(unittest.TestCase):
    def setUp(self):
        """Tạo NetworkClient với socket giả trước mỗi test để các test độc lập."""
        self.client = NetworkClient()
        self.client.sock = Mock()  # Giả lập socket để test client mà không cần mở server.

    def test_success_with_fragmented_utf8_response(self):
        """Kiểm tra đóng gói tên tiếng Việt và ghép phản hồi bị chia hai lần recv."""
        self.client.sock.recv.side_effect = [b"OK|CREATE_", b"ROOM|12|aB7xQ2\n"]
        result = self.client.create_room(" Phòng thi 'LTM' ", "official", "private")
        self.assertEqual(result, {"success": True, "room_id": 12, "room_code": "aB7xQ2"})
        self.client.sock.sendall.assert_called_once_with(
            "CREATE_ROOM|Phòng thi 'LTM'|official|private\n".encode("utf-8")
        )

    def test_invalid_input_never_sent(self):
        """Bảo đảm tên/chế độ sai bị chặn trước sendall, kể cả giới hạn byte UTF-8."""
        for name in ("", "  ", "Tên|phòng", "Tên\nphòng", "a" * 201, "á" * 101):
            self.assertFalse(self.client.create_room(name, "official", "private")["success"])
        self.assertFalse(self.client.create_room("Test", "REAL", "private")["success"])
        self.client.sock.sendall.assert_not_called()

    def test_permission_error(self):
        """Kiểm tra ERR|FORBIDDEN được chuyển thành kết quả thất bại cho UI."""
        self.client.sock.recv.return_value = b"ERR|FORBIDDEN\n"
        self.assertFalse(self.client.create_room("Test", "practice", "public")["success"])

    def test_invalid_success_response(self):
        """Từ chối phản hồi OK có mã phòng sai độ dài thay vì báo thành công."""
        self.client.sock.recv.return_value = b"OK|CREATE_ROOM|12|BAD\n"
        self.assertFalse(self.client.create_room("Test", "practice", "public")["success"])

    def test_timeout_closes_connection_without_retry(self):
        """Bảo đảm timeout đóng socket và chỉ gửi một lần, tránh tạo trùng phòng."""
        connection = self.client.sock
        connection.recv.side_effect = socket.timeout()  # Mô phỏng gửi xong nhưng không nhận kịp kết quả.
        self.assertFalse(self.client.create_room("Test", "practice", "public")["success"])
        connection.close.assert_called_once()
        connection.sendall.assert_called_once()
        self.assertIsNone(self.client.sock)

    def test_disconnected_does_not_reconnect_without_auth(self):
        """Bảo đảm tạo phòng không mở socket mới chưa có phiên đăng nhập."""
        self.client.sock = None
        self.client.connect = Mock()
        self.assertFalse(self.client.create_room("Test", "practice", "public")["success"])
        self.client.connect.assert_not_called()

    def test_receive_keeps_next_line(self):
        """Kiểm tra hai phản hồi dính nhau: lấy một dòng và giữ dòng còn lại."""
        self.client.sock.recv.return_value = b"OK|CREATE_ROOM|1|abc123\nERR|FORBIDDEN\n"
        self.assertTrue(self.client.create_room("Test", "practice", "public")["success"])
        self.assertFalse(self.client.create_room("Test", "practice", "public")["success"])
        self.client.sock.recv.assert_called_once()


if __name__ == "__main__":
    unittest.main()
