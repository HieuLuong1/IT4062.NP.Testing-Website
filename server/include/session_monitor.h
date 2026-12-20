#ifndef SOICTEST_SESSION_MONITOR_H
#define SOICTEST_SESSION_MONITOR_H
#include <sqlite3.h>
#include <stddef.h>
/* GET_SESSION_PROGRESS|session_id[|cursor]: chỉ chủ phòng được đọc tiến độ. */
int session_monitor_handle(sqlite3 *db, int user_id, const char *command,
                           char *reply, size_t capacity);
#endif
