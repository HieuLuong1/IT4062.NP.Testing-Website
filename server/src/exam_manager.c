/*
 * =============================================================================
 * File: server/src/exam_manager.c
 * Mục đích: Quản lý Ngân hàng câu hỏi, Tạo đề thi và Quản lý phòng thi (Giảng viên).
 * =============================================================================
 *
 * LUỒNG PHỐI HỢP (DATA FLOW):
 *   Đầu vào: Các lệnh quản lý từ Giảng viên được điều phối từ protocol.c.
 *   Xử lý : Thao tác với các bảng Questions, Exams, ExamRooms trong SQLite.
 *            Nếu có chỉnh sửa đáp án câu hỏi hoặc mở/đóng phòng thi, phối hợp
 *            với exam_session.c / protocol.c để chấm lại điểm hoặc thông báo cho SV.
 *   Đầu ra : Trả danh sách câu hỏi, thông tin đề thi hoặc mã phòng 6 ký tự về Client.
 *
 * GỢI Ý CÁC TÍNH NĂNG CẦN XỬ LÝ:
 * 1. Quản lý Ngân hàng câu hỏi (Chức năng 7 & 14):
 *    - Thêm / sửa / xóa / lọc câu hỏi theo môn học và 4 mức độ khó
 *      (Dễ, Trung bình, Khó, Cực khó).
 *    - Hỗ trợ 3 dạng câu hỏi:
 *      + Chọn 1 đáp án đúng (Single Choice)
 *      + Chọn nhiều đáp án đúng (Multiple Choice)
 *      + Điền từ hoặc số ngắn (Short Answer / Fill-in-the-blank)
 *    - [Tính năng nâng cao] Câu hỏi tham số hóa (Parameterized Question):
 *      Lưu mẫu câu hỏi chứa biến động (VD: `{a}`, `{b}`) và công thức đáp án,
 *      để khi phát đề mỗi sinh viên nhận bộ số liệu khác nhau nhưng độ khó tương đương.
 * 2. Tạo bài thi / Đề thi (Chức năng 8 & 14):
 *    - Tạo đề bằng cách chọn câu hỏi thủ công hoặc bốc ngẫu nhiên theo ma trận độ khó.
 *    - [Tính năng nâng cao] Tạo đề theo chuỗi (Kíp 1 -> Kíp 2):
 *      Cho phép chọn một đề thi kíp trước làm gốc, giữ lại X% câu hỏi cũ và
 *      bốc ngẫu nhiên (100 - X)% câu hỏi mới cùng độ khó từ ngân hàng.
 *    - [Tính năng nâng cao] Sửa đáp án tự động chấm lại (Auto-regrade):
 *      Khi Giảng viên cập nhật lại đáp án đúng của câu hỏi trong đề thi, tự động
 *      quét các bài làm đã nộp của đề đó để tính lại điểm và lưu log.
 * 3. Tạo & Quản lý danh sách Phòng thi (Chức năng 5 & 6):
 *    - Gắn 1 đề thi vào phòng thi, cấu hình thời lượng làm bài (phút), thời gian
 *      đóng/mở, và chế độ phòng: **Thi thật (OFFICIAL)** hoặc **Luyện tập (PRACTICE)**.
 *    - Sinh tự động **Mã phòng gồm 6 ký tự** (chữ hoa + số, duy nhất) để SV nhập.
 *    - Cho phép Giảng viên xem danh sách các phòng thi, mở phòng bắt đầu thi
 *      hoặc đóng phòng kết thúc thi.
 * =============================================================================
 */

/* Chức năng tạo phòng được tách sang exam_room.c để không trộn với câu hỏi/đề.
 * API tích hợp: exam_room.h, hàm room_handle_create(). */
#include "../include/server.h"
