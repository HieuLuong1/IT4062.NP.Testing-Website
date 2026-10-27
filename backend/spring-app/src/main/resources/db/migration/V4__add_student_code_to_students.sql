-- Migration V4: Thêm cột student_code (Mã số sinh viên) vào bảng students
ALTER TABLE students ADD COLUMN student_code VARCHAR(20) UNIQUE;

-- Cập nhật dữ liệu mẫu cho sinh viên có sẵn từ seed V2
UPDATE students SET student_code = '20210001' WHERE studentid = 3;
UPDATE students SET student_code = '20210002' WHERE studentid = 4;

-- Tạo index cho tra cứu MSSV
CREATE INDEX IF NOT EXISTS idx_students_student_code ON students(student_code);
