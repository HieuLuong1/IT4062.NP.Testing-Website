#ifndef EXAM_STATS_H
#define EXAM_STATS_H

#include <stddef.h>
#include <sqlite3.h>

void handleListRooms(sqlite3 *db, int user_id, const char *role, char *resp, size_t resp_size);
void handleListRoom(sqlite3 *db, int user_id, const char *role, const char *roomCode, char *resp, size_t resp_size);
void handleExportRoomDetail(sqlite3 *db, int user_id, const char *role, const char *roomCode, char *resp, size_t resp_size);

#endif 