#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include "exam_stats.h"
#include "logger.h"
#include "grade_hash.h"

// Đầu ra là kết quả trung bình của các phòng thi 
void handleListRooms(sqlite3 *db, int user_id, const char *role, char *resp, size_t resp_size){
    if(!db || !resp || resp_size == 0) return; 
    if(!role || strcasecmp(role, "teacher") != 0){
        snprintf(resp, resp_size, "ERR|PERMISSION_DENIED");
        return;
    }
    // Thống kê kết quả thi các phòng theo từng kíp thi mà phòng đó đang có
    const char *sql = "select r.room_code, r.room_name, c.course_id, c.course_name, s.session_id, s.session_name, "
                    "count(a.attempt_id), avg(a.score), max(a.score), min(a.score) "
                    "from exam_rooms r join sessions s on r.room_id = s.room_id join exams e on e.exam_id = s.exam_id join courses c on c.course_id = e.course_id "
                    "left join attempts a on s.session_id = a.session_id and a.status = 'submitted' "
                    "where r.managed_by = ? "
                    "group by r.room_id, s.session_id "
                    "order by r.room_code, s.start_time;";
    sqlite3_stmt *stmt = NULL;
    if(sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK){
        loggerWrite(LOG_ERROR, "DB", -1, user_id, "LIST_RESULT_ROOMS", "FAILED", "SQLite prepare: %s", sqlite3_errmsg(db));
        snprintf(resp, resp_size, "ERR|DB_ERROR");
        return;
    }
    sqlite3_bind_int(stmt, 1, user_id);
    size_t offset = (size_t)snprintf(resp, resp_size, "OK|RESULT_ROOMS|");
    int first = 1;
    int count = 0;

    while(sqlite3_step(stmt) == SQLITE_ROW){
        const char *rCode = (const char *)sqlite3_column_text(stmt, 0);
        const char *rName = (const char *)sqlite3_column_text(stmt, 1);
        const char *cName = (const char *)sqlite3_column_text(stmt, 3);
        const char *sName = (const char *)sqlite3_column_text(stmt, 5);

        int written = snprintf(resp + offset, resp_size - offset, "%s%s~%s~%d~%s~%d~%s~%d~%.2f~%.2f~%.2f", first ? "" : ";", rCode ? rCode : "no", rName ? rName : "no", sqlite3_column_int(stmt, 2), cName ? cName : "no", sqlite3_column_int(stmt, 4), sName ? sName : "no", sqlite3_column_int(stmt, 6), sqlite3_column_double(stmt, 7), sqlite3_column_double(stmt, 8), sqlite3_column_double(stmt, 9));
        if (written < 0 || (size_t)written >= resp_size - offset) break;
        offset += (size_t)written;
        first = 0;
        count++;
    }
    sqlite3_finalize(stmt);
    loggerWrite(LOG_INFO, "STATS", -1, user_id, "LIST_RESULT_ROOMS", "OK", "Returned %d rows", count);
}

