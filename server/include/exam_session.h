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
/* Lưu bản chụp kết quả luyện tập trong transaction nộp bài. */
int exam_session_capture_review(sqlite3 *db, int attempt_id);
int exam_session_history(sqlite3 *db, int student_id, const char *command, char *reply, size_t capacity);
/* Xem lại chi tiết từng câu, phương án đã chọn và đáp án chuẩn (chỉ cho phòng luyện tập). */
int exam_session_review(sqlite3 *db, int student_id, const char *command,
                        char *reply, size_t capacity);
#endif
