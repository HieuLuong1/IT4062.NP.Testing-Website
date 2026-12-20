#include "exam_answers.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>

/** Bỏ UNIQUE(attempt_question_id) của schema cũ, giữ nguyên các câu trả lời.
 * Một câu nhiều lựa chọn cần một dòng cho mỗi option để dùng bộ chấm hiện có.
 * Chạy lúc khởi động; transaction bảo đảm không để bảng ở trạng thái chuyển dở. */
int exam_answers_migrate(sqlite3 *db) {
    sqlite3_stmt *stmt = NULL;
    const char *check = "SELECT 1 FROM pragma_index_list('answers') l "
        "WHERE l.\"unique\"=1 AND (SELECT count(*) FROM pragma_index_info(l.name))=1 "
        "AND EXISTS(SELECT 1 FROM pragma_index_info(l.name) WHERE name='attempt_question_id')";
    if (sqlite3_prepare_v2(db, check, -1, &stmt, NULL) != SQLITE_OK) return -1;
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc == SQLITE_DONE) return 0;
    if (rc != SQLITE_ROW) return -1;
    const char *sql =
        "BEGIN IMMEDIATE;"
        "CREATE TABLE answers_v2 (answer_id INTEGER PRIMARY KEY AUTOINCREMENT,"
        "attempt_question_id INTEGER NOT NULL,selected_option_id INTEGER,answer_text TEXT,"
        "is_correct INTEGER DEFAULT 0 CHECK(is_correct IN (0,1)),score REAL DEFAULT 0.0,"
        "updated_at TEXT DEFAULT (datetime('now','localtime')),"
        "FOREIGN KEY(attempt_question_id) REFERENCES attempt_questions(attempt_question_id) ON DELETE CASCADE,"
        "FOREIGN KEY(selected_option_id) REFERENCES question_options(option_id) ON DELETE SET NULL);"
        "INSERT INTO answers_v2 SELECT answer_id,attempt_question_id,selected_option_id,answer_text,"
        "is_correct,score,updated_at FROM answers;"
        "DROP TABLE answers;ALTER TABLE answers_v2 RENAME TO answers;"
        "CREATE INDEX answers_question_idx ON answers(attempt_question_id);COMMIT;";
    if (sqlite3_exec(db, sql, NULL, NULL, NULL) == SQLITE_OK) return 0;
    sqlite3_exec(db, "ROLLBACK", NULL, NULL, NULL);
    return -1;
}

/** Nhận SAVE_ANSWER|attempt_question_id|JSON đã tách LF từ TCP.
 * ID sinh viên lấy từ phiên đăng nhập. Lưu thay thế trong một transaction:
 * kiểm tra quyền/thời gian -> kiểm tra payload -> xóa cũ -> ghi mới.
 * JSON dùng {"option_ids":[...]} hoặc {"text":"..."}; rỗng là xóa câu trả lời.
 * Trả 0 nếu lưu đủ, -1 nếu lỗi; reply nhận bản tin, hàm không gửi socket. */
