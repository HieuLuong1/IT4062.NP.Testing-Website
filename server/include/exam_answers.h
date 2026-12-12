#ifndef SOICTEST_EXAM_ANSWERS_H
#define SOICTEST_EXAM_ANSWERS_H
#include <sqlite3.h>
#include <stddef.h>
/* Chuyển bảng answers cũ sang cấu trúc lưu được nhiều lựa chọn mỗi câu. */
int exam_answers_migrate(sqlite3 *db);
/* Lưu câu trả lời của sinh viên đã đăng nhập; trả 0/ -1 và phản hồi OK/ERR. */
int exam_answers_save(sqlite3 *db, int student_id, const char *command,
                      char *reply, size_t capacity);
#endif
