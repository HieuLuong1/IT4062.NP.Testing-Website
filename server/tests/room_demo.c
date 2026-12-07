/*
 * Cầu nối test giao diện -> handler C -> SQLite tạm.
 * Chạy: room_demo <database_tam> <lenh_CREATE_ROOM>.
 * Chỉ dùng cho test độc lập: ID giáo viên mẫu luôn là 1.
 * Không đưa chương trình này vào luồng đăng nhập/server thật.
 */
#include "exam_room.h"
#include <stdio.h>

/**
 * @brief Mở DB test đã được launcher khởi tạo và xử lý đúng một yêu cầu.
 * @return 0 nếu đã in phản hồi giao thức; 1 nếu không mở được DB/tham số sai.
 * Lỗi nghiệp vụ vẫn trả 0 vì nội dung ERR được client xử lý như phản hồi thật.
 */
int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "Usage: %s <test_database> <CREATE_ROOM_command>\n", argv[0]);
        return 1;
    }
    sqlite3 *db = NULL; /* Chỉ mở DB do launcher demo chuẩn bị, không phải DB chính. */
    /* Không CREATE: tránh vô tình tạo DB mới nếu launcher truyền sai đường dẫn. */
    if (sqlite3_open_v2(argv[1], &db, SQLITE_OPEN_READWRITE, NULL) != SQLITE_OK) {
        fprintf(stderr, "Cannot open test database\n");
        sqlite3_close(db);
        return 1;
    }
    sqlite3_busy_timeout(db, 2000); /* Chờ tối đa 2 giây nếu DB test đang bị khóa. */
    /* Mỗi kết nối SQLite phải bật foreign_keys riêng, không kế thừa từ Python. */
    if (sqlite3_exec(db, "PRAGMA foreign_keys = ON", NULL, NULL, NULL) != SQLITE_OK) {
        sqlite3_close(db);
        return 1;
    }
    char reply[ROOM_REPLY_SIZE];
    room_handle_create(db, 1, argv[2], reply, sizeof(reply)); /* ID 1 chỉ là giáo viên mẫu trong DB tạm. */
    fputs(reply, stdout); /* Python nhận phản hồi qua stdout, thay cho đường truyền TCP. */
    sqlite3_close(db); /* Kết nối này do chương trình demo mở nên chương trình demo tự đóng. */
    return 0;
}
