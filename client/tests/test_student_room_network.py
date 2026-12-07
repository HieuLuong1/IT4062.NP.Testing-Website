"""Kiểm tra parser/validation của client, không cần mở server hay cài Qt."""
import json
import unittest
from unittest.mock import Mock
from network import NetworkClient


class StudentRoomNetworkTests(unittest.TestCase):
    def setUp(self):
        """Mỗi test có client/socket giả riêng để không lẫn buffer phản hồi."""
        self.client = NetworkClient()
        self.client.sock = Mock()
        self.room = {"room_id": 12, "room_name": 'Ôn tập | "C"', "type": "practice",
                     "visibility": "public", "teacher_name": "GV Nam", "joined": 0}

    def list_reply(self, rooms, cursor=0):
        """Chuẩn bị một phản hồi danh sách thật về định dạng, dữ liệu do test chọn."""
        self.client.sock.recv.return_value = f"OK|LIST_ROOMS|{cursor}|{json.dumps(rooms, ensure_ascii=False)}\n".encode()

    def test_json_pipe_and_utf8(self):
        """Dấu | bên trong JSON không được xem là trường protocol mới."""
        self.list_reply([self.room])
        result = self.client.list_rooms("PUBLIC_PRACTICE")
        self.assertEqual(result["rooms"], [self.room])
        self.client.sock.sendall.assert_called_once_with(b"LIST_ROOMS|PUBLIC_PRACTICE|0\n")

    def test_malformed_list_is_rejected(self):
        """Không đưa dữ liệu thiếu trường hoặc cursor lặp vào UI/phân trang."""
        cases = [([], 9), ([{"room_id": 1}], 0), ([self.room, self.room], 0), ([self.room], 8)]
        for rooms, cursor in cases:
            self.list_reply(rooms, cursor)
            self.assertFalse(self.client.list_rooms()["success"])

    def test_cursor_must_move_forward(self):
        """Phòng trên trang sau phải có ID lớn hơn cursor yêu cầu."""
        self.list_reply([self.room])
        self.assertFalse(self.client.list_rooms("MY", 12)["success"])

    def test_invalid_input_never_sent(self):
        """Scope, cursor, mã và ID sai bị chặn trước khi gọi socket."""
        for code in ("", "abc", "ABC|12", "ÁBC123", "ab\n123"):
            self.assertFalse(self.client.join_room_by_code(code)["success"])
        self.assertFalse(self.client.list_rooms("ALL")["success"])
        self.assertFalse(self.client.list_rooms("MY", -1)["success"])
        self.assertFalse(self.client.join_public_room(True)["success"])
        self.assertFalse(self.client.join_public_room(0)["success"])
        self.client.sock.sendall.assert_not_called()

    def test_join_code_preserves_case(self):
        """Bỏ khoảng trắng hai đầu nhưng không tự viết hoa mã phân biệt hoa/thường."""
        self.client.sock.recv.return_value = b"OK|JOIN_ROOM|12\n"
        self.assertEqual(self.client.join_room_by_code(" aB7xQ2 "), {"success": True, "room_id": 12})
        self.client.sock.sendall.assert_called_once_with(b"JOIN_ROOM_BY_CODE|aB7xQ2\n")

    def test_banned_message(self):
        """Mã cấm được đổi thành thông báo tiếng Việt, không báo thành công."""
        self.client.sock.recv.return_value = b"ERR|ROOM_BANNED\n"
        result = self.client.join_public_room(12)
        self.assertFalse(result["success"])
        self.assertIn("cấm", result["message"])

    def test_disconnected_requests_do_not_reconnect(self):
        """Socket mới chưa đăng nhập nên không tự nối lại các lệnh student."""
        self.client.sock = None
        self.client.connect = Mock()
        self.assertFalse(self.client.list_rooms()["success"])
        self.assertFalse(self.client.join_room_by_code("ABC123")["success"])
        self.client.connect.assert_not_called()

    def test_old_server_reports_restart_instruction(self):
        """Binary cũ trả UNKNOWN_COMMAND phải hiện hướng dẫn thay vì lỗi mơ hồ."""
        self.client.sock.recv.return_value = b"ERR|UNKNOWN_COMMAND\n"
        result = self.client.list_rooms()
        self.assertFalse(result["success"])
        self.assertIn("khởi động lại server", result["message"])


if __name__ == "__main__":
    unittest.main()
