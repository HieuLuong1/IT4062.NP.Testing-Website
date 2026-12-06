/*
 * Phòng dành cho sinh viên: kiểm tra quyền -> SELECT danh sách / INSERT thành viên.
 * Giao thức vẫn là một dòng UTF-8; phần danh sách là JSON do SQLite mã hóa.
 * Không tự mở socket, không lấy ID sinh viên từ dữ liệu client gửi.
 */
#include "student_rooms.h"
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/** @brief Ghi phản hồi lỗi thống nhất; trả -1 để caller kết thúc ngay. */
static int fail(char *reply, size_t capacity, const char *code) {
    if (reply && capacity) snprintf(reply, capacity, "ERR|%s\n", code);
    return -1;
}

/**
 * @brief Kiểm tra lại role/status/hồ sơ trong DB, không chỉ tin trạng thái UI.
 * @param db Kết nối dùng chung; hàm chỉ mượn và không tự đóng.
 * @param user_id ID lấy từ ClientSession; 0 nếu chưa đăng nhập.
 * @param reply Buffer nhận ERR khi tài khoản không đủ quyền hoặc truy vấn lỗi.
 * @param capacity Dung lượng reply, bao gồm NUL.
 * @return 0 nếu là sinh viên approved có hồ sơ students; -1 và ERR nếu không.
 */