int exam_answers_save(sqlite3 *db, int student_id, const char *command,
                      char *reply, size_t capacity) {
    const char *error = "INVALID_REQUEST";
    sqlite3_stmt *stmt = NULL;
    int transaction = 0, rc;
    if (!db || !command || !reply || capacity < 128) goto fail;
    if (student_id <= 0) { error = "UNAUTHENTICATED"; goto fail; }
    const char *prefix = "SAVE_ANSWER|";
    if (strncmp(command, prefix, strlen(prefix))) goto fail;
    const char *start = command + strlen(prefix);
    const char *separator = strchr(start, '|');
    if (!separator || separator == start) goto fail;
    for (const char *p = start; p < separator; p++) if (*p < '0' || *p > '9') goto fail;
    errno = 0;
    char *end;
    sqlite3_int64 id = strtoll(start, &end, 10);
    if (errno || end != separator || id <= 0) goto fail;
    const char *payload = separator + 1;
    /* Kiểm tra json_valid riêng trước khi gọi json_type trên dữ liệu client. */
    if (sqlite3_prepare_v2(db, "SELECT json_valid(?)", -1, &stmt, NULL) != SQLITE_OK) goto database_error;
    sqlite3_bind_text(stmt, 1, payload, -1, SQLITE_TRANSIENT);
    rc = sqlite3_step(stmt);
    int valid = rc == SQLITE_ROW && sqlite3_column_int(stmt, 0);
    sqlite3_finalize(stmt); stmt = NULL;
    if (!valid) goto fail;
    if (sqlite3_exec(db, "BEGIN IMMEDIATE", NULL, NULL, NULL) != SQLITE_OK) goto database_error;
    transaction = 1;
    const char *sql = "SELECT q.question_type FROM attempt_questions aq "
        "JOIN questions q ON q.question_id=aq.question_id JOIN attempts a ON a.attempt_id=aq.attempt_id "
        "JOIN sessions s ON s.session_id=a.session_id JOIN exams e ON e.exam_id=s.exam_id "
        "JOIN exam_rooms r ON r.room_id=s.room_id "
        "JOIN users u ON u.user_id=a.student_id JOIN room_students rs ON rs.room_id=s.room_id AND rs.student_id=a.student_id "
        "WHERE aq.attempt_question_id=? AND a.student_id=? AND u.role='student' AND u.status='approved' "
        "AND rs.status='active' AND a.status='in_progress' AND s.status='running' "
        "AND (r.type='practice' OR (s.start_time<=datetime('now','localtime') AND s.end_time>datetime('now','localtime') "
        "AND datetime(a.start_at,'+'||e.duration_minute||' minutes')>datetime('now','localtime')))";
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) goto database_error;
    sqlite3_bind_int64(stmt, 1, id); sqlite3_bind_int(stmt, 2, student_id);
    rc = sqlite3_step(stmt);
    if (rc != SQLITE_ROW) { error = rc == SQLITE_DONE ? "ANSWER_NOT_ALLOWED" : "DATABASE_ERROR"; goto fail; }
    int short_answer = !strcmp((const char *)sqlite3_column_text(stmt, 0), "short_answer");
    int single = !strcmp((const char *)sqlite3_column_text(stmt, 0), "single_choice");
    sqlite3_finalize(stmt); stmt = NULL;
    /* Mỗi payload đúng một khóa; từ chối ID trùng, sai kiểu, hoặc option của câu khác. */
    sql = short_answer ?
        "SELECT json_type(?1)='object' AND (SELECT count(*) FROM json_each(?1))=1 "
        "AND json_type(?1,'$.text')='text' AND length(CAST(json_extract(?1,'$.text') AS BLOB))<=500 "
        "AND instr(json_extract(?1,'$.text'),char(0))=0" :
        "SELECT json_type(?1)='object' AND (SELECT count(*) FROM json_each(?1))=1 "
        "AND json_type(?1,'$.option_ids')='array' "
        "AND (?3=0 OR json_array_length(?1,'$.option_ids')<=1) "
        "AND NOT EXISTS(SELECT 1 FROM json_each(?1,'$.option_ids') j WHERE j.type!='integer' OR j.value<=0 "
        "OR NOT EXISTS(SELECT 1 FROM question_options o JOIN attempt_questions aq ON aq.question_id=o.question_id "
        "WHERE aq.attempt_question_id=?2 AND o.option_id=j.value)) "
        "AND (SELECT count(*)=count(DISTINCT value) FROM json_each(?1,'$.option_ids'))";
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) goto database_error;
    sqlite3_bind_text(stmt, 1, payload, -1, SQLITE_TRANSIENT);
    if (!short_answer) { sqlite3_bind_int64(stmt, 2, id); sqlite3_bind_int(stmt, 3, single); }
    rc = sqlite3_step(stmt);
    valid = rc == SQLITE_ROW && sqlite3_column_int(stmt, 0);
    sqlite3_finalize(stmt); stmt = NULL;
    if (!valid) goto fail;
    if (sqlite3_prepare_v2(db, "DELETE FROM answers WHERE attempt_question_id=?", -1, &stmt, NULL) != SQLITE_OK) goto database_error;
    sqlite3_bind_int64(stmt, 1, id);
    if (sqlite3_step(stmt) != SQLITE_DONE) goto database_error;
    sqlite3_finalize(stmt); stmt = NULL;
    sql = short_answer ?
        "INSERT INTO answers(attempt_question_id,answer_text) SELECT ?1,json_extract(?2,'$.text') "
        "WHERE length(trim(json_extract(?2,'$.text')))>0" :
        "INSERT INTO answers(attempt_question_id,selected_option_id) SELECT ?1,value FROM json_each(?2,'$.option_ids')";
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) goto database_error;
    sqlite3_bind_int64(stmt, 1, id); sqlite3_bind_text(stmt, 2, payload, -1, SQLITE_TRANSIENT);
    if (sqlite3_step(stmt) != SQLITE_DONE) goto database_error;
    sqlite3_finalize(stmt); stmt = NULL;
    if (sqlite3_exec(db, "COMMIT", NULL, NULL, NULL) != SQLITE_OK) goto database_error;
    snprintf(reply, capacity, "OK|SAVE_ANSWER|%lld\n", (long long)id);
    return 0;
database_error:
    error = "DATABASE_ERROR";
fail:
    if (stmt) sqlite3_finalize(stmt);
    if (transaction) sqlite3_exec(db, "ROLLBACK", NULL, NULL, NULL);
    if (reply && capacity) snprintf(reply, capacity, "ERR|%s\n", error);
    return -1;
}
