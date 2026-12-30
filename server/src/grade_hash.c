#define _POSIX_C_SOURCE 200809L
#include "grade_hash.h"
#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static int sha256_file_os(FILE *fp, char out_hex[65]) {
    if (!fp) return -1;
    // Đưa con trỏ về đầu file
    rewind(fp);
    // Chuẩn bị đường dẫn để lưu mã băm 
    int fd = fileno(fp);
    if (fd < 0) return -1;

    char cmd[256];
    snprintf(cmd, sizeof(cmd), "sha256sum </dev/fd/%d 2>/dev/null", fd);

    FILE *pipe = popen(cmd, "r");
    if (!pipe) return -1;
    // Lệnh trả về được ghi vào buf 
    char buf[256] = {0};
    char *ok = fgets(buf, sizeof(buf), pipe);
    int rc = pclose(pipe);
    if (!ok || rc != 0) return -1;

    for (int i = 0; i < 64; i++) {
        unsigned char c = (unsigned char)buf[i];
        if (!isxdigit(c)) return -1;
        out_hex[i] = (char)tolower(c);
    }
    out_hex[64] = '\0';
    return 0;
}

// Lấy thông tin của sinh viên kèm các đáp án trả lời rồi băm ra 
int gradeHashCompute(sqlite3 *db, int attempt_id, char *out_hex, size_t out_sz) {
    if (!db || attempt_id <= 0 || !out_hex || out_sz < 65) return -1;
    // Truy vấn để lấy thông tin của sinh viên 
    const char *sqlAttempt =
        "SELECT session_id, student_id, COALESCE(submit_at, ''), COALESCE(score, 0.0) "
        "FROM attempts WHERE attempt_id = ?;";
    sqlite3_stmt *st = NULL;
    if (sqlite3_prepare_v2(db, sqlAttempt, -1, &st, NULL) != SQLITE_OK) return -1;
    sqlite3_bind_int(st, 1, attempt_id);

    if (sqlite3_step(st) != SQLITE_ROW) {
        sqlite3_finalize(st);
        return -1;
    }

    int session_id = sqlite3_column_int(st, 0);
    int student_id = sqlite3_column_int(st, 1);
    const char *submit_at = (const char *)sqlite3_column_text(st, 2);
    long long score_scaled = llround(sqlite3_column_double(st, 3) * 10000.0);

    FILE *tf = tmpfile();
    if (!tf) {
        sqlite3_finalize(st);
        return -1;
    }

    fprintf(tf, "ATTEMPT|%d|%d|%d|%s|%lld\n", attempt_id, session_id, student_id, submit_at ? submit_at : "", score_scaled);
    sqlite3_finalize(st);
    // Trả về các dòng dữ liệu của 1 lượt thi của sinh viên đó mỗi dòng gồm mã câu hỏi, đáp án đã chọn, đúng/sai, điểm, nội dung câu trả lời 
    const char *sqlAns =
        "SELECT aq.attempt_question_id, COALESCE(a.selected_option_id, 0), "
        "COALESCE(a.is_correct, 0), COALESCE(a.score, 0.0), COALESCE(a.answer_text, '') "
        "FROM attempt_questions aq "
        "LEFT JOIN answers a ON a.attempt_question_id = aq.attempt_question_id "
        "WHERE aq.attempt_id = ? "
        "ORDER BY aq.attempt_question_id ASC, a.answer_id ASC;";
    if (sqlite3_prepare_v2(db, sqlAns, -1, &st, NULL) != SQLITE_OK) {
        fclose(tf);
        return -1;
    }
    sqlite3_bind_int(st, 1, attempt_id);

    int step_rc;
    while ((step_rc = sqlite3_step(st)) == SQLITE_ROW) {
        int aq_id = sqlite3_column_int(st, 0);
        int opt_id = sqlite3_column_int(st, 1);
        int is_corr = sqlite3_column_int(st, 2);
        long long q_scaled = llround(sqlite3_column_double(st, 3) * 10000.0);
        const char *txt = (const char *)sqlite3_column_text(st, 4);
        fprintf(tf, "ANS|%d|%d|%d|%lld|%s\n", aq_id, opt_id, is_corr, q_scaled, txt ? txt : "");
    }
    sqlite3_finalize(st);

    if (step_rc != SQLITE_DONE) {
        fclose(tf);
        return -1;
    }

    fflush(tf);
    char hex[65] = {0};
    int h_rc = sha256_file_os(tf, hex);
    fclose(tf);
    if (h_rc != 0) return -1;

    snprintf(out_hex, out_sz, "%s", hex);
    return 0;
}

// Kiểm tra: lấy mã băm đã lưu ở trong CSDL, tính toán lại mã băm hiện tại rồi so sánh 2 phiên bản với nhau để trả về cảnh báo 
int gradeHashVerify(sqlite3 *db, int attempt_id, char *status_out, size_t status_sz) {
    if (!db || attempt_id <= 0 || !status_out || status_sz == 0) return -1;
    // Lấy mã băm trước đó trong CSDL
    const char *sql = "SELECT COALESCE(grade_hash, '') FROM attempts WHERE attempt_id = ?;";
    sqlite3_stmt *st = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &st, NULL) != SQLITE_OK) {
        snprintf(status_out, status_sz, "error");
        return -1;
    }
    sqlite3_bind_int(st, 1, attempt_id);

    char stored[128] = {0};
    if (sqlite3_step(st) == SQLITE_ROW) {
        const char *txt = (const char *)sqlite3_column_text(st, 0);
        snprintf(stored, sizeof(stored), "%s", txt ? txt : "");
    }
    sqlite3_finalize(st);
    // Bài chưa có mã băm nào
    if (stored[0] == '\0') {
        snprintf(status_out, status_sz, "legacy");
        return 0;
    }
    // Băm lại 1 lần nữa bằng cách gọi hàm gradeHashCompute
    char recomputed[65] = {0};
    // Nếu lỗi DB thì trả error
    if (gradeHashCompute(db, attempt_id, recomputed, sizeof(recomputed)) != 0) { 
        snprintf(status_out, status_sz, "error");
        return -1;
    }
    // So sánh kết quả cuối xem có bị thay đổi hay không
    snprintf(status_out, status_sz, "%s", strcmp(stored, recomputed) == 0 ? "verified" : "tampered");
    return 0;
}