#include<stdio.h>
#include<stdlib.h>
#include<string.h>
#include<strings.h>
#include<ctype.h>
#include "exam_submit.h"
#include "exam_session.h"
#include "logger.h"
#include "grade_hash.h"

static void trimInPlace(char *str) {
    if(!str) return;
    char *start = str; 
    while(*start && isspace((unsigned char)*start)) start++;
    if(start != str) memmove(str, start, strlen(start) + 1);
    size_t len = strlen(str);
    while(len > 0 && isspace((unsigned char)str[len - 1])) str[--len] = '\0';
}


void handleSubmitExam(sqlite3 *db, int user_id, const char *role, int attempt_id, char *resp, size_t resp_size) {
    if(!db || !resp || resp_size == 0) return;
    if(!role || (strcmp(role, "student") != 0)){
        snprintf(resp, resp_size, "ERR|PERMISSION_DENIED");
        return;
    }
    if(attempt_id <= 0) {
        snprintf(resp, resp_size, "ERR|INVALID_ATTEMPT_ID");
        return;
    }
    // Kiểm tra có tồn tại student đó hay không
    const char *sqlCheck = "select student_id, status from attempts where attempt_id = ?;";
    sqlite3_stmt *stmtCheck = NULL;
    if(sqlite3_prepare_v2(db, sqlCheck, -1, &stmtCheck, NULL) != SQLITE_OK){
        snprintf(resp, resp_size, "ERR|DB_ERROR");
        return;
    }
    sqlite3_bind_int(stmtCheck, 1, attempt_id);
    if(sqlite3_step(stmtCheck) != SQLITE_ROW){
        sqlite3_finalize(stmtCheck);
        snprintf(resp, resp_size, "ERR|ATTEMPT_NOT_FOUND");
        return;
    }
    // Kiểm tra có đúng là người nộp bài hay không
    // Tránh trường hợp sinh viên A nộp bài cho sinh viên B nếu đoán được mã số sinh viên của nhau
    int ownerId = sqlite3_column_int(stmtCheck, 0);
    const char *status = (const char *)sqlite3_column_text(stmtCheck, 1);
    if(ownerId != user_id){
        sqlite3_finalize(stmtCheck);
        snprintf(resp, resp_size, "ERR|PERMISSION_DENIED");
        return;
    }
    if(status && strcasecmp(status, "submitted") == 0){
        sqlite3_finalize(stmtCheck);
        snprintf(resp, resp_size, "ERR|ALREADY_SUBMITTED");
        return;
    }
    sqlite3_finalize(stmtCheck);
    // Bắt đầu giao dịch nộp bài rồi chấm điểm
    // Sử dụng giao dịch để đảm bảo dữ liệu trả về phải được chấm điểm đầy đủ không có lỗi ở giữa 
    sqlite3_exec(db, "BEGIN TRANSACTION;", NULL, NULL, NULL);
    // Tải danh sách các câu hỏi của lượt thi của sinh viên hiện tại
    const char *sqlQuestion = "select aq.attempt_question_id, q.question_id, q.question_type from attempt_questions aq join questions q on aq.question_id = q.question_id where aq.attempt_id = ? order by aq.attempt_question_id asc;";
    sqlite3_stmt *stmtQuestion = NULL;
    if(sqlite3_prepare_v2(db, sqlQuestion, -1, &stmtQuestion, NULL) != SQLITE_OK){
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL);
        snprintf(resp, resp_size, "ERR|DB_ERROR");
        return;
    }
    sqlite3_bind_int(stmtQuestion, 1, attempt_id);
    int aqIds[1000] = {0}; // Giả sử không có quá 1000 câu hỏi trong một bài thi
    int qIds[1000] = {0}; // Mã câu hỏi gốc
    char qTypes[1000][20] = {{0}}; // Dạng câu hỏi
    int count = 0;
    while(sqlite3_step(stmtQuestion) == SQLITE_ROW && count < 1000){
        aqIds[count] = sqlite3_column_int(stmtQuestion, 0);
        qIds[count] = sqlite3_column_int(stmtQuestion, 1);
        const char *qType = (const char *)sqlite3_column_text(stmtQuestion, 2);
        snprintf(qTypes[count], sizeof(qTypes[count]), "%s", qType ? qType : "");
        count++;
    }
    sqlite3_finalize(stmtQuestion);
    // Nếu đề không có câu nào thì ROLLBACK rồi thoát 
    if(count == 0){
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL);
        snprintf(resp, resp_size, "ERR|NO_QUESTIONS_FOUND");
        return;
    }
    // Bắt đầu tính điểm 
    double pointPerQuestion = 10.0 / (double) count; // Điểm mỗi câu đúng được chia trung bình như nhau
    int correctCount = 0;
    double totalScore = 0.0;
    for(int i = 0; i < count; i++){
        int isCorrect = 0;
        // Tìm đúng đáp án rồi so sánh xem có phải là đáp án đúng hay không
        if(strcmp(qTypes[i], "single_choice") == 0){
            const char *sqlSC = "select qo.is_correct from answers a join question_options qo on a.selected_option_id = qo.option_id where a.attempt_question_id = ? limit 1;";
            sqlite3_stmt *st = NULL;
            if(sqlite3_prepare_v2(db, sqlSC, -1, &st, NULL) == SQLITE_OK){
                sqlite3_bind_int(st, 1, aqIds[i]);
                if(sqlite3_step(st) == SQLITE_ROW && sqlite3_column_int(st, 0) == 1){
                    isCorrect = 1;
                }
                sqlite3_finalize(st);
            }  
        }
        // Phải đúng hết đáp án mới có điểm
        else if(strcmp(qTypes[i], "multiple_choice") == 0){
            const char *sqlMC = "select (select count(*) from question_options where question_id = ? and is_correct = 1), (select count(distinct a.selected_option_id) from answers a join question_options qo on a.selected_option_id = qo.option_id where a.attempt_question_id = ? and qo.is_correct = 1), (select count(*) from answers a join question_options qo on a.selected_option_id = qo.option_id where a.attempt_question_id = ? and qo.is_correct = 0);";
            sqlite3_stmt *st = NULL;
            if(sqlite3_prepare_v2(db, sqlMC, -1, &st, NULL) == SQLITE_OK){
                sqlite3_bind_int(st, 1, qIds[i]);
                sqlite3_bind_int(st, 2, aqIds[i]);
                sqlite3_bind_int(st, 3, aqIds[i]);
                if(sqlite3_step(st) == SQLITE_ROW){
                    // Đếm xem có bao nhiêu đáp án đúng của câu hỏi
                    int totalCorrectOpts = sqlite3_column_int(st, 0);
                    // Đếm xem có bao nhiêu đáp án đúng mà sinh viên chọn
                    int chosenCorrectOpts = sqlite3_column_int(st, 1);
                    // Đáp án sai mà sinh viên chọn 
                    int chosenWrongOpts = sqlite3_column_int(st, 2);
                    if(totalCorrectOpts > 0 && chosenCorrectOpts == totalCorrectOpts && chosenWrongOpts == 0) isCorrect = 1;
                }
                sqlite3_finalize(st);
            }
        }
        else if(strcmp(qTypes[i], "short_answer") == 0){
            const char *sqlSA = "select answer_text from answers where attempt_question_id = ? limit 1;";
            sqlite3_stmt *st_ans = NULL;
            char userAns[512] = {0};
            int hasAns = 0;
            // Lấy đáp án sinh viên điền rồi loại bỏ kí tự trống
            if(sqlite3_prepare_v2(db, sqlSA, -1, &st_ans, NULL) == SQLITE_OK){
                sqlite3_bind_int(st_ans, 1, aqIds[i]);
                if(sqlite3_step(st_ans) == SQLITE_ROW){
                    
                    const char *txt = (const char *)sqlite3_column_text(st_ans, 0);
                    if(txt){
                        snprintf(userAns, sizeof(userAns), "%s", txt);
                        trimInPlace(userAns);
                        hasAns = 1;
                    }
                }
                sqlite3_finalize(st_ans);
            }
            // So sánh 2 câu trả lời với nhau chỉ cần tìm được 1 dòng đúng là được ghi nhận điểm
            if(hasAns && strlen(userAns) > 0){
                const char *sqlSA = "select answer_text from question_short_answers where question_id = ?;";
                sqlite3_stmt *st = NULL;
                if(sqlite3_prepare_v2(db, sqlSA, -1, &st, NULL) == SQLITE_OK){
                    sqlite3_bind_int(st, 1, qIds[i]);
                    while(sqlite3_step(st) == SQLITE_ROW){
                        const char *k = (const char *)sqlite3_column_text(st, 0);
                        if(k){
                            char keyBuf[512] = {0};
                            snprintf(keyBuf, sizeof(keyBuf), "%s", k);
                            trimInPlace(keyBuf);
                            if(strcasecmp(userAns, keyBuf) == 0){
                                isCorrect = 1;
                                break;
                            }
                        }
                    }
                    sqlite3_finalize(st);
                }
            }
        }
        double qScore = isCorrect ? pointPerQuestion : 0.0;
        if(isCorrect){
            correctCount++;
            totalScore += qScore;
        }
        const char *sqlUpdateAns = "update answers set is_correct = ?, score = ? where attempt_question_id = ?;"; 
        sqlite3_stmt *st = NULL;
        if(sqlite3_prepare_v2(db, sqlUpdateAns, -1, &st, NULL) == SQLITE_OK){
            sqlite3_bind_int(st, 1, isCorrect);
            sqlite3_bind_double(st, 2, qScore);
            sqlite3_bind_int(st, 3, aqIds[i]);
            sqlite3_step(st);
            sqlite3_finalize(st);
        }
    }
    const char *sqlUpdateFull = "update attempts set score = round(?, 2), submit_at = datetime('now', 'localtime'), status = 'submitted' where attempt_id = ?;";
    sqlite3_stmt *st = NULL;
    if(sqlite3_prepare_v2(db, sqlUpdateFull, -1, &st, NULL) != SQLITE_OK){
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL,NULL);
        snprintf(resp, resp_size, "ERR|DB_ERROR");
        return;
    }
    sqlite3_bind_double(st, 1, totalScore);
    sqlite3_bind_int(st, 2, attempt_id);
    if(sqlite3_step(st) != SQLITE_DONE){
        sqlite3_finalize(st);
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL);
        snprintf(resp, resp_size, "ERR|DB_ERROR");
        return;
    }
    sqlite3_finalize(st);
    // Phần này của Hưng thêm vào
    if (exam_session_capture_review(db, attempt_id) < 0) {
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL);
        snprintf(resp, resp_size, "ERR|DB_ERROR");
        return;
    }

    // Phần này của Hiếu bổ sung tính năng băm đáp án
    char gradeHex[100] = {0};
    if(gradeHashCompute(db, attempt_id, gradeHex, sizeof(gradeHex)) != 0){
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL);
        snprintf(resp, resp_size, "ERR|DB_ERROR");
        return;
    }
    // Cập nhật đáp án băm 
    const char *sqlHash = "update attempts set grade_hash = ? where attempt_id = ?;";
    sqlite3_stmt *stHash = NULL;
    if (sqlite3_prepare_v2(db, sqlHash, -1, &stHash, NULL) != SQLITE_OK) {
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL);
        snprintf(resp, resp_size, "ERR|DB_ERROR");
        return;
    }
    sqlite3_bind_text(stHash, 1, gradeHex, -1, SQLITE_STATIC);
    sqlite3_bind_int(stHash, 2, attempt_id);
    if (sqlite3_step(stHash) != SQLITE_DONE) {
        sqlite3_finalize(stHash);
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL);
        snprintf(resp, resp_size, "ERR|DB_ERROR");
        return;
    }
    sqlite3_finalize(stHash);
    // Phần ban đầu
    sqlite3_exec(db, "COMMIT;", NULL, NULL, NULL);
    snprintf(resp, resp_size, "OK|SUBMIT_RESULT|%.2f|%d|%d", totalScore, correctCount, count);
    loggerWrite(LOG_INFO, "EXAM", -1, user_id, "SUBMIT_EXAM", "OK", "attempt = %d score = %.2f (%d/%d)", attempt_id, totalScore, correctCount, count);
}