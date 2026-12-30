#ifndef GRADE_HASH_H
#define GRADE_HASH_H

#include <stddef.h>
#include <sqlite3.h>

int gradeHashCompute(sqlite3 *db, int attempt_id, char *out_hex, size_t out_sz);
int gradeHashVerify(sqlite3 *db, int attempt_id, char *status_out, size_t status_sz);

#endif