static int check_student(sqlite3 *db, int user_id, char *reply, size_t capacity) {
    if (!db) return fail(reply, capacity, "DATABASE_ERROR");
    if (user_id <= 0) return fail(reply, capacity, "UNAUTHENTICATED");
    sqlite3_stmt *stmt = NULL;
    const char *sql = "SELECT 1 FROM users u JOIN students s ON s.student_id=u.user_id "
                      "WHERE u.user_id=? AND u.role='student' AND u.status='approved'";
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return fail(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int(stmt, 1, user_id);
    int result = sqlite3_step(stmt);
    sqlite3_finalize(stmt); /* Giải phóng câu SQL, không đóng kết nối dùng chung. */
    if (result == SQLITE_ROW) return 0;
    return fail(reply, capacity, result == SQLITE_DONE ? "FORBIDDEN" : "DATABASE_ERROR");
}

/**
 * @brief Đọc ID thập phân không âm, từ chối dấu, khoảng trắng, tràn và ký tự thừa.
 * @param text Chuỗi số kết thúc NUL từ trường cuối bản tin.
 * @param value Con trỏ đầu ra nhận số int64 nếu hợp lệ.
 * @return 0 nếu hợp lệ; -1 nếu sai. JOIN kiểm tra thêm ID phải lớn hơn 0.
 */
static int parse_id(const char *text, sqlite3_int64 *value) {
    if (!text || !*text) return -1;
    for (const char *p = text; *p; p++)
        if (*p < '0' || *p > '9') return -1;
    errno = 0;
    char *end = NULL;
    long long number = strtoll(text, &end, 10);
    if (errno || *end || number < 0) return -1;
    *value = (sqlite3_int64)number;
    return 0;
}

/**
 * @brief Lọc phòng theo quyền sinh viên và ghép một trang JSON vào reply.
 * Hợp đồng tham số/giá trị trả về được khai báo đầy đủ trong student_rooms.h.
 * cursor là ID cuối trang trước, 0 để bắt đầu. MY lọc membership active;
 * PUBLIC_PRACTICE lọc luyện tập công khai và loại banned ngay trong SQL.
 */
int student_rooms_list(sqlite3 *db, int user_id, const char *command,
                       char *reply, size_t capacity) {
    if (!command || !reply || capacity < 128) return fail(reply, capacity, "INVALID_REQUEST");
    if (check_student(db, user_id, reply, capacity) < 0) return -1;

    const char *scope;
    const char *cursor;
    if (!strncmp(command, "LIST_ROOMS|MY|", 14)) {
        scope = "MY";
        cursor = command + 14;
    } else if (!strncmp(command, "LIST_ROOMS|PUBLIC_PRACTICE|", 27)) {
        scope = "PUBLIC_PRACTICE";
        cursor = command + 27;
    } else return fail(reply, capacity, "INVALID_REQUEST");
    sqlite3_int64 after_id; /* Cursor không phải số trang: ID lớn hơn nó mới được lấy. */
    if (parse_id(cursor, &after_id) < 0) return fail(reply, capacity, "INVALID_REQUEST");

    /* JSON do SQLite tạo, tự escape dấu nháy/xuống dòng trong tên và họ tên.
     * Không chọn room_code: danh sách không phát tán mã tham gia phòng.
     * LEFT JOIN giữ cả phòng công khai chưa tham gia. Banned luôn bị loại. */
    const char *sql =
        "SELECT r.room_id, json_object('room_id',r.room_id,'room_name',r.room_name,"
        "'type',r.type,'visibility',r.visibility,'teacher_name',u.fullname,"
        "'joined',CASE WHEN rs.status='active' THEN 1 ELSE 0 END) "
        "FROM exam_rooms r JOIN users u ON u.user_id=r.managed_by "
        "LEFT JOIN room_students rs ON rs.room_id=r.room_id AND rs.student_id=? "
        "WHERE r.room_id>? AND "
        "((?='MY' AND rs.status='active') OR "
        "(?='PUBLIC_PRACTICE' AND r.type='practice' AND r.visibility='public' "
        "AND (rs.status IS NULL OR rs.status='active'))) ORDER BY r.room_id LIMIT ?";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return fail(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int(stmt, 1, user_id);
    sqlite3_bind_int64(stmt, 2, after_id);
    sqlite3_bind_text(stmt, 3, scope, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 4, scope, -1, SQLITE_STATIC);
    sqlite3_bind_int(stmt, 5, STUDENT_ROOM_PAGE_SIZE + 1); /* Dòng thứ 21 chỉ để biết còn trang sau. */

    /* Chừa 64 byte đầu cho tiền tố/cursor, ghép JSON ngay trong reply để không
     * cấp phát buffer lớn trên stack. Cuối hàm memmove về sau tiền tố thật. */
    size_t used = 64;
    reply[used++] = '[';
    int count = 0, result; /* count đếm số phòng thực sự ghi, không tính dòng dò trang sau. */
    sqlite3_int64 last_id = 0, next_id = 0;
    while ((result = sqlite3_step(stmt)) == SQLITE_ROW) {
        if (count == STUDENT_ROOM_PAGE_SIZE) { next_id = last_id; break; }
        const char *json = (const char *)sqlite3_column_text(stmt, 1);
        size_t length = json ? strlen(json) : 0;
        if (!json || length + used + 4 >= capacity) {
            sqlite3_finalize(stmt);
            return fail(reply, capacity, "RESPONSE_TOO_LARGE"); /* Không trả danh sách bị cắt cụt. */
        }
        if (count) reply[used++] = ',';
        memcpy(reply + used, json, length);
        used += length;
        last_id = sqlite3_column_int64(stmt, 0);
        count++;
    }
    sqlite3_finalize(stmt);
    if (result != SQLITE_DONE && result != SQLITE_ROW)
        return fail(reply, capacity, "DATABASE_ERROR");
    reply[used++] = ']';
    reply[used++] = '\n';
    char prefix[64];
    int prefix_size = snprintf(prefix, sizeof(prefix), "OK|LIST_ROOMS|%lld|", (long long)next_id);
    memmove(reply + prefix_size, reply + 64, used - 64); /* Hai vùng nhớ có thể chồng nhau. */
    memcpy(reply, prefix, (size_t)prefix_size);
    reply[prefix_size + used - 64] = '\0';
    return 0;
}

/** @brief Mã phòng phân biệt hoa/thường; chỉ chấp nhận đúng 6 byte chữ/số ASCII. */
static int valid_code(const char *code) {
    if (strlen(code) != 6) return 0;
    for (const char *p = code; *p; p++)
        if (!((*p >= 'a' && *p <= 'z') || (*p >= 'A' && *p <= 'Z') || (*p >= '0' && *p <= '9')))
            return 0;
    return 1;
}

/**
 * @brief Thêm thành viên active hoặc xác nhận thành viên active đã có.
 * Hợp đồng tham số/giá trị trả về xem student_rooms.h. Hai lệnh cùng đi qua
 * một đường kiểm tra: phòng tồn tại -> không banned -> đúng chính sách -> INSERT.
 * Không tạo kíp thi, không ghi vào attempts, không tự sửa schema.
 */
int student_rooms_join(sqlite3 *db, int user_id, const char *command,
                       char *reply, size_t capacity) {
    if (!command || !reply || capacity < 128) return fail(reply, capacity, "INVALID_REQUEST");
    if (check_student(db, user_id, reply, capacity) < 0) return -1;
    int by_code = !strncmp(command, "JOIN_ROOM_BY_CODE|", 18);
    const char *argument;
    sqlite3_int64 requested_id = 0;
    if (by_code) {
        argument = command + 18;
        if (!valid_code(argument)) return fail(reply, capacity, "INVALID_ROOM_CODE");
    } else {
        if (strncmp(command, "JOIN_ROOM|", 10)) return fail(reply, capacity, "INVALID_REQUEST");
        argument = command + 10;
        if (parse_id(argument, &requested_id) < 0 || requested_id == 0)
            return fail(reply, capacity, "INVALID_REQUEST");
    }

    /* Tìm phòng và trạng thái thành viên trong một truy vấn. Không nhận user_id
     * từ client. Tham gia bằng ID chỉ dành cho phòng luyện tập công khai. */
    const char *sql = by_code ?
        "SELECT r.room_id,r.type,r.visibility,rs.status FROM exam_rooms r "
        "LEFT JOIN room_students rs ON rs.room_id=r.room_id AND rs.student_id=? WHERE r.room_code=?" :
        "SELECT r.room_id,r.type,r.visibility,rs.status FROM exam_rooms r "
        "LEFT JOIN room_students rs ON rs.room_id=r.room_id AND rs.student_id=? WHERE r.room_id=?";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return fail(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int(stmt, 1, user_id);
    /* Cùng vị trí dấu ? nhưng tham số thứ hai là text khi dùng mã, int64 khi dùng ID. */
    if (by_code) sqlite3_bind_text(stmt, 2, argument, -1, SQLITE_TRANSIENT);
    else sqlite3_bind_int64(stmt, 2, requested_id);
    int result = sqlite3_step(stmt);
    if (result != SQLITE_ROW) {
        sqlite3_finalize(stmt);
        return fail(reply, capacity, result == SQLITE_DONE ? "ROOM_NOT_FOUND" : "DATABASE_ERROR");
    }
    sqlite3_int64 room_id = sqlite3_column_int64(stmt, 0);
    int practice = !strcmp((const char *)sqlite3_column_text(stmt, 1), "practice");
    int public_room = !strcmp((const char *)sqlite3_column_text(stmt, 2), "public");
    const char *status = (const char *)sqlite3_column_text(stmt, 3);
    int active = status && !strcmp(status, "active");
    int banned = status && !strcmp(status, "banned");
    sqlite3_finalize(stmt); /* Đọc xong các giá trị trước khi giải phóng statement. */
    if (banned) return fail(reply, capacity, "ROOM_BANNED");
    if (!by_code && !(practice && public_room)) return fail(reply, capacity, "ROOM_NOT_PUBLIC");
    if (!active && practice && !public_room) return fail(reply, capacity, "ROOM_PRIVATE");

    /* ON CONFLICT DO NOTHING giúp yêu cầu lặp không tạo thành viên trùng và
     * không ghi đè banned. SELECT lại để xử lý cả thay đổi từ kết nối DB khác. */
    sql = "INSERT INTO room_students(room_id,student_id,status) VALUES(?,?,'active') "
          "ON CONFLICT(room_id,student_id) DO NOTHING";
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return fail(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int64(stmt, 1, room_id);
    sqlite3_bind_int(stmt, 2, user_id);
    result = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (result != SQLITE_DONE) return fail(reply, capacity, "DATABASE_ERROR");
    if (sqlite3_prepare_v2(db, "SELECT status FROM room_students WHERE room_id=? AND student_id=?", -1, &stmt, NULL) != SQLITE_OK)
        return fail(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int64(stmt, 1, room_id);
    sqlite3_bind_int(stmt, 2, user_id);
    result = sqlite3_step(stmt);
    status = result == SQLITE_ROW ? (const char *)sqlite3_column_text(stmt, 0) : NULL;
    active = status && !strcmp(status, "active");
    sqlite3_finalize(stmt);
    if (!active) return fail(reply, capacity, result == SQLITE_ROW ? "ROOM_BANNED" : "DATABASE_ERROR");
    snprintf(reply, capacity, "OK|JOIN_ROOM|%lld\n", (long long)room_id);
    return 0;
}
