/*
 * =============================================================================
 * File: server/include/server.h
 * Mục đích: Header dùng chung cho toàn bộ các module của C TCP Server.
 * =============================================================================
 *
 * GỢI Ý CẤU TRÚC & THÀNH PHẦN NÊN KHAI BÁO TẠI ĐÂY:
 *
 * 1. Các hằng số cấu hình mạng & nghiệp vụ:
 *    - Cổng lắng nghe mặc định (VD: 8080), số kết nối tối đa, kích thước buffer.
 *    - Ngưỡng cảnh báo chuyển cửa sổ tối đa (3 lần), tỷ lệ thời gian tối thiểu
 *      được phép nộp bài sớm ở chế độ Thi thật (2/3 thời gian).
 *
 * 2. Cấu trúc quản lý phiên kết nối của từng Client (Client Session):
 *    - Lưu socket_fd, địa chỉ IP, bộ đệm nhận dữ liệu riêng (recv_buffer) để
 *      ghép các mảnh gói tin TCP chưa hoàn chỉnh.
 *    - Lưu trạng thái đăng nhập hiện tại của kết nối đó: user_id, role (Admin /
 *      Teacher / Student), và room_id / attempt_id nếu đang trong phòng thi.
 *
 * 3. Khai báo nguyên mẫu hàm (Function Prototypes) kết nối giữa các file:
 *    - Nhóm hàm DB (db.c)
 *    - Nhóm hàm phân tích & đóng gói bản tin (protocol.c)
 *    - Nhóm hàm nghiệp vụ (auth.c, exam_manager.c, exam_session.c)
 * =============================================================================
 */

#ifndef SOICTEST_SERVER_H
#define SOICTEST_SERVER_H

#endif /* SOICTEST_SERVER_H */
