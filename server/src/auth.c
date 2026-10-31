/*
 * =============================================================================
 * File: server/src/auth.c
 * Mục đích: Xử lý Xác thực, Phân quyền, Quản lý tài khoản (Admin) và Nhật ký (Log).
 * =============================================================================
 *
 * LUỒNG PHỐI HỢP (DATA FLOW):
 *   Đầu vào: Các lệnh liên quan tới tài khoản và log được điều phối từ protocol.c.
 *   Xử lý : Kiểm tra điều kiện nghiệp vụ, truy vấn/cập nhật bảng Users & Logs
 *            trong SQLite, cập nhật trạng thái phiên đăng nhập của Client.
 *   Đầu ra : Trả kết quả thành công/thất bại kèm thông tin vai trò (Role) về Client.
 *
 * GỢI Ý CÁC TÍNH NĂNG CẦN XỬ LÝ:
 * 1. Đăng ký tài khoản (Chức năng 1):
 *    - Kiểm tra định dạng email ĐHBK Hà Nội:
 *      + Sinh viên  : đuôi `@sis.hust.edu.vn`
 *      + Giảng viên : đuôi `@hust.edu.vn`
 *    - Tài khoản mới tạo mặc định có trạng thái `PENDING` (Chờ Admin duyệt).
 * 2. Đăng nhập & Đăng xuất (Chức năng 2):
 *    - Kiểm tra email & mật khẩu trong DB.
 *    - Chỉ cho phép đăng nhập khi trạng thái tài khoản là `ACTIVE`.
 *    - Chống đăng nhập trùng lặp: Kiểm tra danh sách Client đang kết nối xem
 *      `user_id` này đã đăng nhập ở thiết bị khác chưa; nếu rồi thì từ chối.
 * 3. Quản trị tài khoản - Dành cho Admin (Chức năng 3):
 *    - Lấy danh sách các tài khoản đang chờ duyệt (`PENDING`) hoặc toàn bộ tài khoản.
 *    - Phê duyệt tài khoản (`PENDING` -> `ACTIVE`), từ chối hoặc khóa tài khoản (`LOCKED`).
 * 4. Theo dõi Log hệ thống (Chức năng 4):
 *    - Viết 1 hàm tiện ích dùng chung (VD: `write_system_log(...)`) để mọi module
 *      khác có thể gọi khi có sự kiện quan trọng (Đăng nhập, Tạo phòng, Nộp bài,
 *      Cảnh báo chuyển cửa sổ...).
 *    - Cung cấp lệnh cho Admin truy vấn và lọc danh sách log theo thời gian/loại sự kiện.
 * =============================================================================
 */

#include "../include/server.h"
