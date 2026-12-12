/*
 * Danh sách phòng và phòng chờ chỉ đọc. Mọi quyền được kiểm tra ở server.
 * Timestamp theo schema hiện tại: YYYY-MM-DD HH:MM:SS, giờ địa phương máy chủ.
 * Không tạo/mở kíp, sửa trạng thái hoặc quản lý ngân hàng câu hỏi.
 */
#include "room_lobby.h"
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define PAGE_SIZE 20

/** @brief Ghi mã lỗi giao thức và trả -1 để dừng handler. */
static int error_reply(char *reply, size_t capacity, const char *code) {
    if (reply && capacity) snprintf(reply, capacity, "ERR|%s\n", code);
    return -1;
}

/** @brief Chuyển chuỗi chỉ gồm chữ số thành ID int64, 0 dùng cho cursor đầu. */
static int read_id(const char *text, sqlite3_int64 *value) {
    if (!text || !*text) return -1;
    for (const char *p = text; *p; p++) if (*p < '0' || *p > '9') return -1;
    errno = 0;
    char *end;
    long long number = strtoll(text, &end, 10);
    if (errno || *end || number < 0) return -1;
    *value = (sqlite3_int64)number;
    return 0;
}

/** @brief Tách trường trên bản sao; giữ trường rỗng và từ chối trường thừa. */
static int fields_split(char *text, char *fields[], int max) {
    int count = 1;
    fields[0] = text;
    for (char *p = text; *p; p++) {
        if (*p != '|') continue;
        if (count == max) return -1;
        *p = '\0';
        fields[count++] = p + 1;
    }
    return count;
}

