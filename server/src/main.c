/*
 * =============================================================================
 * File: server/src/main.c
 * Mục đích: Điểm khởi chạy (Entry Point) và Vòng lặp sự kiện mạng chính (Event Loop).
 * =============================================================================
 *
 * LUỒNG PHỐI HỢP (DATA FLOW):
 *   [Khởi tạo DB (db.c)]
 *         |
 *         v
 *   [Mở TCP Socket lắng nghe] ---> [Vòng lặp select() / poll()]
 *                                       |-- Có kết nối mới -> accept() & lưu vào danh sách Client
 *                                       |-- Có dữ liệu đến -> recv() vào buffer riêng của Client
 *                                       |                     -> Khi gặp '\n', chuyển chuỗi cho protocol.c
 *                                       |-- Mỗi 1 giây (timeout của select) -> Gọi hàm kiểm tra
 *                                           đếm ngược & tự thu bài hết giờ ở exam_session.c
 *
 * GỢI Ý TRIỂN KHAI:
 * 1. Khởi tạo Socket:
 *    - Dùng socket(AF_INET, SOCK_STREAM, 0), bật SO_REUSEADDR để tránh lỗi
 *      "Address already in use" khi bật/tắt server liên tục lúc debug.
 * 2. Đa hợp I/O (I/O Multiplexing):
 *    - Khuyến khích dùng select() hoặc poll() kết hợp mảng quản lý các Client
 *      đang kết nối. Cách này giúp Server dễ dàng duyệt qua danh sách Client
 *      trong cùng 1 phòng thi để gửi thông báo đồng loạt (Broadcast / Server Push)
 *      mà không lo xung đột luồng (race condition).
 * 3. Xử lý bộ đệm TCP (Stream Buffering):
 *    - Lưu ý TCP là dòng byte liên tục (1 lần recv() có thể chứa nửa câu lệnh,
 *      hoặc 2 câu lệnh dính liền nhau). Hãy cộng dồn byte vào buffer của từng
 *      Client và cắt theo ký tự '\n' trước khi đẩy sang protocol.c.
 * =============================================================================
 */

#include <stdio.h>
#include "../include/server.h"

int main(int argc, char *argv[]) {
    (void)argc;
    (void)argv;
    printf("[SOICTest] C TCP Server skeleton ready.\n");
    return 0;
}
