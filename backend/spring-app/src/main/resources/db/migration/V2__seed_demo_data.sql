-- ========================================================
-- 1. BẢNG USERS (Người dùng hệ thống)
-- ========================================================
INSERT INTO users (id, username, fullname, password_hash, role, is_locked) VALUES
(1, 'admin', 'Quản trị viên Hệ thống', '$2a$10$N.zmdr9k7uOCQb376NoUnuTJ8iAt6Z5EHsM8lE9lBOsl7iKTVKIUi', 'ADMIN', FALSE),
(2, 'teacher1', 'TS. Nguyễn Văn A', '$2a$10$N.zmdr9k7uOCQb376NoUnuTJ8iAt6Z5EHsM8lE9lBOsl7iKTVKIUi', 'TEACHER', FALSE),
(3, 'student1', 'Lương Quý Hiệu', '$2a$10$N.zmdr9k7uOCQb376NoUnuTJ8iAt6Z5EHsM8lE9lBOsl7iKTVKIUi', 'STUDENT', FALSE),
(4, 'student2', 'Trần Thị Mai', '$2a$10$N.zmdr9k7uOCQb376NoUnuTJ8iAt6Z5EHsM8lE9lBOsl7iKTVKIUi', 'STUDENT', FALSE)
ON CONFLICT (id) DO NOTHING;

-- Đồng bộ sequence cho bảng users
SELECT setval('users_id_seq', (SELECT MAX(id) FROM users));

-- ========================================================
-- 2. BẢNG TEACHERS & STUDENTS (Phân loại người dùng)
-- ========================================================
INSERT INTO teachers (teacherid, major, department) VALUES
(2, 'Khoa học Máy tính', 'Bộ môn Mạng và Truyền thông Máy tính')
ON CONFLICT (teacherid) DO NOTHING;

INSERT INTO students (studentid, major, year_of_study) VALUES
(3, 'Công nghệ Thông tin', 3),
(4, 'Kỹ thuật Phần mềm', 3)
ON CONFLICT (studentid) DO NOTHING;

-- ========================================================
-- 3. BẢNG COURSES & TEACHER_COURSES (Học phần)
-- ========================================================
INSERT INTO courses (id, code, name) VALUES
(1, 'IT4062', 'Lập trình mạng'),
(2, 'IT3080', 'Mạng máy tính')
ON CONFLICT (id) DO NOTHING;

SELECT setval('courses_id_seq', (SELECT MAX(id) FROM courses));

INSERT INTO teacher_courses (teacher_id, course_id) VALUES
(2, 1),
(2, 2)
ON CONFLICT (teacher_id, course_id) DO NOTHING;

-- ========================================================
-- 4. BẢNG QUESTIONS (Ngân hàng câu hỏi trắc nghiệm & tự luận)
-- difficulty: 1 (Dễ), 2 (Trung bình), 3 (Khó), 4 (Rất khó)
-- questiontype: 'MULTIPLE_CHOICE', 'TRUE_FALSE', 'SHORT_ANSWER'
-- ========================================================
INSERT INTO questions (id, questiontype, content, difficulty, belong_to_course, created_by_teacher) VALUES
(1, 'MULTIPLE_CHOICE', 'Hàm nào trong hệ thống Socket C POSIX dùng để liên kết socket với một IP và Port xác định?', 1, 1, 2),
(2, 'TRUE_FALSE', 'Giao thức UDP là giao thức tin cậy và có cơ chế bắt tay 3 bước.', 1, 1, 2),
(3, 'SHORT_ANSWER', 'Tên giao thức tầng giao vận cung cấp kênh truyền tin cậy, có hướng kết nối (viết hoa 3 chữ cái)?', 1, 1, 2)
ON CONFLICT (id) DO NOTHING;

SELECT setval('questions_id_seq', (SELECT MAX(id) FROM questions));

-- ========================================================
-- 5. BẢNG QUESTION_OPTIONS & QUESTION_SHORT_ANSWERS (Đáp án)
-- ========================================================
-- Options cho Câu hỏi 1 (MULTIPLE_CHOICE)
INSERT INTO question_options (id, question_id, content, is_correct) VALUES
(1, 1, 'bind()', TRUE),
(2, 1, 'connect()', FALSE),
(3, 1, 'listen()', FALSE),
(4, 1, 'accept()', FALSE)
ON CONFLICT (id) DO NOTHING;

-- Options cho Câu hỏi 2 (TRUE_FALSE)
INSERT INTO question_options (id, question_id, content, is_correct) VALUES
(5, 2, 'True', FALSE),
(6, 2, 'False', TRUE)
ON CONFLICT (id) DO NOTHING;

SELECT setval('question_options_id_seq', (SELECT MAX(id) FROM question_options));

-- Đáp án chuẩn cho Câu hỏi 3 (SHORT_ANSWER)
INSERT INTO question_short_answers (id, question_id, answer_text) VALUES
(1, 3, 'TCP')
ON CONFLICT (id) DO NOTHING;

SELECT setval('question_short_answers_id_seq', (SELECT MAX(id) FROM question_short_answers));

