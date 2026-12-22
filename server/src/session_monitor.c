/* Theo dõi chỉ đọc: mỗi dòng là một lượt đang làm của đúng kíp được yêu cầu.
 * Không phân công thí sinh, không chấm bài và không suy ra trạng thái online. */
#include "session_monitor.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>

#define MONITOR_PAGE_SIZE 20

static int error_reply(char *reply, size_t capacity, const char *code) {
    if (reply && capacity) snprintf(reply, capacity, "ERR|%s\n", code);
    return -1;
}

static int read_id(const char *text, sqlite3_int64 *id) {
    if (!text || !*text) return -1;
    for (const char *p=text; *p; p++) if (*p<'0' || *p>'9') return -1;
    errno=0;
    char *end;
    long long number=strtoll(text, &end, 10);
    if (errno || *end || number<0) return -1;
    *id=(sqlite3_int64)number;
    return 0;
}

/** Đọc ID từ bản tin đã tách LF; quyền lấy từ tài khoản và managed_by trong DB.
 * Trang gồm tối đa 20 lượt in_progress, cursor là attempt_id tăng dần.
 * Tiến độ đếm câu có đáp án đã lưu (EXISTS), không đếm số option đã chọn.
 * Trả 0/ -1, ghi OK|GET_SESSION_PROGRESS|JSON hoặc ERR; không gửi socket tại đây. */
int session_monitor_handle(sqlite3 *db, int user_id, const char *command,
                           char *reply, size_t capacity) {
    if (!db || !command || !reply || capacity<128)
        return error_reply(reply, capacity, "INVALID_REQUEST");
    if (user_id<=0) return error_reply(reply, capacity, "UNAUTHENTICATED");
    const char prefix[]="GET_SESSION_PROGRESS|";
    if (strncmp(command, prefix, sizeof(prefix)-1))
        return error_reply(reply, capacity, "INVALID_REQUEST");
    char copy[128];
    const char *args=command+sizeof(prefix)-1;
    if (strlen(args)>=sizeof(copy)) return error_reply(reply, capacity, "INVALID_REQUEST");
    strcpy(copy,args);
    char *cursor_text=strchr(copy,'|');
    if (cursor_text) *cursor_text++='\0';
    sqlite3_int64 session_id=0, cursor=0;
    if (read_id(copy,&session_id)<0 || session_id==0 ||
        (cursor_text && read_id(cursor_text,&cursor)<0))
        return error_reply(reply, capacity, "INVALID_REQUEST");

    sqlite3_stmt *stmt=NULL;
    const char *sql="SELECT 1 FROM sessions s JOIN exam_rooms r ON r.room_id=s.room_id "
        "JOIN users u ON u.user_id=r.managed_by JOIN teachers t ON t.teacher_id=u.user_id "
        "WHERE s.session_id=? AND r.managed_by=? AND u.role='teacher' AND u.status='approved'";
    if (sqlite3_prepare_v2(db,sql,-1,&stmt,NULL)!=SQLITE_OK)
        return error_reply(reply,capacity,"DATABASE_ERROR");
    sqlite3_bind_int64(stmt,1,session_id);
    sqlite3_bind_int(stmt,2,user_id);
    int rc=sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc!=SQLITE_ROW)
        return error_reply(reply,capacity,rc==SQLITE_DONE ? "FORBIDDEN" : "DATABASE_ERROR");

    /* Lọc theo session_id trước khi phân trang: không lẫn người làm kíp khác.
     * Lượt đã nộp không còn trong bảng theo dõi, vẫn được giữ ở phần thống kê.
     * min(giờ đóng kíp, bắt đầu + thời lượng đề) là hạn thật của từng lượt. */
    sql="WITH page AS (SELECT a.attempt_id,a.student_id,u.fullname,u.username,a.start_at,"
        "(SELECT count(*) FROM attempt_questions aq WHERE aq.attempt_id=a.attempt_id) AS total,"
        "(SELECT count(*) FROM attempt_questions aq WHERE aq.attempt_id=a.attempt_id AND EXISTS("
        "SELECT 1 FROM answers ans WHERE ans.attempt_question_id=aq.attempt_question_id "
        "AND (ans.selected_option_id IS NOT NULL OR length(trim(coalesce(ans.answer_text,'')))>0))) AS answered,"
        "(SELECT max(ans.updated_at) FROM answers ans JOIN attempt_questions aq "
        "ON aq.attempt_question_id=ans.attempt_question_id WHERE aq.attempt_id=a.attempt_id) AS last_saved,"
        "CASE WHEN r.type='practice' THEN 0 ELSE "
        "max(0,CAST(strftime('%s',min(s.end_time,datetime(a.start_at,'+'||e.duration_minute||' minutes'))) "
        "-strftime('%s',datetime('now','localtime')) AS INTEGER)) END AS remaining_seconds "
        "FROM attempts a JOIN users u ON u.user_id=a.student_id JOIN sessions s ON s.session_id=a.session_id "
        "JOIN exam_rooms r ON r.room_id=s.room_id JOIN exams e ON e.exam_id=s.exam_id "
        "WHERE a.session_id=?1 AND a.status='in_progress' "
        "AND a.attempt_id>?2 ORDER BY a.attempt_id LIMIT ?3), "
        "shown AS (SELECT * FROM page ORDER BY attempt_id LIMIT ?4) "
        "SELECT json_object('session_id',s.session_id,'room_id',s.room_id,'room_type',r.type,"
        "'unlimited_time',r.type='practice','session_name',s.session_name,"
        "'exam_title',e.title,'status',s.status,'server_time',datetime('now','localtime'),"
        "'next_cursor',CASE WHEN (SELECT count(*) FROM page)>?4 THEN (SELECT max(attempt_id) FROM shown) ELSE 0 END,"
        "'participants',json((SELECT json_group_array(json_object('attempt_id',attempt_id,'student_id',student_id,"
        "'fullname',fullname,'email',username,'start_at',start_at,'total',total,'answered',answered,"
        "'last_saved',last_saved,'remaining_seconds',remaining_seconds)) FROM (SELECT * FROM shown ORDER BY attempt_id)))) "
        "FROM sessions s JOIN exam_rooms r ON r.room_id=s.room_id JOIN exams e ON e.exam_id=s.exam_id WHERE s.session_id=?1";
    if (sqlite3_prepare_v2(db,sql,-1,&stmt,NULL)!=SQLITE_OK)
        return error_reply(reply,capacity,"DATABASE_ERROR");
    sqlite3_bind_int64(stmt,1,session_id);
    sqlite3_bind_int64(stmt,2,cursor);
    sqlite3_bind_int(stmt,3,MONITOR_PAGE_SIZE+1);
    sqlite3_bind_int(stmt,4,MONITOR_PAGE_SIZE);
    rc=sqlite3_step(stmt);
    if (rc!=SQLITE_ROW) {
        sqlite3_finalize(stmt);
        return error_reply(reply,capacity,rc==SQLITE_DONE ? "SESSION_NOT_FOUND" : "DATABASE_ERROR");
    }
    const char *json=(const char *)sqlite3_column_text(stmt,0);
    int length=json ? snprintf(reply,capacity,"OK|GET_SESSION_PROGRESS|%s\n",json) : -1;
    sqlite3_finalize(stmt);
    if (length<0 || (size_t)length>=capacity)
        return error_reply(reply,capacity,"RESPONSE_TOO_LARGE");
    return 0;
}
