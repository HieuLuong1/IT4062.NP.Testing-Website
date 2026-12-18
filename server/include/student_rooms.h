/* Danh sách và tham gia phòng của sinh viên, dùng DB/phiên đăng nhập chung. */
#ifndef SOICTEST_STUDENT_ROOMS_H
#define SOICTEST_STUDENT_ROOMS_H
#include <stddef.h>
#include <sqlite3.h>

#define STUDENT_ROOM_PAGE_SIZE 20 /* Phân trang để mỗi phản hồi không vượt bộ đệm TCP. */

/**
 * @brief Xử lý LIST_ROOMS|OFFICIAL/PRACTICE|cursor (ID giảm dần, 0 bắt đầu).
 * @param db Kết nối mượn từ db.c; không tự đóng ở handler.
 * @param user_id ID từ ClientSession, 0 nếu chưa đăng nhập.
 * @param command Dòng lệnh đã bỏ LF, kết thúc NUL.
 * @param reply Bộ đệm nhận OK|LIST_ROOMS|next_id|[JSON...] hoặc ERR|CODE.
 * @param capacity Dung lượng reply, bao gồm NUL; nên dùng BUFFER_SIZE.
 * @return 0 nếu truy vấn thành công, -1 nếu dữ liệu/quyền/DB lỗi.
 */
int student_rooms_list(sqlite3 *db, int user_id, const char *command,
                       char *reply, size_t capacity);

/**
 * @brief Xử lý JOIN_ROOM_BY_CODE|code[|expected_room_id] hoặc JOIN_ROOM|id (luyện tập công khai).
 * Tham số như student_rooms_list. ID sinh viên không được đọc từ request.
 * @return 0 và OK|JOIN_ROOM|JSON {room_id,room_name,type} nếu tham gia/đã active; -1 và ERR|CODE nếu lỗi.
 * Không ghi đè trạng thái banned, không tạo attempt hoặc bắt đầu ca thi.
 */
int student_rooms_join(sqlite3 *db, int user_id, const char *command,
                       char *reply, size_t capacity);
#endif
