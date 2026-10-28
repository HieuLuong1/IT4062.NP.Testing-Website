-- JPA tạo users/teachers/students/user_sessions. Chỉ thêm bảng nghiệp vụ chưa có entity.
CREATE TABLE questions (id BIGINT PRIMARY KEY, created_by_teacher BIGINT);
CREATE TABLE exams (id BIGINT PRIMARY KEY, created_by BIGINT);
CREATE TABLE teacher_manage_rooms (teacher_id BIGINT, room_id BIGINT);
CREATE TABLE user_join_rooms (user_id BIGINT, room_id BIGINT);
CREATE TABLE sessions_in_rooms (id BIGINT PRIMARY KEY, belong_to_room BIGINT);
CREATE TABLE attempts (id BIGINT PRIMARY KEY, user_work BIGINT, belong_to_session BIGINT, status BIGINT,
 score NUMERIC(5,2), start_at TIMESTAMP WITH TIME ZONE, end_at TIMESTAMP WITH TIME ZONE);
