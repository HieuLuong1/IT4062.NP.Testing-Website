#ifndef SOICTEST_EXAM_SESSION_H
#define SOICTEST_EXAM_SESSION_H
#include <sqlite3.h>
#include <stddef.h>

/* Vào/khôi phục lượt thi: chỉ trả nội dung câu và lựa chọn, không trả đáp án đúng. */
int exam_session_start(sqlite3 *db, int student_id, const char *command,
                       char *reply, size_t capacity);
/* Đọc điểm lượt đã nộp của chính sinh viên, không trả câu hỏi/đáp án đúng. */
int exam_session_result(sqlite3 *db, int student_id, const char *command,
                        char *reply, size_t capacity);
#endif
