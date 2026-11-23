#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include "exam_stats.h"
#include "logger.h"

void handleListRooms(sqlite3 *db, int user_id, const char *role, char *resp, size_t resp_size){
    if(!db || !resp || resp_size == 0) return; 
    if(!role || strcasecmp(role, "teacher") != 0){
        snprintf(resp, resp_size, "ERR|PERMISSION_DENIED");
        return;
    }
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