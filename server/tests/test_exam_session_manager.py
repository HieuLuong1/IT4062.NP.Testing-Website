"""Kiểm thử end-to-end Tạo Đề thi & Mở Ca thi với binary server chính."""
import unittest
from server_fixture import MainServerTestCase


class ExamSessionServerTests(MainServerTestCase):
    """Kiểm tra luồng tạo đề thi, tạo ca thi, chuyển trạng thái và kiểm soát quyền sở hữu."""

    def _login(self, email: str):
        res = self.client.login(email, "password123")
        self.assertTrue(res["success"], res)
        return res

    def test_create_exam_and_permissions(self):
        # 1. Sinh viên không được phép tạo hay xem danh sách đề thi GV
        self._login("sv.an20230001@sis.hust.edu.vn")
        self.assertFalse(self.client.list_exams()["success"])
        self.assertFalse(self.client.create_exam(1, "De test", 15, 2, "published")["success"])
        self.assertTrue(self.client.logout()["success"])

        # 2. Giảng viên Nam không phụ trách môn 2 -> bị từ chối khi tạo đề môn 2
        self._login("gv.nam@hust.edu.vn")
        self.assertFalse(self.client.create_exam(2, "De sai mon", 20, 1, "draft")["success"])

        # 3. Xuất bản đề yêu cầu ngân hàng đủ câu hỏi (môn 1 chỉ có 3 câu trong seed)
        too_many = self.client.create_exam(1, "De qua nhieu cau", 30, 50, "published")
        self.assertFalse(too_many["success"])

        # 4. Tạo đề nháp (draft) và đề xuất bản (published) hợp lệ cho môn 1
        draft = self.client.create_exam(1, "De nhap chua mo", 20, 10, "draft")
        self.assertTrue(draft["success"], draft)
        pub = self.client.create_exam(1, "De chuan bi mo thi", 15, 3, "published")
        self.assertTrue(pub["success"], pub)

        listed = self.client.list_exams(course_id=1)
        self.assertTrue(listed["success"], listed)
        ids = {e["exam_id"]: e for e in listed["exams"]}
        self.assertIn(draft["exam_id"], ids)
        self.assertIn(pub["exam_id"], ids)
        self.assertEqual(ids[pub["exam_id"]]["status"], "published")
        self.assertGreaterEqual(ids[pub["exam_id"]]["bank_count"], 3)

    def test_create_open_close_session_and_room_lobby_visibility(self):
        # 1. GV Nam tạo đề published & tạo ca thi cho phòng 1 (NET101 thuộc gv.nam)
        self._login("gv.nam@hust.edu.vn")
        ex_draft = self.client.create_exam(1, "De nhap test", 15, 2, "draft")["exam_id"]
        ex_pub = self.client.create_exam(1, "De giua ky test", 15, 2, "published")["exam_id"]

        # Từ chối gắn đề draft, phòng không sở hữu (room_id=2 của gv.huong), hoặc khung giờ sai
        self.assertFalse(self.client.create_session(1, ex_draft, "Ca loi", "2026-12-10 08:00:00", "2026-12-10 09:00:00")["success"])
        self.assertFalse(self.client.create_session(2, ex_pub, "Ca sai phong", "2026-12-10 08:00:00", "2026-12-10 09:00:00")["success"])
        self.assertFalse(self.client.create_session(1, ex_pub, "Ca sai gio", "2026-12-10 09:00:00", "2026-12-10 08:00:00")["success"])

        # Tạo ca thi hợp lệ -> mặc định là scheduled
        sess = self.client.create_session(1, ex_pub, "Ca thi chieu T2", "2026-12-10 14:00:00", "2026-12-10 15:00:00")
        self.assertTrue(sess["success"], sess)
        sid = sess["session_id"]

        my_sessions = self.client.list_my_sessions(room_id=1)
        self.assertTrue(my_sessions["success"], my_sessions)
        match = next(s for s in my_sessions["sessions"] if s["session_id"] == sid)
        self.assertEqual(match["status"], "scheduled")

        # 2. Mở thi (scheduled -> running) và kiểm tra RoomLobby (GET_ROOM_DETAILS) thấy ngay
        self.assertFalse(self.client.update_session_status(sid, "completed")["success"])  # chưa running không thể đóng thẳng
        opened = self.client.update_session_status(sid, "running")
        self.assertTrue(opened["success"], opened)
        self.assertEqual(opened["status"], "running")

        # Giảng viên khác (gv.huong) không được đóng ca của phòng gv.nam
        self.assertTrue(self.client.logout()["success"])
        self._login("gv.huong@hust.edu.vn")
        self.assertFalse(self.client.update_session_status(sid, "completed")["success"])

        # Sinh viên trong phòng NET101 đọc GET_ROOM_DETAILS thấy ca thi đang running
        self.assertTrue(self.client.logout()["success"])
        self._login("sv.an20230001@sis.hust.edu.vn")
        details = self.client.get_room_details(1)
        self.assertTrue(details["success"], details)
        lobby_sess = next(s for s in details["details"]["sessions"] if s["session_id"] == sid)
        self.assertEqual(lobby_sess["status"], "running")
        self.assertEqual(lobby_sess["exam_title"], "De giua ky test")

        # 3. GV Nam đóng ca (running -> completed) và không thể mở lại ca đã completed
        self.assertTrue(self.client.logout()["success"])
        self._login("gv.nam@hust.edu.vn")
        closed = self.client.update_session_status(sid, "completed")
        self.assertTrue(closed["success"], closed)
        self.assertFalse(self.client.update_session_status(sid, "running")["success"])


if __name__ == "__main__":
    unittest.main()
