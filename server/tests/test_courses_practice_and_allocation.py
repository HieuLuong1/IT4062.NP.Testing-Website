"""Kiểm thử tích hợp cho quản lý môn/chương, đề thi theo chương/độ khó, phòng luyện tập và migration CSDL."""
from datetime import datetime, timedelta
import os
import sqlite3
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from network import NetworkClient
from server_fixture import MainServerTestCase


ROOT = Path(__file__).resolve().parents[2]
SERVER_BIN = ROOT / "server" / "bin" / "server"


class CoursesPracticeAllocationTests(MainServerTestCase):
    """Kiểm thử các luồng Đợt 1 & Đợt 2 qua server TCP chính."""

    def _login(self, email: str):
        res = self.client.login(email, "password123")
        self.assertTrue(res["success"], res)
        return res

    def test_course_and_chapter_management(self):
        # 1. Sinh viên bị từ chối các lệnh quản lý môn/chương
        self._login("sv.an20230001@sis.hust.edu.vn")
        self.assertFalse(self.client.list_courses()["success"])
        self.assertFalse(self.client.create_course("IT9000 - Test")["success"])
        self.assertFalse(self.client.toggle_teacher_course(1, True)["success"])
        self.assertFalse(self.client.create_chapter(1, "Chương lậu")["success"])
        self.assertTrue(self.client.logout()["success"])

        # 2. Giảng viên Nam ban đầu phụ trách IT4062 (id=1), chưa phụ trách IT3080 (id=2)
        self._login("gv.nam@hust.edu.vn")
        courses_res = self.client.list_courses()
        self.assertTrue(courses_res["success"], courses_res)
        by_id = {c["course_id"]: c for c in courses_res["courses"]}
        self.assertTrue(by_id[1]["is_assigned"])
        self.assertFalse(by_id[2]["is_assigned"])

        # Nhận dạy thêm môn IT3080 và tạo chương mới + câu hỏi trong chương đó
        tog_on = self.client.toggle_teacher_course(2, True)
        self.assertTrue(tog_on["success"], tog_on)
        ch_new = self.client.create_chapter(2, "Chương 1: Tầng Giao vận (Mạng MT)")
        self.assertTrue(ch_new["success"], ch_new)

        q_it3080 = self.client.create_question(
            ch_new["chapter_id"],
            "single_choice",
            "easy",
            "Giao thức nào chạy không kết nối ở tầng Transport?",
            [{"is_correct": True, "text": "UDP"}, {"is_correct": False, "text": "TCP"}],
        )
        self.assertTrue(q_it3080["success"], q_it3080)

        listed_it3080 = self.client.list_questions(course_id=2)
        self.assertTrue(listed_it3080["success"], listed_it3080)
        self.assertEqual(len(listed_it3080["questions"]), 1)

        # Tạo môn học mới tinh -> tự động gắn cho giảng viên hiện tại
        new_course = self.client.create_course("IT9999 - Lập trình Song song")
        self.assertTrue(new_course["success"], new_course)
        cid = new_course["course_id"]
        courses_after = {c["course_id"]: c for c in self.client.list_courses()["courses"]}
        self.assertIn(cid, courses_after)
        self.assertTrue(courses_after[cid]["is_assigned"])

        new_chap = self.client.create_chapter(cid, "Chương 1: OpenMP cơ bản")
        self.assertTrue(new_chap["success"], new_chap)
        q_new = self.client.create_question(
            new_chap["chapter_id"],
            "short_answer",
            "medium",
            "Chỉ thị OpenMP dùng để song song hóa vòng lặp for là gì?",
            [{"text": "#pragma omp parallel for"}],
        )
        self.assertTrue(q_new["success"], q_new)

        # Bỏ nhận dạy IT3080 -> xác nhận is_assigned trở về False
        tog_off = self.client.toggle_teacher_course(2, False)
        self.assertTrue(tog_off["success"], tog_off)
        courses_end = {c["course_id"]: c for c in self.client.list_courses()["courses"]}
        self.assertFalse(courses_end[2]["is_assigned"])

    def test_exam_chapter_scope_difficulty_quotas_and_balancing(self):
        # Bổ sung câu hỏi ở chương 1 & chương 2 (môn 1) với các độ khó dễ/trung bình/khó
        self._login("gv.nam@hust.edu.vn")
        created_by_id = {}
        extra_questions = [
            (1, "easy", "Câu dễ chương 1 - A"),
            (1, "hard", "Câu khó chương 1 - B"),
            (2, "easy", "Câu dễ chương 2 - C"),
            (2, "medium", "Câu trung bình chương 2 - D"),
            (3, "easy", "Câu dễ chương 3 - E (không nằm trong phạm vi)"),
        ]
        for ch_id, diff, content in extra_questions:
            res = self.client.create_question(
                ch_id,
                "single_choice",
                diff,
                content,
                [{"is_correct": True, "text": "Đúng"}, {"is_correct": False, "text": "Sai"}],
            )
            self.assertTrue(res["success"], res)
            created_by_id[res["question_id"]] = (ch_id, diff)

        # Tổng quota vượt tổng câu hỏi -> từ chối
        bad_sum = self.client.create_exam(
            1, "Đề lỗi tổng quota", 15, 3, "published",
            mode="official", chapter_ids="1,2", easy_count=2, medium_count=2,
        )
        self.assertFalse(bad_sum["success"])

        # Quota khó vượt quá ngân hàng trong phạm vi chương 1,2 -> từ chối
        bad_bank = self.client.create_exam(
            1, "Đề thiếu câu khó", 15, 3, "published",
            mode="official", chapter_ids="1,2", hard_count=3,
        )
        self.assertFalse(bad_bank["success"])

        # Tạo đề hợp lệ: phạm vi chương 1,2; 4 câu (2 dễ, 1 TB, 1 khó), bật chia đều chương
        exam = self.client.create_exam(
            1,
            "Đề thi phân bổ chương 1-2",
            20,
            4,
            "published",
            mode="official",
            chapter_ids="1,2",
            easy_count=2,
            medium_count=1,
            hard_count=1,
            very_hard_count=0,
            balance_chapters=True,
        )
        self.assertTrue(exam["success"], exam)
        eid = exam["exam_id"]

        listed = self.client.list_exams(course_id=1)
        self.assertTrue(listed["success"], listed)
        ex_meta = next(e for e in listed["exams"] if e["exam_id"] == eid)
        self.assertEqual(ex_meta["mode"], "official")
        self.assertEqual(ex_meta["chapter_ids"], "1,2")
        self.assertEqual(ex_meta["easy_count"], 2)
        self.assertEqual(ex_meta["medium_count"], 1)
        self.assertEqual(ex_meta["hard_count"], 1)
        self.assertTrue(ex_meta["balance_chapters"])

        # Mở ca thi đang trong khung giờ hợp lệ ở phòng official 1 (NET101 thuộc gv.nam)
        now = datetime.now()
        start_str = (now - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
        end_str = (now + timedelta(minutes=55)).strftime("%Y-%m-%d %H:%M:%S")
        sess = self.client.create_session(1, eid, "Ca kiểm tra phân bổ", start_str, end_str)
        self.assertTrue(sess["success"], sess)
        sid = sess["session_id"]
        self.assertTrue(self.client.update_session_status(sid, "running")["success"])

        # Sinh viên An vào thi thử đề đó & kiểm tra câu bốc ra
        self.assertTrue(self.client.logout()["success"])
        self._login("sv.an20230001@sis.hust.edu.vn")
        att = self.client.start_attempt(sid)
        self.assertTrue(att["success"], att)
        attempt = att["attempt"]
        self.assertEqual(len(attempt["questions"]), 4)
        self.assertTrue(bool(attempt["deadline"]))

        # Kiểm tra không có câu nào thuộc chương 3
        with sqlite3.connect(self.work / "data" / "soictest.db") as conn:
            q_rows = {
                row[0]: (row[1], row[2])
                for row in conn.execute("SELECT question_id, chapter_id, difficulty FROM questions")
            }
        diff_counts = {"easy": 0, "medium": 0, "hard": 0, "very_hard": 0}
        for q in attempt["questions"]:
            ch_id, diff = q_rows[q["question_id"]]
            self.assertIn(ch_id, (1, 2))
            diff_counts[diff] += 1
        self.assertEqual(diff_counts["easy"], 2)
        self.assertEqual(diff_counts["medium"], 1)
        self.assertEqual(diff_counts["hard"], 1)

        # Nộp bài và kiểm tra phòng official KHÔNG cho xem lại đáp án
        sub = self.client.submit_exam(attempt["attempt_id"])
        self.assertTrue(sub["success"], sub)
        rev = self.client.get_attempt_review(attempt["attempt_id"])
        self.assertFalse(rev["success"])

    def test_practice_exam_session_attempt_and_review(self):
        # 1. GV Hương (quản lý phòng 2 PRAC01 type=practice) tạo đề luyện tập & đề thi thật
        self._login("gv.huong@hust.edu.vn")
        prac_exam = self.client.create_exam(
            1,
            "Luyện tập Chương 1 & 3",
            0,
            2,
            "published",
            mode="practice",
            chapter_ids="1,3",
        )
        self.assertTrue(prac_exam["success"], prac_exam)
        prac_eid = prac_exam["exam_id"]

        off_exam = self.client.create_exam(1, "Đề thi thật của Hương", 15, 2, "published", mode="official")
        self.assertTrue(off_exam["success"], off_exam)

        # Không cho gắn đề official vào phòng practice
        wrong_mode = self.client.create_session(2, off_exam["exam_id"], "Ca sai chế độ", "", "")
        self.assertFalse(wrong_mode["success"])

        # Tạo 2 ca luyện tập không cần lịch mở/đóng
        sess_run = self.client.create_session(2, prac_eid, "Bài luyện Chương 1 & 3", "", "")
        self.assertTrue(sess_run["success"], sess_run)
        sid_run = sess_run["session_id"]

        sess_cancel = self.client.create_session(2, prac_eid, "Bài luyện sắp hủy", "", "")
        self.assertTrue(sess_cancel["success"], sess_cancel)
        sid_cancel = sess_cancel["session_id"]

        # Hủy ca chờ, mở ca chạy
        self.assertTrue(self.client.update_session_status(sid_cancel, "cancelled")["success"])
        self.assertTrue(self.client.update_session_status(sid_run, "running")["success"])

        my_sess = self.client.list_my_sessions(room_id=2)
        self.assertTrue(my_sess["success"], my_sess)
        match_run = next(s for s in my_sess["sessions"] if s["session_id"] == sid_run)
        self.assertEqual(match_run["room_type"], "practice")
        self.assertEqual(match_run["status"], "running")

        # 2. Sinh viên An tham gia phòng 2, xem details có exam_mode/chapter_names, làm bài không giới hạn & xem lại đáp án
        self.assertTrue(self.client.logout()["success"])
        self._login("sv.an20230001@sis.hust.edu.vn")
        self.assertTrue(self.client.join_public_room(2)["success"])
        details = self.client.get_room_details(2)
        self.assertTrue(details["success"], details)
        lobby_sess = next(s for s in details["details"]["sessions"] if s["session_id"] == sid_run)
        self.assertEqual(lobby_sess["exam_mode"], "practice")
        self.assertEqual(lobby_sess["chapter_ids"], "1,3")
        self.assertIn("Tổng quan Socket POSIX", lobby_sess["chapter_names"])

        att = self.client.start_attempt(sid_run)
        self.assertTrue(att["success"], att)
        attempt = att["attempt"]
        self.assertEqual(attempt["deadline"], "")
        self.assertEqual(len(attempt["questions"]), 2)

        # Lưu câu trả lời cho các câu hỏi
        for q in attempt["questions"]:
            if q["question_type"] == "short_answer":
                ans = {"text": "SO_REUSEADDR"}
            elif q["options"]:
                ans = {"option_ids": [q["options"][0]["option_id"]]}
            else:
                ans = {"option_ids": []}
            saved = self.client.save_answer(q["attempt_question_id"], ans)
            self.assertTrue(saved["success"], saved)

        submitted = self.client.submit_exam(attempt["attempt_id"])
        self.assertTrue(submitted["success"], submitted)

        review = self.client.get_attempt_review(attempt["attempt_id"])
        self.assertTrue(review["success"], review)
        rev_data = review["review"]
        self.assertEqual(rev_data["has_snapshot"], 1)
        self.assertEqual(len(rev_data["review"]), 2)
        for q in rev_data["review"]:
            self.assertIn("is_correct", q)
            self.assertIn("content", q)
            if q["question_type"] == "short_answer":
                self.assertTrue(bool(q["correct_texts"]))
            else:
                self.assertTrue(any(opt["is_correct"] for opt in q["options"]))

        # Xác nhận bản chụp trong practice_reviews không đổi kể cả khi sửa câu hỏi trong ngân hàng
        orig_contents = [q["content"] for q in rev_data["review"]]
        with sqlite3.connect(self.work / "data" / "soictest.db") as conn:
            conn.execute("UPDATE questions SET content='Nội dung đã bị GV chỉnh sửa sau khi nộp'")
            conn.commit()
        review_after_edit = self.client.get_attempt_review(attempt["attempt_id"])
        self.assertTrue(review_after_edit["success"], review_after_edit)
        self.assertEqual([q["content"] for q in review_after_edit["review"]["review"]], orig_contents)

        # Kiểm tra kết quả GET_ATTEMPT_RESULT cũng đọc từ bản chụp và có room_type='practice'
        res_snap = self.client.get_attempt_result(attempt["attempt_id"])
        self.assertTrue(res_snap["success"], res_snap)
        self.assertEqual(res_snap["result"]["room_type"], "practice")
        self.assertEqual([q["content"] for q in res_snap["result"]["review"]], orig_contents)

        # Lượt cũ không có bản chụp trong practice_reviews: chỉ trả điểm, review=None, has_snapshot=0
        with sqlite3.connect(self.work / "data" / "soictest.db") as conn:
            conn.execute("DELETE FROM practice_reviews WHERE attempt_id=?", (attempt["attempt_id"],))
            conn.commit()
        rev_missing = self.client.get_attempt_review(attempt["attempt_id"])
        self.assertTrue(rev_missing["success"], rev_missing)
        self.assertEqual(rev_missing["review"]["has_snapshot"], 0)
        self.assertIsNone(rev_missing["review"]["review"])
        res_missing = self.client.get_attempt_result(attempt["attempt_id"])
        self.assertTrue(res_missing["success"], res_missing)
        self.assertEqual(res_missing["result"]["room_type"], "practice")
        self.assertIsNone(res_missing["result"]["review"])

        # 3. Giảng viên theo dõi kíp luyện tập thấy room_type='practice', unlimited_time=1; sau đó chủ động đóng ca
        self.assertTrue(self.client.logout()["success"])
        self._login("gv.huong@hust.edu.vn")
        prog = self.client.get_session_progress(sid_run)
        self.assertTrue(prog["success"], prog)
        self.assertEqual(prog["progress"]["room_type"], "practice")
        self.assertEqual(prog["progress"]["unlimited_time"], 1)
        closed = self.client.update_session_status(sid_run, "completed")
        self.assertTrue(closed["success"], closed)
        self.assertEqual(closed["status"], "completed")


class LegacyDbMigrationTests(unittest.TestCase):
    """Kiểm tra server tự migrate bảng exams cũ mà không mất dữ liệu cũ."""

    def test_old_exams_table_migrates_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            data_dir = tmp_dir / "data"
            data_dir.mkdir(parents=True, exist_ok=True)
            for name in ("schema.sql", "seed_sample.sql"):
                (data_dir / name).write_text((ROOT / "server" / "data" / name).read_text(encoding="utf-8"), encoding="utf-8")

            # Tạo DB từ schema chuẩn tại data/soictest.db rồi thay bảng exams bằng phiên bản cũ
            db_file = data_dir / "soictest.db"
            conn = sqlite3.connect(db_file)
            conn.executescript((ROOT / "server" / "data" / "schema.sql").read_text(encoding="utf-8"))
            conn.executescript((ROOT / "server" / "data" / "seed_sample.sql").read_text(encoding="utf-8"))
            conn.executescript(
                """
                PRAGMA foreign_keys = OFF;
                DROP TABLE IF EXISTS exams;
                CREATE TABLE exams (
                    exam_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    course_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    duration_minute INTEGER NOT NULL CHECK(duration_minute > 0),
                    question_count INTEGER NOT NULL CHECK(question_count > 0),
                    status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft', 'published')),
                    created_by INTEGER NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (course_id) REFERENCES courses(course_id) ON DELETE RESTRICT,
                    FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE RESTRICT
                );
                INSERT INTO exams (exam_id, course_id, title, duration_minute, question_count, status, created_by)
                VALUES (99, 1, 'Đề cũ trước migration', 30, 2, 'published', 2);
                PRAGMA foreign_keys = ON;
                """
            )
            conn.commit()
            conn.close()

            # Tìm cổng trống và khởi chạy binary server trỏ vào tmp_dir
            import socket
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]

            proc = subprocess.Popen(
                [str(SERVER_BIN), str(port)],
                cwd=str(tmp_dir),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            client = NetworkClient("127.0.0.1", port)
            try:
                connected = False
                for _ in range(40):
                    if client.connect():
                        connected = True
                        break
                    time.sleep(0.05)
                self.assertTrue(connected, "Không kết nối được tới server migration test")

                self.assertTrue(client.login("gv.nam@hust.edu.vn", "password123")["success"])
                exams = client.list_exams(course_id=1)
                self.assertTrue(exams["success"], exams)
                legacy = next((e for e in exams["exams"] if e["exam_id"] == 99), None)
                self.assertIsNotNone(legacy, exams)
                self.assertEqual(legacy["title"], "Đề cũ trước migration")
                self.assertEqual(legacy["mode"], "official")

                # Kiểm tra bảng exams sau migration cho phép duration_minute = 0 cho chế độ practice
                prac = client.create_exam(1, "Đề luyện sau migration", 0, 2, "published", mode="practice")
                self.assertTrue(prac["success"], prac)
            finally:
                client.close()
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)


if __name__ == "__main__":
    unittest.main()
