PRAGMA foreign_keys = ON;

-- 1. NGƯỜI DÙNG (USERS)
-- password_hash mẫu dùng chuỗi giả lập SHA-256 của 'password123'
INSERT INTO users (user_id, username, password_hash, fullname, role, status) VALUES
(1, 'admin@hust.edu.vn', 'ef92b778bafe771e89245b89ecbc08a44a4e166c06659911881f383d4473e94f', 'Quản Trị Viên', 'admin', 'approved'),
(2, 'gv.nam@hust.edu.vn', 'ef92b778bafe771e89245b89ecbc08a44a4e166c06659911881f383d4473e94f', 'ThS. Nguyễn Văn Nam', 'teacher', 'approved'),
(3, 'gv.huong@hust.edu.vn', 'ef92b778bafe771e89245b89ecbc08a44a4e166c06659911881f383d4473e94f', 'TS. Lê Thị Hương', 'teacher', 'approved'),
(4, 'sv.an20230001@sis.hust.edu.vn', 'ef92b778bafe771e89245b89ecbc08a44a4e166c06659911881f383d4473e94f', 'Trần Văn An', 'student', 'approved'),
(5, 'sv.binh20230002@sis.hust.edu.vn', 'ef92b778bafe771e89245b89ecbc08a44a4e166c06659911881f383d4473e94f', 'Lê Thị Bình', 'student', 'approved'),
(6, 'sv.cuong20230003@sis.hust.edu.vn', 'ef92b778bafe771e89245b89ecbc08a44a4e166c06659911881f383d4473e94f', 'Hoàng Văn Cường', 'student', 'pending');

-- 2. THÔNG TIN BỔ SUNG (TEACHERS & STUDENTS)
INSERT INTO teachers (teacher_id, school, major) VALUES
(2, 'SOICT', 'Khoa học Máy tính'),
(3, 'SOICT', 'Mạng máy tính và Truyền thông');

INSERT INTO students (student_id, school, major) VALUES
(4, 'SOICT', 'Công nghệ Thông tin'),
(5, 'SOICT', 'Kỹ thuật Máy tính'),
(6, 'SOICT', 'Khoa học Máy tính');

-- 3. HỌC PHẦN & CHƯƠNG MỤC
INSERT INTO courses (course_id, course_name) VALUES
(1, 'IT4062 - Lập trình mạng'),
(2, 'IT3080 - Mạng máy tính');

INSERT INTO teacher_courses (teacher_id, course_id) VALUES
(2, 1),
(3, 1),
(3, 2);

INSERT INTO chapters (chapter_id, course_id, title) VALUES
(1, 1, 'Chương 1: Tổng quan Socket POSIX'),
(2, 1, 'Chương 2: TCP Stream & Xử lý Framing'),
(3, 1, 'Chương 3: I/O Multiplexing (select/poll)');

-- 4. NGÂN HÀNG CÂU HỎI
-- Câu 1: Trắc nghiệm 1 đáp án (Single Choice)
INSERT INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(1, 2, 2, 'Giao thức TCP là byte-stream, điều gì xảy ra nếu bên gửi gọi send() 2 lần liên tiếp các chuỗi nhỏ?', 'single_choice', 'medium');

INSERT INTO question_options (option_id, question_id, content, is_correct) VALUES
(1, 1, 'Bên nhận luôn nhận đúng 2 lần qua 2 lần gọi recv() tương ứng.', 0),
(2, 1, 'Dữ liệu có thể bị dính vào nhau thành một khối trong bộ đệm nhận (Packet Sticking).', 1),
(3, 1, 'Bản tin thứ hai bị hủy bỏ nếu bên nhận chưa kịp đọc bản tin thứ nhất.', 0),
(4, 1, 'Hệ điều hành tự động chèn dấu ngắt dòng vào giữa hai lần gửi.', 0);

-- Câu 2: Trắc nghiệm nhiều đáp án (Multiple Choice)
INSERT INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(2, 3, 2, 'Những hàm nào sau đây trong C dùng để giám sát đồng thời nhiều File Descriptor (I/O Multiplexing)?', 'multiple_choice', 'easy');

