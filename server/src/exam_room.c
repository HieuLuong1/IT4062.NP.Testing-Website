/*
 * Tạo phòng thi - C + SQLite.
 * Luồng: dispatcher -> kiểm tra tài khoản -> kiểm tra form -> INSERT -> phản hồi.
 * Không mở socket hay tự đăng nhập; các phần đó do module mạng/auth quản lý.
 */
#include "exam_room.h"
#include <ctype.h>
#include <stdio.h>
#include <string.h>

/** @brief Ghi mã lỗi giao thức; không trả chi tiết nội bộ SQLite cho client. */
static int room_error(char *reply, size_t capacity, const char *code) {
    snprintf(reply, capacity, "ERR|%s\n", code);
    return -1;
}

/**
 * @brief Sinh 6 ký tự chữ/số từ nguồn ngẫu nhiên có sẵn của SQLite.
 * Bỏ byte >= 248 để 62 ký tự có cùng xác suất xuất hiện (248 = 62 * 4).
 * Mã phòng dùng để tìm phòng; không thay thế xác thực người dùng.
 */
static void generate_room_code(char code[7]) {
    const char alphabet[] = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
    for (int i = 0; i < 6;) {
        unsigned char value;
        sqlite3_randomness(1, &value); /* Lấy một byte ngẫu nhiên từ SQLite. */
        if (value < 248) code[i++] = alphabet[value % 62]; /* Bỏ 248..255 để tránh lệch xác suất. */
    }
    code[6] = '\0'; /* Chuỗi C cần byte kết thúc ngoài 6 ký tự mã phòng. */
}

int room_handle_create(sqlite3 *db, int user_id, const char *command,
                       char *reply, size_t capacity) {
    if (!reply || capacity < ROOM_REPLY_SIZE) return -1;
    if (!db || !command) return room_error(reply, capacity, "INTERNAL_ERROR");
    if (user_id <= 0) return room_error(reply, capacity, "UNAUTHENTICATED");

    /* 1. Chỉ tài khoản teacher đã duyệt và có hồ sơ teachers được tạo phòng. */
    sqlite3_stmt *stmt = NULL;
    const char *permission_sql =
        "SELECT 1 FROM users u JOIN teachers t ON t.teacher_id=u.user_id "
        "WHERE u.user_id=? AND u.role='teacher' AND u.status='approved'";
    if (sqlite3_prepare_v2(db, permission_sql, -1, &stmt, NULL) != SQLITE_OK)
        return room_error(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int(stmt, 1, user_id); /* Thay dấu ? bằng ID đã được module auth xác thực. */
    int result = sqlite3_step(stmt); /* Thực thi SELECT; ROW là có giáo viên đủ quyền. */
    sqlite3_finalize(stmt); /* Giải phóng statement sau khi đã lấy trạng thái truy vấn. */
    if (result == SQLITE_DONE) return room_error(reply, capacity, "FORBIDDEN");
    if (result != SQLITE_ROW) return room_error(reply, capacity, "DATABASE_ERROR");

    /* 2. Tách đúng 3 trường. Không dùng strtok vì nó bỏ qua trường rỗng. */
    const char prefix[] = "CREATE_ROOM|";
    if (strncmp(command, prefix, sizeof(prefix) - 1) != 0)
        return room_error(reply, capacity, "INVALID_REQUEST");
    const char *name = command + sizeof(prefix) - 1;
    const char *separator = strchr(name, '|'); /* Ranh giới giữa tên phòng và chế độ. */
    if (!separator) return room_error(reply, capacity, "INVALID_REQUEST");
    const char *type = separator + 1;
    const char *visibility = strchr(type, '|'); /* Ranh giới giữa chế độ và quyền hiển thị. */
    if (!visibility || strchr(visibility + 1, '|'))
        return room_error(reply, capacity, "INVALID_REQUEST");

    /* Bỏ khoảng trắng ở hai đầu tên; giữ nguyên dấu tiếng Việt và dấu nháy. */
    while (name < separator && isspace((unsigned char)*name)) name++;
    const char *end = separator;
    while (end > name && isspace((unsigned char)end[-1])) end--;
    size_t length = (size_t)(end - name); /* Độ dài tên sau khi bỏ khoảng trắng, tính theo byte. */
    if (!length || length > ROOM_NAME_MAX)
        return room_error(reply, capacity, "INVALID_ROOM_NAME");
    for (const char *p = command; *p; p++)
        if ((unsigned char)*p < 32 || (unsigned char)*p == 127)
            return room_error(reply, capacity, "INVALID_REQUEST");
    char room_name[ROOM_NAME_MAX + 1];
    memcpy(room_name, name, length);
    room_name[length] = '\0'; /* Kết thúc tên riêng, không chứa phần |type|visibility. */
    size_t type_length = (size_t)(visibility - type);
    const char *room_type;
    if (type_length == 8 && !strncmp(type, "official", 8)) room_type = "official";
    else if (type_length == 8 && !strncmp(type, "practice", 8)) room_type = "practice";
    else return room_error(reply, capacity, "INVALID_ROOM_TYPE");
    visibility++; /* Bỏ qua dấu | để trỏ vào public/private. */
    if (strcmp(visibility, "public") && strcmp(visibility, "private"))
        return room_error(reply, capacity, "INVALID_VISIBILITY");

    /* 3. Prepared statement giữ tên phòng là dữ liệu, kể cả khi chứa dấu nháy. */
    const char *insert_sql =
        "INSERT INTO exam_rooms(room_code,room_name,type,visibility,managed_by) "
        "VALUES(?,?,?,?,?)";
    if (sqlite3_prepare_v2(db, insert_sql, -1, &stmt, NULL) != SQLITE_OK)
        return room_error(reply, capacity, "DATABASE_ERROR");
    char code[7];
    for (int attempt = 0; attempt < 10; attempt++) {
        generate_room_code(code); /* Mỗi lần INSERT bị trùng mã sẽ sinh một mã mới. */
        sqlite3_bind_text(stmt, 1, code, -1, SQLITE_TRANSIENT);
        sqlite3_bind_text(stmt, 2, room_name, -1, SQLITE_TRANSIENT); /* SQLite sao chép tên, không ghép vào SQL. */
        sqlite3_bind_text(stmt, 3, room_type, -1, SQLITE_STATIC);
        sqlite3_bind_text(stmt, 4, visibility, -1, SQLITE_TRANSIENT);
        sqlite3_bind_int(stmt, 5, user_id); /* managed_by luôn là giáo viên của phiên đăng nhập. */
        result = sqlite3_step(stmt); /* Thực thi INSERT; chỉ DONE mới xác nhận lưu thành công. */
        if (result == SQLITE_DONE) {
            sqlite3_int64 room_id = sqlite3_last_insert_rowid(db); /* ID phòng vừa được SQLite cấp. */
            sqlite3_finalize(stmt);
            snprintf(reply, capacity, "OK|CREATE_ROOM|%lld|%s\n", (long long)room_id, code);
            return 0;
        }
        /* Chỉ thử lại khi trùng mã UNIQUE; lỗi DB khác phải kết thúc ngay. */
        if (sqlite3_extended_errcode(db) != SQLITE_CONSTRAINT_UNIQUE) {
            sqlite3_finalize(stmt);
            return room_error(reply, capacity, "DATABASE_ERROR");
        }
        sqlite3_reset(stmt); /* Đưa statement về đầu để bind mã mới và thử INSERT lại. */
    }
    sqlite3_finalize(stmt);
    return room_error(reply, capacity, "ROOM_CODE_UNAVAILABLE");
}
