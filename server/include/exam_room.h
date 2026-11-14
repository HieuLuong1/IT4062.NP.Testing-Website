/* Tạo phòng thi: giao diện tích hợp giữa bộ điều phối TCP và SQLite. */
#ifndef SOICTEST_EXAM_ROOM_H
#define SOICTEST_EXAM_ROOM_H

#include <stddef.h>
#include <sqlite3.h>

#define ROOM_NAME_MAX 200 /* Số byte UTF-8, không tính byte NUL. */
#define ROOM_REPLY_SIZE 256 /* Đủ chứa một phản hồi OK hoặc ERR, gồm LF và NUL. */

/**
 * @brief Xử lý một lệnh CREATE_ROOM đã được tách khỏi luồng TCP.
 * @param db Kết nối SQLite đã nạp schema và bật foreign_keys.
 * @param user_id ID lấy từ phiên đăng nhập trên server; 0 nếu chưa đăng nhập.
 * Không lấy ID từ nội dung client gửi. Hàm kiểm tra lại quyền trong DB.
 * @param command Dòng UTF-8 kết thúc NUL, đã bỏ LF/CRLF.
 * @param reply Bộ đệm phản hồi; kết quả luôn có LF nếu capacity đủ.
 * @param capacity Dung lượng reply, nên dùng ROOM_REPLY_SIZE.
 * @return 0 nếu tạo thành công, -1 nếu bị từ chối hoặc có lỗi.
 * Hàm chỉ tạo phòng; đề thi và lịch thi thuộc bảng sessions.
 */
int room_handle_create(sqlite3 *db, int user_id, const char *command,
                       char *reply, size_t capacity);

#endif
