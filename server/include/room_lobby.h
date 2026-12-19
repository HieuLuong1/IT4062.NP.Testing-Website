/* Phòng của giảng viên, lịch kíp và phòng chờ dùng DB/phiên đăng nhập chung. */
#ifndef SOICTEST_ROOM_LOBBY_H
#define SOICTEST_ROOM_LOBBY_H
#include <sqlite3.h>
#include <stddef.h>

/**
 * @brief Xử lý LIST_TEACHER_ROOMS và GET_ROOM_DETAILS.
 * @param db Kết nối dùng chung; không đóng ở handler.
 * @param user_id ID từ ClientSession đã xác thực; 0 nếu chưa đăng nhập.
 * @param command Một dòng đã bỏ LF/CRLF, kết thúc NUL.
 * @param reply Bộ đệm phản hồi; dùng BUFFER_SIZE ở dispatcher.
 * @param capacity Dung lượng reply, tính cả NUL.
 * @return 0 nếu thành công, -1 nếu lỗi; ghi OK/ERR kết thúc LF vào reply.
 * LIST_TEACHER_ROOMS|cursor trả tối đa 20 phòng, ID giảm dần; cursor=0 bắt đầu, next_cursor=0 kết thúc.
 * Đồng bộ kíp thi thật quá giờ sang completed trước khi trả chi tiết; không tạo đề/kíp.
 */
int room_lobby_handle(sqlite3 *db, int user_id, const char *command,
                      char *reply, size_t capacity);
/* Đánh dấu kíp thi thật quá giờ là completed; không tự nộp/chấm lượt làm bài. */
int room_lobby_expire_sessions(sqlite3 *db);
#endif
