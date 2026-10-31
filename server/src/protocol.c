/*
 * =============================================================================
 * File: server/src/protocol.c
 * Mục đích: Phân tích bản tin nhận được (Parser), điều phối lệnh (Dispatcher)
 *           và đóng gói bản tin phản hồi / thông báo đẩy (Server Push).
 * =============================================================================
 *
 * LUỒNG PHỐI HỢP (DATA FLOW):
 *   Đầu vào: 1 dòng bản tin hoàn chỉnh (đã cắt bỏ '\n') từ main.c + thông tin Client gửi.
 *   Xử lý :
 *     1. Tách Mã lệnh (Command/Opcode) và các tham số (Payload).
 *     2. Kiểm tra quyền truy cập cơ bản (VD: các lệnh tạo đề/phòng thi yêu cầu
 *        Client đó phải đăng nhập với vai trò Giảng viên).
 *     3. Gọi hàm xử lý tương ứng ở:
 *        - auth.c         (Đăng ký, Đăng nhập, Duyệt tài khoản, Xem Log)
 *        - exam_manager.c (Câu hỏi, Đề thi, Quản lý phòng thi)
 *        - exam_session.c (Vào phòng, Lưu đáp án, Báo chuyển cửa sổ, Nộp bài, Thống kê)
 *   Đầu ra : Đóng gói kết quả kèm ký tự '\n' ở cuối và gửi qua socket (send).
 *
 * GỢI Ý TRIỂN KHAI:
 * 1. Thống nhất định dạng bản tin giữa C và Python:
 *    - Cách 1 (Đơn giản, dễ xử lý bằng strtok/sscanf trong C):
 *      + Request : COMMAND|arg1|arg2|...|\n
 *      + Response: STATUS_CODE|COMMAND|message_or_data|\n
 *      + Push    : PUSH|EVENT_NAME|data|\n
 *    - Cách 2: Dùng chuỗi JSON trên 1 dòng kết thúc bằng '\n'.
 * 2. Viết hàm tiện ích gửi dữ liệu an toàn (send_all / send_packet):
 *    - Đảm bảo mọi bản tin gửi từ Server về Client luôn có '\n' ở cuối.
 * 3. Viết hàm phát tán thông báo theo phòng (broadcast_to_room):
 *    - Duyệt danh sách các Client đang kết nối và đang ở trong cùng `room_id`,
 *      gửi bản tin `PUSH|...` tới từng socket (dùng khi mở phòng thi, đồng bộ
 *      thời gian đếm ngược, hoặc cưỡng chế thu bài).
 * =============================================================================
 */

#include "../include/server.h"