// Lấy ra thông tin của từng sinh viên ở trong 1 phòng thi
void handleListRoom(sqlite3 *db, int user_id, const char *role, const char *roomCode, char *resp, size_t resp_size){
    if(!db || !roomCode || !resp || resp_size == 0) return;
    if(!role || strcasecmp(role, "teacher") != 0){
        snprintf(resp, resp_size, "ERR|PERMISSION_DENIED");
        return;
    }
    if(strlen(roomCode) == 0){
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS"); 
        return;
    }
    // Lấy danh sách sinh viên ở trong phòng kèm điểm cuối cùng có sắp xếp theo điểm giảm dần
    const char *sql = "select s.session_id, s.session_name, u.user_id, u.fullname, u.username, coalesce(a.status, 'absent'), coalesce(a.score, 0.0), coalesce(a.violation_count, 0), coalesce(a.submit_at, 'no') "
                    "from exam_rooms r "
                    "join sessions s on r.room_id = s.room_id "
                    "left join room_students rs on rs.room_id = r.room_id "
                    "left join users u on u.user_id = rs.student_id "
                    "left join attempts a on a.student_id = u.user_id and a.session_id = s.session_id "
                    "where r.room_code = ? and r.managed_by = ? "
                    "order by s.start_time, a.score desc, u.username;";
    
    sqlite3_stmt *stmt = NULL;
    if(sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK){
        loggerWrite(LOG_ERROR, "DB", -1, user_id, "LIST_RESULT_ROOM", "FAILED", "SQLite prepare: %s", sqlite3_errmsg(db));
        snprintf(resp, resp_size, "ERR|DB_ERROR");
        return;
    }
    sqlite3_bind_text(stmt, 1, roomCode, -1, SQLITE_STATIC);
    sqlite3_bind_int(stmt, 2, user_id);
    size_t offset = (size_t)snprintf(resp, resp_size, "OK|RESULT_ROOM|");
    int first = 1;
    int found = 0; 
    int count = 0;
    while(sqlite3_step(stmt) == SQLITE_ROW){
        found = 1; 
        if(sqlite3_column_type(stmt, 2) == SQLITE_NULL) continue; 
        int written = snprintf(resp + offset, resp_size - offset, "%s%d~%s~%d~%s~%s~%s~%.2f~%d~%s", first ? "" : ";", sqlite3_column_int(stmt, 0), sqlite3_column_text(stmt, 1), sqlite3_column_int(stmt, 2), sqlite3_column_text(stmt, 3), sqlite3_column_text(stmt, 4), sqlite3_column_text(stmt, 5), sqlite3_column_double(stmt, 6), sqlite3_column_int(stmt, 7), sqlite3_column_text(stmt, 8));
        if (written < 0 || (size_t)written >= resp_size - offset) break;
        offset += (size_t)written;
        first = 0;
        count++;
    }
    sqlite3_finalize(stmt);
    if(!found){
        snprintf(resp, resp_size, "ERR|ROOM_NOT_FOUND");
        return;
    }
    loggerWrite(LOG_INFO, "STATS", -1, user_id, "LIST_RESULT_ROOM", "OK", "Room=%s rows=%d", roomCode, count);
}
// Lấy thông tin chi tiết ở từng sinh viên kèm đáp án mà thí sinh đó trả lời
void handleExportRoomDetail(sqlite3 *db, int user_id, const char *role, const char *roomCode, char *resp, size_t resp_size){
    if(!db || !roomCode || !resp || resp_size == 0) return;
    if(!role || strcasecmp(role, "teacher") != 0){
        snprintf(resp, resp_size, "ERR|PERMISSION_DENIED");
        return;
    }
    if(strlen(roomCode) == 0){
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS");
        return;
    }
    // Kiểm tra phòng thi hiện tại
    const char *sqlCheckRoom = "select room_id from exam_rooms where room_code = ? and managed_by = ? limit 1;";
    sqlite3_stmt *stRoom = NULL;
    if(sqlite3_prepare_v2(db, sqlCheckRoom, -1, &stRoom, NULL) != SQLITE_OK){
        snprintf(resp, resp_size, "ERR|DB_ERROR");
        return;
    }
    sqlite3_bind_text(stRoom, 1, roomCode, -1, SQLITE_STATIC);
    sqlite3_bind_int(stRoom, 2, user_id);
    if(sqlite3_step(stRoom) != SQLITE_ROW){
        sqlite3_finalize(stRoom);
        snprintf(resp, resp_size, "ERR|ROOM_NOT_FOUND");
        return;
    }
    sqlite3_finalize(stRoom);
    // Lấy toàn bộ danh sách thí sinh trong phòng thi qua tất cả các ca thi 
    const char *sqlStudents = "select s.session_id, s.session_name, e.question_count, u.fullname, u.username, coalesce(a.status, 'absent'), coalesce(a.score, 0.0), coalesce(a.violation_count, 0), coalesce(a.submit_at, 'no'), coalesce(a.attempt_id, 0) from exam_rooms r join sessions s on r.room_id = s.room_id join exams e on s.exam_id = e.exam_id join room_students rs on rs.room_id = r.room_id join users u on u.user_id = rs.student_id left join attempts a on a.student_id = u.user_id and a.session_id = s.session_id where r.room_code = ? and r.managed_by = ? order by s.start_time asc, u.username asc;";
    sqlite3_stmt *stStudent = NULL;
    if(sqlite3_prepare_v2(db, sqlStudents, -1, &stStudent, NULL) != SQLITE_OK){
        loggerWrite(LOG_ERROR, "DB", -1, user_id, "EXPORT_ROOM_DETAIL", "FAILED", "SQLite prepare failed: %s", sqlite3_errmsg(db));
        snprintf(resp, resp_size, "ERR|DB_ERROR");
        return;
    }
    sqlite3_bind_text(stStudent, 1, roomCode, -1, SQLITE_STATIC);
    sqlite3_bind_int(stStudent, 2, user_id);
    size_t offset = (size_t)snprintf(resp, resp_size, "OK|ROOM_DETAIL|");
    int first = 1;
    int rowCount = 0;
    // Đọc từng cột là thông tin của mỗi sinh viên trong phòng thi
    while(sqlite3_step(stStudent) == SQLITE_ROW){
        int sessionId = sqlite3_column_int(stStudent, 0);
        const char *sessionName = (const char *)sqlite3_column_text(stStudent, 1);
        int questionCount = sqlite3_column_int(stStudent, 2);
        const char *fullname = (const char *)sqlite3_column_text(stStudent, 3);
        const char *username = (const char *)sqlite3_column_text(stStudent, 4);
        const char *status = (const char *)sqlite3_column_text(stStudent, 5);
        double score = sqlite3_column_double(stStudent, 6);
        int violations = sqlite3_column_int(stStudent, 7);
        const char *submitAt = (const char *)sqlite3_column_text(stStudent, 8);
        int attemptId = sqlite3_column_int(stStudent, 9);
        int correctCount = 0;
        if (status && strcasecmp(status, "submitted") == 0 && questionCount > 0) {
            double rawCorrect = (score * (double)questionCount) / 10.0;
            correctCount = (int)(rawCorrect + 0.5);
            if (correctCount < 0) correctCount = 0;
            if (correctCount > questionCount) correctCount = questionCount;
        }
        char ansJoined[2048] = {0};
        size_t aOff = 0;
        // Nếu đã tham gia 1 kíp thi
        if(attemptId > 0){
            const char *sqlAns = "select aq.attempt_question_id, coalesce((select group_concat(coalesce((select char(64 + rn) from (select option_id, row_number() over (order by option_id asc) as rn from question_options where question_id = aq.question_id) where option_id = a.selected_option_id), a.answer_text), ', ') from answers a where a.attempt_question_id = aq.attempt_question_id), 'No answer') from attempt_questions aq where aq.attempt_id = ? order by aq.attempt_question_id asc;";
            sqlite3_stmt *stAns = NULL;
            if(sqlite3_prepare_v2(db, sqlAns, -1, &stAns, NULL) == SQLITE_OK){
                sqlite3_bind_int(stAns, 1, attemptId);
                int qIdx = 0;
                while(sqlite3_step(stAns) == SQLITE_ROW){
                    const char *ansTxt = (const char *)sqlite3_column_text(stAns, 1);
                    char cleanAns[512] = {0};
                    snprintf(cleanAns, sizeof(cleanAns), "%s", ansTxt ? ansTxt : "No answer");
                    for(char *p = cleanAns; *p; p++){
                        if(*p == '|' || *p == ';' || *p == '~' || *p == '^' || *p == '\n' || *p == '\r') *p = ' ';
                    }
                    int w = snprintf(ansJoined + aOff, sizeof(ansJoined) - aOff, "%s%s", qIdx == 0 ? "":"^", cleanAns);
                    if(w > 0 && (size_t)w < sizeof(ansJoined) - aOff) aOff += (size_t)w;
                    qIdx++;
                }
                sqlite3_finalize(stAns);
            }
        }
        // Nếu thí sinh chưa làm bài thì điền sẵn Not yet cho đủ số lượng câu hỏi của đề 
        if(aOff  == 0){
            for(int q = 0; q < questionCount; q++){
                int w = snprintf(ansJoined + aOff, sizeof(ansJoined) - aOff, "%sNot yet", q == 0 ? "":"^");
                if(w > 0 && (size_t)w < sizeof(ansJoined) - aOff) aOff += (size_t)w;
            }
        }
        char verifyStatus[16] = "none";
        if (attemptId > 0 && status && strcasecmp(status, "submitted") == 0) {
            if (gradeHashVerify(db, attemptId, verifyStatus, sizeof(verifyStatus)) != 0) {
                snprintf(verifyStatus, sizeof(verifyStatus), "error");
            }
        }
        else if (attemptId > 0) {
            snprintf(verifyStatus, sizeof(verifyStatus), "pending");
        }
        int written = snprintf(resp + offset, resp_size - offset, "%s%d~%s~%d~%s~%s~%s~%d~%.2f~%d~%s~%s~%s",
                               first ? "" : ";",
                               sessionId,
                               sessionName ? sessionName : "no",
                               questionCount,
                               fullname ? fullname : "",
                               username ? username : "",
                               status ? status : "absent",
                               correctCount,
                               score,
                               violations,
                               submitAt ? submitAt : "no",
                               ansJoined,
                               verifyStatus);
        if(written < 0 || (size_t)written >= resp_size - offset) break;
        offset += (size_t)written;
        first = 0;
        rowCount++;
    }
    sqlite3_finalize(stStudent);
    loggerWrite(LOG_INFO, "STATS", -1, user_id, "EXPORT_ROOM_DETAIL", "OK", "Room=%s rows=%d", roomCode, rowCount);
}