INSERT INTO question_options (option_id, question_id, content, is_correct) VALUES
(5, 2, 'select()', 1),
(6, 2, 'fork()', 0),
(7, 2, 'poll()', 1),
(8, 2, 'pthread_create()', 0);

-- Câu 3: Câu hỏi điền câu trả lời ngắn (Short Answer)
INSERT INTO questions (question_id, chapter_id, created_by, content, question_type, difficulty) VALUES
(3, 1, 3, 'Tên cờ socket nào trong setsockopt() giúp server tái sử dụng ngay địa chỉ IP và Port vừa đóng (tránh lỗi Address already in use)?', 'short_answer', 'medium');

INSERT INTO question_short_answers (short_ans_id, question_id, answer_text) VALUES
(1, 3, 'SO_REUSEADDR'),
(2, 3, 'SO_REUSEPORT');

-- 5. ĐỀ THI (EXAMS)
INSERT INTO exams (exam_id, course_id, created_by, title, duration_minute, question_count, status) VALUES
(1, 1, 2, 'Đề thi Giữa kỳ Lập trình mạng - Kíp 1', 15, 3, 'published');

-- 6. PHÒNG THI & GHI DANH (EXAM ROOMS & ROOM STUDENTS)
INSERT INTO exam_rooms (room_id, room_code, room_name, type, visibility, managed_by) VALUES
(1, 'NET101', 'Phòng thi Trắc nghiệm LTM Kíp Sáng', 'official', 'public', 2),
(2, 'PRAC01', 'Phòng tự luyện tập kiến thức Socket', 'practice', 'public', 3);

INSERT INTO room_students (room_id, student_id, status) VALUES
(1, 4, 'active'),
(1, 5, 'active');

-- 7. CA THI (SESSIONS)
INSERT INTO sessions (session_id, room_id, exam_id, session_name, start_time, end_time, status) VALUES
(1, 1, 1, 'Ca thi 08h00 - 08h30', '2026-11-09 08:00:00', '2026-11-09 08:30:00', 'running');

-- 8. BÀI LÀM & CHI TIẾT ĐÁP ÁN MẪU (ATTEMPTS, ATTEMPT_QUESTIONS & ANSWERS)
-- Sinh viên 4 (Trần Văn An) đang làm bài
INSERT INTO attempts (attempt_id, session_id, student_id, start_at, submit_at, score, violation_count, status) VALUES
(1, 1, 4, '2026-11-09 08:02:10', NULL, 0.0, 1, 'in_progress');

INSERT INTO attempt_questions (attempt_question_id, attempt_id, question_id) VALUES
(1, 1, 1),
(2, 1, 2),
(3, 1, 3);

-- Sinh viên 4 đã chọn trước đáp án cho câu 1 và câu 3
INSERT INTO answers (answer_id, attempt_question_id, selected_option_id, answer_text, is_correct, score) VALUES
(1, 1, 2, NULL, 1, 3.33),
(2, 3, NULL, 'SO_REUSEADDR', 1, 3.33);

-- 9. SỰ KIỆN ĐẶC BIỆT / GIAN LẬN (SPECIAL EVENTS)
INSERT INTO special_events (event_id, session_id, attempt_id, title, details, time) VALUES
(1, 1, 1, 'FOCUS_LOST', 'Cảnh báo lần 1: Ứng dụng client mất tiêu điểm (Alt+Tab)', '2026-11-09 08:05:22');

-- Bổ sung lượt thi ĐÃ NỘP (submitted) cho Sinh viên 5 (Lê Thị Bình) kèm chi tiết từng câu
INSERT INTO attempts (attempt_id, session_id, student_id, start_at, submit_at, score, violation_count, status) VALUES
(2, 1, 5, '2026-11-09 08:01:00', '2026-11-09 08:14:30', 6.67, 0, 'submitted');

INSERT INTO attempt_questions (attempt_question_id, attempt_id, question_id) VALUES
(4, 2, 1),
(5, 2, 2),
(6, 2, 3);

