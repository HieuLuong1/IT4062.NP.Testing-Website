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

        offset += snprintf(resp + offset, resp_size - offset, "%s%s~%s~%d~%s~%d~%s~%d~%.2f~%.2f~%.2f", 
                        first ? "" : ";", rCode ? rCode : "no", rName ? rName : "no", sqlite3_column_int(stmt, 2), cName ? cName : "no", sqlite3_column_int(stmt, 4), sName ? sName : "no", sqlite3_column_int(stmt, 6), sqlite3_column_double(stmt, 7), sqlite3_column_double(stmt, 8), sqlite3_column_double(stmt, 9));
        first = 0;
        count++;
    }
    sqlite3_finalize(stmt);
    loggerWrite(LOG_INFO, "STATS", -1, user_id, "LIST_RESULT_ROOMS", "OK", "Returned %d rows", count);
}