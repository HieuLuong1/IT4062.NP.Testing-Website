#ifndef EXAM_SUBMIT_H
#define EXAM_SUBMIT_H

#include<stddef.h>
#include<sqlite3.h>

void handleSubmitExam(sqlite3 *db, int user_id, const char *role, int attemp_id, char *resp, size_t resp_size);
#endif