INSERT INTO answers (answer_id, attempt_question_id, selected_option_id, answer_text, is_correct, score) VALUES
(3, 4, 2, NULL, 1, 3.33),                  -- Câu 1: Đúng
(4, 5, 6, NULL, 0, 0.0),                   -- Câu 2: Sai (chọn fork)
(5, 6, NULL, 'SO_REUSEADDR', 1, 3.34);     -- Câu 3: Đúng

-- Thêm một vài sinh viên & bài nộp mẫu nữa để đồ thị phổ điểm lên cột đẹp
INSERT INTO users (user_id, username, password_hash, fullname, role, status) VALUES
(7, 'sv.dung20230004@sis.hust.edu.vn', 'ef92b778bafe771e89245b89ecbc08a44a4e166c06659911881f383d4473e94f', 'Phạm Minh Dũng', 'student', 'approved'),
(8, 'sv.em20230005@sis.hust.edu.vn', 'ef92b778bafe771e89245b89ecbc08a44a4e166c06659911881f383d4473e94f', 'Đỗ Thu Hà', 'student', 'approved'),
(9, 'sv.giang20230006@sis.hust.edu.vn', 'ef92b778bafe771e89245b89ecbc08a44a4e166c06659911881f383d4473e94f', 'Vũ Hoàng Giang', 'student', 'approved');

INSERT INTO students (student_id, school, major) VALUES
(7, 'SOICT', 'Công nghệ Thông tin'),
(8, 'SOICT', 'An toàn Thông tin'),
(9, 'SOICT', 'Khoa học Máy tính');

INSERT INTO attempts (attempt_id, session_id, student_id, start_at, submit_at, score, violation_count, status) VALUES
(3, 1, 7, '2026-11-09 08:00:30', '2026-11-09 08:12:10', 10.0, 0, 'submitted'),
(4, 1, 8, '2026-11-09 08:01:15', '2026-11-09 08:14:55', 3.33, 0, 'submitted'),
(5, 1, 9, '2026-11-09 08:02:00', '2026-11-09 08:13:40', 8.5, 0, 'submitted');

INSERT INTO room_students (room_id, student_id, status) VALUES
(1, 7, 'active'),
(1, 8, 'active'),
(1, 9, 'active');

-- Cập nhật dữ liệu 
-- Cập nhật chi tiết bài làm cho Dũng (3), Hà (4), Giang (5)
INSERT INTO attempt_questions (attempt_question_id, attempt_id, question_id) VALUES
(7, 3, 1), (8, 3, 2), (9, 3, 3),
(10, 4, 1), (11, 4, 2), (12, 4, 3),
(13, 5, 1), (14, 5, 2), (15, 5, 3);

INSERT INTO answers (answer_id, attempt_question_id, selected_option_id, answer_text, is_correct, score) VALUES
-- Dũng (attempt_id = 3): đúng 3/3 -> 10.00
(6, 7, 2, NULL, 1, 3.33),
(7, 8, 5, NULL, 1, 3.33),
(8, 9, NULL, 'SO_REUSEADDR', 1, 3.34),

-- Hà (attempt_id = 4): sai câu 1 (chọn 1), sai câu 2 (chọn 6), đúng câu 3 -> 3.33
(9, 10, 1, NULL, 0, 0.0),
(10, 11, 6, NULL, 0, 0.0),
(11, 12, NULL, 'so_reuseaddr', 1, 3.33),

-- Giang (attempt_id = 5): đúng câu 1 (chọn 2), đúng câu 2 (chọn 7), sai câu 3 -> 6.67
(12, 13, 2, NULL, 1, 3.33),
(13, 14, 7, NULL, 1, 3.34),
(14, 15, NULL, 'SO_KEEPALIVE', 0, 0.0);

UPDATE attempts SET score = 10.00 WHERE attempt_id = 3;
UPDATE attempts SET score = 3.33 WHERE attempt_id = 4;
UPDATE attempts SET score = 6.67 WHERE attempt_id = 5;