/** @brief Kiểm tra tài khoản approved và hồ sơ theo vai trò; trả role cho handler. */
static int get_role(sqlite3 *db, int user_id, char role[16], char *reply, size_t capacity) {
    if (user_id <= 0) return error_reply(reply, capacity, "UNAUTHENTICATED");
    const char *sql = "SELECT role FROM users u WHERE user_id=? AND status='approved' AND "
        "((role='teacher' AND EXISTS(SELECT 1 FROM teachers WHERE teacher_id=u.user_id)) OR "
        "(role='student' AND EXISTS(SELECT 1 FROM students WHERE student_id=u.user_id)))";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return error_reply(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int(stmt, 1, user_id);
    int result = sqlite3_step(stmt);
    if (result == SQLITE_ROW) snprintf(role, 16, "%s", sqlite3_column_text(stmt, 0));
    sqlite3_finalize(stmt);
    if (result == SQLITE_ROW) return 0;
    return error_reply(reply, capacity, result == SQLITE_DONE ? "FORBIDDEN" : "DATABASE_ERROR");
}

/**
 * @brief Teacher chỉ xem/quản lý phòng mình; student chỉ xem phòng có membership active.
 * @return 0 nếu hợp lệ; -1 và mã lỗi nếu phòng không tồn tại/chưa tham gia/bị cấm.
 */
static int authorize_room(sqlite3 *db, int user_id, const char *role, sqlite3_int64 room_id,
                           char *reply, size_t capacity) {
    const char *sql = "SELECT managed_by,(SELECT status FROM room_students "
        "WHERE room_id=r.room_id AND student_id=?) FROM exam_rooms r WHERE room_id=?";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return error_reply(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int(stmt, 1, user_id);
    sqlite3_bind_int64(stmt, 2, room_id);
    int result = sqlite3_step(stmt);
    if (result != SQLITE_ROW) {
        sqlite3_finalize(stmt);
        return error_reply(reply, capacity, result == SQLITE_DONE ? "ROOM_NOT_FOUND" : "DATABASE_ERROR");
    }
    int owner = sqlite3_column_int(stmt, 0) == user_id;
    const char *membership = (const char *)sqlite3_column_text(stmt, 1);
    int active = membership && !strcmp(membership, "active");
    int banned = membership && !strcmp(membership, "banned");
    sqlite3_finalize(stmt);
    if (!strcmp(role, "teacher")) return owner ? 0 : error_reply(reply, capacity, "FORBIDDEN");
    if (banned) return error_reply(reply, capacity, "ROOM_BANNED");
    return active ? 0 : error_reply(reply, capacity, "ROOM_NOT_JOINED");
}

/** @brief Ghép một đối tượng JSON từ SELECT vào phản hồi, không cắt cụt dữ liệu. */
static int json_reply(sqlite3_stmt *stmt, const char *command, char *reply, size_t capacity) {
    int result = sqlite3_step(stmt);
    if (result != SQLITE_ROW) {
        sqlite3_finalize(stmt);
        return error_reply(reply, capacity, "DATABASE_ERROR");
    }
    const char *json = (const char *)sqlite3_column_text(stmt, 0);
    int length = json ? snprintf(reply, capacity, "OK|%s|%s\n", command, json) : -1;
    sqlite3_finalize(stmt); /* column_text chỉ hợp lệ trước finalize nên phải sao chép trước. */
    if (length < 0 || (size_t)length >= capacity)
        return error_reply(reply, capacity, "RESPONSE_TOO_LARGE");
    return 0;
}

/** @brief Danh sách phòng thuộc teacher hiện tại, 20 dòng/trang, gồm mã phòng. */
static int list_teacher_rooms(sqlite3 *db, int user_id, sqlite3_int64 after,
                               char *reply, size_t capacity) {
    const char *sql = "SELECT room_id,json_object('room_id',room_id,'room_code',room_code,"
        "'room_name',room_name,'type',type,'visibility',visibility,'session_count',"
        "(SELECT count(*) FROM sessions s WHERE s.room_id=r.room_id)) "
        "FROM exam_rooms r WHERE managed_by=? AND room_id>? ORDER BY room_id LIMIT ?";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return error_reply(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int(stmt, 1, user_id);
    sqlite3_bind_int64(stmt, 2, after);
    sqlite3_bind_int(stmt, 3, PAGE_SIZE + 1); /* Dòng thừa chỉ dùng để phát hiện còn trang sau. */
    size_t used = 64; /* Chừa chỗ tiền tố và cursor; giống API danh sách sinh viên. */
    reply[used++] = '[';
    int count = 0, result;
    sqlite3_int64 last_id = 0, next = 0;
    while ((result = sqlite3_step(stmt)) == SQLITE_ROW) {
        if (count == PAGE_SIZE) { next = last_id; break; }
        const char *json = (const char *)sqlite3_column_text(stmt, 1);
        size_t length = json ? strlen(json) : 0;
        if (!json || used + length + 4 >= capacity) {
            sqlite3_finalize(stmt);
            return error_reply(reply, capacity, "RESPONSE_TOO_LARGE");
        }
        if (count++) reply[used++] = ',';
        memcpy(reply + used, json, length);
        used += length;
        last_id = sqlite3_column_int64(stmt, 0);
    }
    sqlite3_finalize(stmt);
    if (result != SQLITE_DONE && result != SQLITE_ROW) return error_reply(reply, capacity, "DATABASE_ERROR");
    reply[used++] = ']';
    reply[used++] = '\n';
    char prefix[64];
    int length = snprintf(prefix, sizeof(prefix), "OK|LIST_TEACHER_ROOMS|%lld|", (long long)next);
    memmove(reply + length, reply + 64, used - 64);
    memcpy(reply, prefix, (size_t)length);
    reply[length + used - 64] = '\0';
    return 0;
}

/**
 * @brief Chi tiết phòng: môn/đề và giờ thuộc từng kíp, không bịa một môn cho cả phòng.
 * Chỉ đọc lịch có sẵn; không trả ngân hàng đề, câu hỏi hoặc đáp án.
 */
static int room_details(sqlite3 *db, int user_id, const char *role, sqlite3_int64 room_id,
                         char *reply, size_t capacity) {
    if (authorize_room(db, user_id, role, room_id, reply, capacity) < 0) return -1;
    const char *sql =
        "SELECT json_object('room_id',r.room_id,'room_name',r.room_name,'type',r.type,"
        "'visibility',r.visibility,'teacher_name',u.fullname,'can_manage',r.managed_by=?2,"
        "'member_count',(SELECT count(*) FROM room_students WHERE room_id=r.room_id AND status='active'),"
        "'server_time',datetime('now','localtime'),"
        "'sessions',json((SELECT json_group_array(json(item)) FROM ("
        "SELECT json_object('session_id',s.session_id,'session_name',s.session_name,"
        "'exam_id',e.exam_id,'exam_title',e.title,'course_name',c.course_name,"
        "'duration_minute',e.duration_minute,'question_count',e.question_count,"
        "'start_time',s.start_time,'end_time',s.end_time,'status',s.status) AS item "
        "FROM sessions s JOIN exams e ON e.exam_id=s.exam_id JOIN courses c ON c.course_id=e.course_id "
        "WHERE s.room_id=r.room_id ORDER BY s.start_time,s.session_id)))) "
        "FROM exam_rooms r JOIN users u ON u.user_id=r.managed_by WHERE r.room_id=?1";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return error_reply(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int64(stmt, 1, room_id);
    sqlite3_bind_int(stmt, 2, user_id);
    return json_reply(stmt, "GET_ROOM_DETAILS", reply, capacity);
}

/**
 * @brief Phân loại lệnh danh sách phòng giáo viên hoặc chi tiết phòng chờ.
 * @param db Kết nối SQLite đang mở.
 * @param user_id ID lấy từ phiên đăng nhập để kiểm tra quyền tại server.
 * @param command Một lệnh đã bỏ LF: LIST_TEACHER_ROOMS|cursor hoặc GET_ROOM_DETAILS|room_id.
 * @param reply Bộ đệm nhận phản hồi OK/ERR, chưa gửi ra socket tại đây.
 * @param capacity Dung lượng reply, bao gồm chỗ cho NUL.
 * @return 0 nếu thành công; -1 nếu lỗi và mã lỗi được ghi vào reply.
 */
int room_lobby_handle(sqlite3 *db, int user_id, const char *command,
                      char *reply, size_t capacity) {
    if (!reply || capacity < 128 || !db || !command) return error_reply(reply, capacity, "INVALID_REQUEST");
    char role[16];
    if (get_role(db, user_id, role, reply, capacity) < 0) return -1;
    /* fields_split thay dấu | bằng NUL nên phải tách trên bản sao của command. */
    char copy[1024];
    if (strlen(command) >= sizeof(copy)) return error_reply(reply, capacity, "INVALID_REQUEST");
    strcpy(copy, command);
    char *fields[7];
    int count = fields_split(copy, fields, 7);
    if (count < 2) return error_reply(reply, capacity, "INVALID_REQUEST");
    sqlite3_int64 id;
    if (read_id(fields[1], &id) < 0) return error_reply(reply, capacity, "INVALID_REQUEST");
    if (!strcmp(fields[0], "LIST_TEACHER_ROOMS") && count == 2) {
        if (strcmp(role, "teacher")) return error_reply(reply, capacity, "FORBIDDEN");
        return list_teacher_rooms(db, user_id, id, reply, capacity);
    }
    if (id == 0) return error_reply(reply, capacity, "INVALID_REQUEST");
    if (!strcmp(fields[0], "GET_ROOM_DETAILS") && count == 2)
        return room_details(db, user_id, role, id, reply, capacity);
    return error_reply(reply, capacity, "INVALID_REQUEST");
}
