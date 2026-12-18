/*
 * Phòng dành cho sinh viên: kiểm tra quyền -> SELECT danh sách / INSERT thành viên.
 * Giao thức vẫn là một dòng UTF-8; phần danh sách/tham gia là JSON do SQLite mã hóa.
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

/** @brief Kiểm tra lại role/status/hồ sơ trong DB, không chỉ tin trạng thái UI. */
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
    sqlite3_finalize(stmt);
    if (result == SQLITE_ROW) return 0;
    return fail(reply, capacity, result == SQLITE_DONE ? "FORBIDDEN" : "DATABASE_ERROR");
}

/** @brief Đọc ID thập phân không âm, từ chối dấu, khoảng trắng, tràn và ký tự thừa. */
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
 * @brief Lọc phòng theo tab OFFICIAL / PRACTICE, sắp xếp mới nhất lên trên (room_id DESC).
 * OFFICIAL: phòng thi đã active (công khai + riêng tư) và phòng thi công khai chưa vào.
 * PRACTICE: mọi phòng luyện tập (công khai + riêng tư), loại banned.
 */
int student_rooms_list(sqlite3 *db, int user_id, const char *command,
                       char *reply, size_t capacity) {
    if (!command || !reply || capacity < 128) return fail(reply, capacity, "INVALID_REQUEST");
    if (check_student(db, user_id, reply, capacity) < 0) return -1;

    const char *scope;
    const char *cursor;
    if (!strncmp(command, "LIST_ROOMS|OFFICIAL|", 20)) {
        scope = "OFFICIAL";
        cursor = command + 20;
    } else if (!strncmp(command, "LIST_ROOMS|PRACTICE|", 20)) {
        scope = "PRACTICE";
        cursor = command + 20;
    } else return fail(reply, capacity, "INVALID_REQUEST");
    sqlite3_int64 after_id;
    if (parse_id(cursor, &after_id) < 0) return fail(reply, capacity, "INVALID_REQUEST");

    const char *sql =
        "SELECT r.room_id, json_object('room_id',r.room_id,'room_name',r.room_name,"
        "'type',r.type,'visibility',r.visibility,'teacher_name',u.fullname,"
        "'joined',CASE WHEN rs.status='active' THEN 1 ELSE 0 END) "
        "FROM exam_rooms r JOIN users u ON u.user_id=r.managed_by "
        "LEFT JOIN room_students rs ON rs.room_id=r.room_id AND rs.student_id=? "
        "WHERE (?=0 OR r.room_id<?) AND "
        "((?='OFFICIAL' AND r.type='official' AND (rs.status='active' OR (r.visibility='public' AND rs.status IS NULL))) OR "
        "(?='PRACTICE' AND r.type='practice' AND (rs.status IS NULL OR rs.status='active'))) "
        "ORDER BY r.room_id DESC LIMIT ?";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return fail(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int(stmt, 1, user_id);
    sqlite3_bind_int64(stmt, 2, after_id);
    sqlite3_bind_int64(stmt, 3, after_id);
    sqlite3_bind_text(stmt, 4, scope, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 5, scope, -1, SQLITE_STATIC);
    sqlite3_bind_int(stmt, 6, STUDENT_ROOM_PAGE_SIZE + 1);

    size_t used = 64;
    reply[used++] = '[';
    int count = 0, result;
    sqlite3_int64 last_id = 0, next_id = 0;
    while ((result = sqlite3_step(stmt)) == SQLITE_ROW) {
        if (count == STUDENT_ROOM_PAGE_SIZE) { next_id = last_id; break; }
        const char *json = (const char *)sqlite3_column_text(stmt, 1);
        size_t length = json ? strlen(json) : 0;
        if (!json || length + used + 4 >= capacity) {
            sqlite3_finalize(stmt);
            return fail(reply, capacity, "RESPONSE_TOO_LARGE");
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
    memmove(reply + prefix_size, reply + 64, used - 64);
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
 * @brief Thêm thành viên active hoặc xác nhận đã active; hỗ trợ cả mã kèm expected_room_id.
 * Trả về OK|JOIN_ROOM|{"room_id":...,"room_name":"...","type":"..."}\n khi thành công.
 */
int student_rooms_join(sqlite3 *db, int user_id, const char *command,
                       char *reply, size_t capacity) {
    if (!command || !reply || capacity < 128) return fail(reply, capacity, "INVALID_REQUEST");
    if (check_student(db, user_id, reply, capacity) < 0) return -1;
    int by_code = !strncmp(command, "JOIN_ROOM_BY_CODE|", 18);
    const char *argument;
    char code_buf[7] = {0};
    sqlite3_int64 requested_id = 0;
    sqlite3_int64 expected_room_id = 0;
    if (by_code) {
        argument = command + 18;
        const char *sep = strchr(argument, '|');
        if (sep) {
            if ((size_t)(sep - argument) != 6) return fail(reply, capacity, "INVALID_ROOM_CODE");
            memcpy(code_buf, argument, 6);
            code_buf[6] = '\0';
            if (!valid_code(code_buf)) return fail(reply, capacity, "INVALID_ROOM_CODE");
            if (parse_id(sep + 1, &expected_room_id) < 0 || expected_room_id == 0)
                return fail(reply, capacity, "INVALID_REQUEST");
            argument = code_buf;
        } else if (!valid_code(argument)) {
            return fail(reply, capacity, "INVALID_ROOM_CODE");
        }
    } else {
        if (strncmp(command, "JOIN_ROOM|", 10)) return fail(reply, capacity, "INVALID_REQUEST");
        argument = command + 10;
        if (parse_id(argument, &requested_id) < 0 || requested_id == 0)
            return fail(reply, capacity, "INVALID_REQUEST");
    }

    const char *sql = by_code ?
        "SELECT r.room_id,r.type,r.visibility,rs.status FROM exam_rooms r "
        "LEFT JOIN room_students rs ON rs.room_id=r.room_id AND rs.student_id=? WHERE r.room_code=?" :
        "SELECT r.room_id,r.type,r.visibility,rs.status FROM exam_rooms r "
        "LEFT JOIN room_students rs ON rs.room_id=r.room_id AND rs.student_id=? WHERE r.room_id=?";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return fail(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int(stmt, 1, user_id);
    if (by_code) sqlite3_bind_text(stmt, 2, argument, -1, SQLITE_TRANSIENT);
    else sqlite3_bind_int64(stmt, 2, requested_id);
    int result = sqlite3_step(stmt);
    if (result != SQLITE_ROW) {
        sqlite3_finalize(stmt);
        return fail(reply, capacity, result == SQLITE_DONE ? "ROOM_NOT_FOUND" : "DATABASE_ERROR");
    }
    sqlite3_int64 room_id = sqlite3_column_int64(stmt, 0);
    const char *type_text = (const char *)sqlite3_column_text(stmt, 1);
    const char *vis_text = (const char *)sqlite3_column_text(stmt, 2);
    int practice = type_text && !strcmp(type_text, "practice");
    int public_room = vis_text && !strcmp(vis_text, "public");
    const char *status = (const char *)sqlite3_column_text(stmt, 3);
    int banned = status && !strcmp(status, "banned");
    sqlite3_finalize(stmt);

    if (by_code && expected_room_id > 0 && room_id != expected_room_id)
        return fail(reply, capacity, "ROOM_CODE_MISMATCH");
    if (banned) return fail(reply, capacity, "ROOM_BANNED");
    if (!by_code && !(practice && public_room)) return fail(reply, capacity, "ROOM_NOT_PUBLIC");

    sql = "INSERT INTO room_students(room_id,student_id,status) VALUES(?,?,'active') "
          "ON CONFLICT(room_id,student_id) DO NOTHING";
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return fail(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int64(stmt, 1, room_id);
    sqlite3_bind_int(stmt, 2, user_id);
    result = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (result != SQLITE_DONE) return fail(reply, capacity, "DATABASE_ERROR");

    if (sqlite3_prepare_v2(db,
            "SELECT rs.status, json_object('room_id',r.room_id,'room_name',r.room_name,'type',r.type) "
            "FROM exam_rooms r JOIN room_students rs ON rs.room_id=r.room_id "
            "WHERE r.room_id=? AND rs.student_id=?", -1, &stmt, NULL) != SQLITE_OK)
        return fail(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int64(stmt, 1, room_id);
    sqlite3_bind_int(stmt, 2, user_id);
    result = sqlite3_step(stmt);
    status = result == SQLITE_ROW ? (const char *)sqlite3_column_text(stmt, 0) : NULL;
    const char *payload = result == SQLITE_ROW ? (const char *)sqlite3_column_text(stmt, 1) : NULL;
    int active = status && !strcmp(status, "active");
    if (!active) {
        sqlite3_finalize(stmt);
        return fail(reply, capacity, result == SQLITE_ROW ? "ROOM_BANNED" : "DATABASE_ERROR");
    }
    int written = payload ? snprintf(reply, capacity, "OK|JOIN_ROOM|%s\n", payload) : -1;
    sqlite3_finalize(stmt);
    if (written < 0 || (size_t)written >= capacity)
        return fail(reply, capacity, "RESPONSE_TOO_LARGE");
    return 0;
}
