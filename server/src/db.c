/*
 * =============================================================================
 * File: server/src/db.c
 * Mục đích: Quản lý kết nối SQLite3 và các thao tác cơ sở dữ liệu nền tảng.
 * =============================================================================
 *
 * LUỒNG PHỐI HỢP (DATA FLOW):
 *   Đầu vào: Đường dẫn tới file DB (VD: "data/soictest.db") khi Server khởi động.
 *   Xử lý : Mở kết nối sqlite3*, chạy file "data/schema.sql" để tạo bảng nếu
 *            chưa có, và cung cấp con trỏ DB cho các module nghiệp vụ truy vấn.
 *
 * GỢI Ý TRIỂN KHAI:
 * 1. Khởi tạo DB:
 *    - Dùng `sqlite3_open()` để mở file DB.
 *    - Thực thi lệnh `PRAGMA foreign_keys = ON;` để SQLite kiểm tra ràng buộc khóa ngoại.
 *    - Đọc nội dung `server/data/schema.sql` và chạy bằng `sqlite3_exec()` để
 *      tự động khởi tạo cấu trúc bảng ngay lần chạy đầu tiên.
 * 2. Lưu ý bảo mật & chống lỗi ký tự đặc biệt:
 *    - Khi viết các câu truy vấn có tham số từ người dùng (email, nội dung câu hỏi,
 *      đáp án điền từ...), nên dùng Prepared Statements (`sqlite3_prepare_v2`,
 *      `sqlite3_bind_text`, `sqlite3_step`, `sqlite3_finalize`) thay vì ghép chuỗi
 *      `sprintf` để tránh lỗi khi nội dung câu hỏi có dấu nháy đơn/kép.
 * =============================================================================
 */

#include "../include/server.h"