-- ========================================================
-- 6. BẢNG EXAMS & EXAM_QUESTIONS (Đề thi)
-- status: 0: Draft, 1: Published, 2: Archived
-- ========================================================
INSERT INTO exams (id, status, title, created_by, duration_minutes, question_count) VALUES
(1, 1, 'Bài thi trắc nghiệm Lập trình mạng Giữa kỳ', 2, 45, 3)
ON CONFLICT (id) DO NOTHING;

SELECT setval('exams_id_seq', (SELECT MAX(id) FROM exams));

INSERT INTO exam_questions (exam_id, question_id) VALUES
(1, 1),
(1, 2),
(1, 3)
ON CONFLICT (exam_id, question_id) DO NOTHING;

-- ========================================================
-- 7. BẢNG EXAM_ROOMS & PHÂN QUYỀN PHÒNG
-- mode: 'REAL', 'PRACTICE' | visibility: 'PUBLIC', 'PRIVATE'
-- ========================================================
INSERT INTO exam_rooms (id, room_code, name, term_name, mode, visibility, belong_to_course) VALUES
(1, 'LTM001', 'Phòng thi Trực tuyến LTM - K66', '2026.1', 'REAL', 'PUBLIC', 1)
ON CONFLICT (id) DO NOTHING;

SELECT setval('exam_rooms_id_seq', (SELECT MAX(id) FROM exam_rooms));

INSERT INTO teacher_manage_rooms (teacher_id, room_id) VALUES
(2, 1)
ON CONFLICT (teacher_id, room_id) DO NOTHING;

INSERT INTO user_join_rooms (user_id, room_id) VALUES
(3, 1),
(4, 1)
ON CONFLICT (user_id, room_id) DO NOTHING;

-- ========================================================
-- 8. BẢNG SESSIONS_IN_ROOMS (Ca thi trong phòng)
-- status: 0: Scheduled, 1: Active, 2: Completed
-- ========================================================
INSERT INTO sessions_in_rooms (id, start_time, end_time, session_name, status, belong_to_room, have_exam) VALUES
(1, CURRENT_TIMESTAMP - INTERVAL '1 hour', CURRENT_TIMESTAMP + INTERVAL '2 hours', 'Ca thi 1 - Sáng thứ 7', 1, 1, 1)
ON CONFLICT (id) DO NOTHING;

SELECT setval('sessions_in_rooms_id_seq', (SELECT MAX(id) FROM sessions_in_rooms));

-- ========================================================
-- 9. BẢNG ATTEMPTS & CHI TIẾT BÀI LÀM CỦA SINH VIÊN
-- status: 0: In Progress, 1: Completed, 2: Abandoned
-- ========================================================
INSERT INTO attempts (id, start_at, end_at, score, status, violation_count, user_work, belong_to_session) VALUES
(1, CURRENT_TIMESTAMP - INTERVAL '30 minutes', CURRENT_TIMESTAMP - INTERVAL '5 minutes', 10.00, 1, 0, 3, 1)
ON CONFLICT (id) DO NOTHING;

SELECT setval('attempts_id_seq', (SELECT MAX(id) FROM attempts));

-- Câu hỏi trong bài thi của sinh viên
INSERT INTO attempt_question (id, attempt_id, question_id) VALUES
(1, 1, 1),
(2, 1, 2),
(3, 1, 3)
ON CONFLICT (attempt_id, question_id) DO NOTHING;

SELECT setval('attempt_question_id_seq', (SELECT MAX(id) FROM attempt_question));

-- Sinh viên trả lời câu hỏi
INSERT INTO answers (id, answer_text, score, is_correct, belong_to_attempt_question) VALUES
(1, NULL, 3.33, TRUE, 1),
(2, NULL, 3.33, TRUE, 2),
(3, 'TCP', 3.34, TRUE, 3)
ON CONFLICT (id) DO NOTHING;

SELECT setval('answers_id_seq', (SELECT MAX(id) FROM answers));

-- Chọn đáp án trắc nghiệm
INSERT INTO answer_options (answer_id, option_id) VALUES
(1, 1),
(2, 6)
ON CONFLICT (answer_id, option_id) DO NOTHING;

-- Ghi nhận sự kiện đặc biệt (ví dụ: chuyển tab, ngắt mạng)
INSERT INTO special_event (id, occured_at, event_type, details, belong_to_attempt) VALUES
(1, CURRENT_TIMESTAMP - INTERVAL '20 minutes', 'TAB_BLUR', '{"reason": "lost_focus", "duration_sec": 3}'::jsonb, 1)
ON CONFLICT (id) DO NOTHING;

SELECT setval('special_event_id_seq', (SELECT MAX(id) FROM special_event));

-- Ghi log hành động hệ thống
INSERT INTO activity_logs (id, actor_user_id, action, target_type, target_id, details) VALUES
(1, 1, 'INIT_SYSTEM', 'SYSTEM', '0', '{"status": "Seed data initialized successfully"}'::jsonb)
ON CONFLICT (id) DO NOTHING;

SELECT setval('activity_logs_id_seq', (SELECT MAX(id) FROM activity_logs));