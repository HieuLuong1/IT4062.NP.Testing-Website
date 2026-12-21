/*
 * Danh sách phòng giảng viên và phòng chờ (chỉ đọc).
 * Mọi quyền được kiểm tra lại trực tiếp trong SQLite bằng user_id của phiên TCP.
 */
#include "room_lobby.h"
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define PAGE_SIZE 20

static int error_reply(char *reply, size_t capacity, const char *code) {
    if (reply && capacity) snprintf(reply, capacity, "ERR|%s\n", code);
    return -1;
}

/** Cập nhật ở server ngay cả khi không có client mở phòng chờ.
 * Chỉ áp dụng thi thật; không mở kíp tự động và không thay đổi bài làm. */
int room_lobby_expire_sessions(sqlite3 *db) {
    if (!db) return -1;
    const char *sql = "UPDATE sessions SET status='completed' "
        "WHERE status IN ('scheduled','running') AND end_time<=datetime('now','localtime') "
        "AND room_id IN (SELECT room_id FROM exam_rooms WHERE type='official')";
    return sqlite3_exec(db, sql, NULL, NULL, NULL) == SQLITE_OK ? 0 : -1;
}

static int read_id(const char *text, sqlite3_int64 *value) {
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

static int get_role(sqlite3 *db, int user_id, char role[16], char *reply, size_t capacity) {
    if (user_id <= 0) return error_reply(reply, capacity, "UNAUTHENTICATED");
    const char *sql =
        "SELECT role FROM users u WHERE user_id=? AND status='approved' AND "
        "((role='teacher' AND EXISTS(SELECT 1 FROM teachers WHERE teacher_id=u.user_id)) OR "
        "(role='student' AND EXISTS(SELECT 1 FROM students WHERE student_id=u.user_id)))";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return error_reply(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int(stmt, 1, user_id);
    int result = sqlite3_step(stmt);
    const char *role_text = (result == SQLITE_ROW) ? (const char *)sqlite3_column_text(stmt, 0) : NULL;
    if (role_text) snprintf(role, 16, "%s", role_text);
    sqlite3_finalize(stmt);
    if (result == SQLITE_ROW && role_text) return 0;
    return error_reply(reply, capacity, result == SQLITE_DONE ? "FORBIDDEN" : "DATABASE_ERROR");
}

static int authorize_room(sqlite3 *db, int user_id, const char *role, sqlite3_int64 room_id,
                          char *reply, size_t capacity) {
    const char *sql =
        "SELECT managed_by,(SELECT status FROM room_students "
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

static int list_teacher_rooms(sqlite3 *db, int user_id, sqlite3_int64 after,
                              char *reply, size_t capacity) {
    /* page lấy dư 1 dòng (21) để biết còn trang sau không; shown chỉ giữ 20 dòng trả về. */
    const char *sql =
        "WITH page AS ("
        "  SELECT room_id, room_code, room_name, type, visibility,"
        "         (SELECT count(*) FROM sessions s WHERE s.room_id = r.room_id) AS session_count"
        "  FROM exam_rooms r WHERE managed_by = ?1 AND (?2=0 OR room_id < ?2) ORDER BY room_id DESC LIMIT ?3"
        "), shown AS ("
        "  SELECT * FROM page ORDER BY room_id DESC LIMIT ?4"
        ") "
        "SELECT "
        "  CASE WHEN (SELECT count(*) FROM page) > ?4 "
        "       THEN (SELECT min(room_id) FROM shown) ELSE 0 END, "
        "  (SELECT json_group_array(json_object("
        "    'room_id', room_id, 'room_code', room_code, 'room_name', room_name,"
        "    'type', type, 'visibility', visibility, 'session_count', session_count"
        "  )) FROM (SELECT * FROM shown ORDER BY room_id DESC))";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return error_reply(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int(stmt, 1, user_id);
    sqlite3_bind_int64(stmt, 2, after);
    sqlite3_bind_int(stmt, 3, PAGE_SIZE + 1);
    sqlite3_bind_int(stmt, 4, PAGE_SIZE);

    int result = sqlite3_step(stmt);
    if (result != SQLITE_ROW) {
        sqlite3_finalize(stmt);
        return error_reply(reply, capacity, "DATABASE_ERROR");
    }
    sqlite3_int64 next = sqlite3_column_int64(stmt, 0);
    const char *json = (const char *)sqlite3_column_text(stmt, 1);
    if (!json) {
        sqlite3_finalize(stmt);
        return error_reply(reply, capacity, "DATABASE_ERROR");
    }
    int length = snprintf(reply, capacity, "OK|LIST_TEACHER_ROOMS|%lld|%s\n", (long long)next, json);
    sqlite3_finalize(stmt);
    if (length < 0 || (size_t)length >= capacity)
        return error_reply(reply, capacity, "RESPONSE_TOO_LARGE");
    return 0;
}

static int room_details(sqlite3 *db, int user_id, const char *role, sqlite3_int64 room_id,
                        char *reply, size_t capacity) {
    if (authorize_room(db, user_id, role, room_id, reply, capacity) < 0) return -1;
    if (room_lobby_expire_sessions(db) < 0)
        return error_reply(reply, capacity, "DATABASE_ERROR");
    const char *sql =
        "SELECT json_object('room_id',r.room_id,'room_name',r.room_name,'type',r.type,"
        "'visibility',r.visibility,'teacher_name',u.fullname,'can_manage',r.managed_by=?2,"
        "'member_count',(SELECT count(*) FROM room_students WHERE room_id=r.room_id AND status='active'),"
        "'server_time',datetime('now','localtime'),"
        "'sessions',json((SELECT json_group_array(json(item)) FROM ("
        "SELECT json_object('session_id',s.session_id,'session_name',s.session_name,"
        "'exam_id',e.exam_id,'exam_title',e.title,'course_name',c.course_name,"
        "'duration_minute',e.duration_minute,'question_count',e.question_count,"
        "'exam_mode',e.mode,'chapter_ids',e.chapter_ids,"
        "'chapter_names',coalesce((SELECT group_concat(ch.title,', ') FROM chapters ch "
        "WHERE ch.course_id=e.course_id AND e.chapter_ids!='' AND instr(','||e.chapter_ids||',',','||ch.chapter_id||',')>0),''),"
        "'start_time',s.start_time,'end_time',s.end_time,'status',s.status,"
        "'attempt',json((SELECT json_object('attempt_id',a.attempt_id,'status',a.status) "
        "FROM attempts a JOIN users student ON student.user_id=a.student_id "
        "WHERE a.session_id=s.session_id AND a.student_id=?2 AND student.role='student' ORDER BY a.attempt_id DESC LIMIT 1)),"
        "'has_history',EXISTS(SELECT 1 FROM attempts a WHERE a.session_id=s.session_id "
        "AND a.student_id=?2 AND a.status='submitted' AND r.type='practice')) AS item "
        "FROM sessions s JOIN exams e ON e.exam_id=s.exam_id JOIN courses c ON c.course_id=e.course_id "
        "WHERE s.room_id=r.room_id ORDER BY s.start_time,s.session_id)))) "
        "FROM exam_rooms r JOIN users u ON u.user_id=r.managed_by WHERE r.room_id=?1";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return error_reply(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int64(stmt, 1, room_id);
    sqlite3_bind_int(stmt, 2, user_id);

    int result = sqlite3_step(stmt);
    if (result != SQLITE_ROW) {
        sqlite3_finalize(stmt);
        return error_reply(reply, capacity, "DATABASE_ERROR");
    }
    const char *json = (const char *)sqlite3_column_text(stmt, 0);
    int length = json ? snprintf(reply, capacity, "OK|GET_ROOM_DETAILS|%s\n", json) : -1;
    sqlite3_finalize(stmt);
    if (length < 0 || (size_t)length >= capacity)
        return error_reply(reply, capacity, "RESPONSE_TOO_LARGE");
    return 0;
}

int room_lobby_handle(sqlite3 *db, int user_id, const char *command,
                      char *reply, size_t capacity) {
    if (!reply || capacity < 128 || !db || !command)
        return error_reply(reply, capacity, "INVALID_REQUEST");
    char role[16];
    if (get_role(db, user_id, role, reply, capacity) < 0) return -1;

    char copy[1024];
    if (strlen(command) >= sizeof(copy))
        return error_reply(reply, capacity, "INVALID_REQUEST");
    strcpy(copy, command);
    char *fields[3];
    if (fields_split(copy, fields, 3) != 2)
        return error_reply(reply, capacity, "INVALID_REQUEST");

    sqlite3_int64 id;
    if (read_id(fields[1], &id) < 0)
        return error_reply(reply, capacity, "INVALID_REQUEST");
    if (!strcmp(fields[0], "LIST_TEACHER_ROOMS")) {
        if (strcmp(role, "teacher")) return error_reply(reply, capacity, "FORBIDDEN");
        return list_teacher_rooms(db, user_id, id, reply, capacity);
    }
    if (id == 0) return error_reply(reply, capacity, "INVALID_REQUEST");
    if (!strcmp(fields[0], "GET_ROOM_DETAILS"))
        return room_details(db, user_id, role, id, reply, capacity);
    return error_reply(reply, capacity, "INVALID_REQUEST");
}