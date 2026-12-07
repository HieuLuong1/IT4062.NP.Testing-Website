"""Kiểm thử end-to-end Quản lý Ngân hàng câu hỏi với binary server chính."""
import unittest
from server_fixture import MainServerTestCase


class QuestionBankServerTests(MainServerTestCase):
    def _login(self, email: str):
        res = self.client.login(email, "password123")
        self.assertTrue(res["success"], res)
        return res

    def test_list_chapters_and_permissions(self):
        # Sinh viên không được xem ngân hàng câu hỏi
        self._login("sv.an20230001@sis.hust.edu.vn")
        self.assertFalse(self.client.list_my_chapters()["success"])
        self.assertTrue(self.client.logout()["success"])

        # Giảng viên Nam phụ trách môn 1 (có 3 chương trong seed)
        self._login("gv.nam@hust.edu.vn")
        res = self.client.list_my_chapters()
        self.assertTrue(res["success"], res)
        self.assertGreaterEqual(len(res["chapters"]), 3)
        self.assertTrue(all(ch["course_id"] == 1 for ch in res["chapters"]))

    def test_create_filter_get_update_delete_and_ownership(self):
        self._login("gv.nam@hust.edu.vn")

        # 1. Tạo đủ 3 dạng câu hỏi với các mức độ khó khác nhau
        c1 = self.client.create_question(
            1, "single_choice", "easy",
            "Ham nao mo socket trong C?",
            [{"is_correct": True, "text": "socket()"}, {"is_correct": False, "text": "fopen()"}],
        )
        self.assertTrue(c1["success"], c1)
        qid1 = c1["question_id"]

        c2 = self.client.create_question(
            2, "multiple_choice", "hard",
            "Chon cac ham I/O multiplexing?",
            [
                {"is_correct": True, "text": "select()"},
                {"is_correct": True, "text": "poll()"},
                {"is_correct": False, "text": "sleep()"},
            ],
        )
        self.assertTrue(c2["success"], c2)

        c3 = self.client.create_question(
            1, "short_answer", "very_hard",
            "Co chan SIGPIPE khi send la gi?",
            [{"text": "MSG_NOSIGNAL"}],
        )
        self.assertTrue(c3["success"], c3)

        # 2. Lọc theo độ khó và từ khóa
        hard_list = self.client.list_questions(course_id=1, difficulty="very_hard", keyword="SIGPIPE")
        self.assertTrue(hard_list["success"], hard_list)
        self.assertEqual(len(hard_list["questions"]), 1)
        self.assertEqual(hard_list["questions"][0]["question_id"], c3["question_id"])
        self.assertTrue(hard_list["questions"][0]["is_owner"])

        # 3. Xem chi tiết và sửa câu hỏi của chính mình
        detail = self.client.get_question(qid1)
        self.assertTrue(detail["success"], detail)
        self.assertEqual(detail["question"]["difficulty"], "easy")
        self.assertEqual(len(detail["question"]["answers"]), 2)

        upd = self.client.update_question(
            qid1, 1, "single_choice", "medium",
            "Ham tao socket TCP trong POSIX la gi?",
            [{"is_correct": True, "text": "socket()"}, {"is_correct": False, "text": "bind()"}],
        )
        self.assertTrue(upd["success"], upd)
        detail2 = self.client.get_question(qid1)
        self.assertEqual(detail2["question"]["difficulty"], "medium")

        # 4. Giảng viên khác (Hương) thấy được câu trong môn 1 nhưng không được sửa/xóa câu của Nam
        self.assertTrue(self.client.logout()["success"])
        self._login("gv.huong@hust.edu.vn")
        listed_huong = self.client.list_questions(course_id=1, difficulty="medium", keyword="POSIX")
        self.assertTrue(listed_huong["success"])
        self.assertEqual(len(listed_huong["questions"]), 1)
        self.assertFalse(listed_huong["questions"][0]["is_owner"])

        self.assertFalse(self.client.delete_question(qid1)["success"])
        self.assertFalse(self.client.update_question(
            qid1, 1, "single_choice", "easy", "Noi dung sua trai phep",
            [{"is_correct": True, "text": "A"}, {"is_correct": False, "text": "B"}],
        )["success"])

        # 5. Nam quay lại xóa câu vừa tạo -> thành công; nhưng xóa câu 1 trong seed (đã thi) -> bị chặn
        self.assertTrue(self.client.logout()["success"])
        self._login("gv.nam@hust.edu.vn")
        self.assertTrue(self.client.delete_question(qid1)["success"])
        in_use = self.client.delete_question(1)
        self.assertFalse(in_use["success"])
        self.assertIn("sử dụng", in_use["message"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
