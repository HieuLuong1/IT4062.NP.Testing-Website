/**
 * =============================================================================
 * File: server/src/exam_manager.c
 * Mục đích: Xử lý nghiệp vụ Quản lý Ngân hàng câu hỏi & Phân loại độ khó (Mục 6 & 12).
 *
 * Kiến trúc xử lý chung trong module:
 *   - Mọi hàm public đều nhận lệnh đã tách trường từ protocol.c và ghi kết quả vào resp.
 *   - Luồng kiểm soát theo hình phễu (fail-fast):
 *       (1) Kiểm tra phiên đăng nhập & vai trò teacher đã duyệt (require_approved_teacher)
 *       (2) Kiểm tra định dạng tham số + ký tự phân cách cấm ('|', ';', '~')
 *       (3) Kiểm tra quyền giảng dạy môn học / quyền tác giả câu hỏi
 *       (4) Truy vấn hoặc ghi SQLite (dùng Transaction khi ghi 2 bảng câu hỏi + đáp án)
 * =============================================================================
 */
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include "exam_manager.h"
#include "logger.h"

#define MAX_QUESTION_OPTIONS 10
#define MAX_OPT_LEN          512

/* Cấu trúc trung gian chứa 1 phương án/đáp án sau khi parse sạch từ chuỗi client gửi lên */
typedef struct {
    int is_correct;          /* 1 nếu là đáp án đúng, 0 nếu là phương án nhiễu */
    char text[MAX_OPT_LEN];  /* Nội dung phương án hoặc câu trả lời ngắn */
} ParsedOption;

/* ============================================================================
 * PHẦN 1: CÁC HÀM PHỤ TRỢ (KIỂM TRA QUYỀN, VALIDATE CHUỖI, THAO TÁC DB)
 * ============================================================================ */

/**
 * @brief Kiểm tra tài khoản hiện tại có phải Giảng viên hợp lệ và đã được duyệt hay không.
 * @param db        Kết nối SQLite để đối chiếu lại bảng users & teachers (tránh tin cache cũ).
 * @param client    Phiên kết nối cần kiểm tra quyền.
 * @param resp      Buffer ghi thông báo lỗi nếu bị từ chối.
 * @param resp_size Kích thước buffer resp.
 * @return 1 nếu đúng là Giảng viên đã được Admin duyệt; 0 nếu không hợp lệ.
 */
static int require_approved_teacher(sqlite3 *db, ClientSession *client, char *resp, size_t resp_size) {
    if (!db || !client) { snprintf(resp, resp_size, "ERR|INTERNAL_ERROR|Loi he thong"); return 0; }
    if (!client->is_authenticated || client->user_id <= 0) { snprintf(resp, resp_size, "ERR|UNAUTHENTICATED|Vui long dang nhap"); return 0; }
    if (strcasecmp(client->role, "teacher") != 0) { snprintf(resp, resp_size, "ERR|FORBIDDEN|Chuc nang chi danh cho Giang vien"); return 0; }

    /* Truy vấn lại DB để chắc chắn GV có hồ sơ teachers và không bị Admin khóa sau lúc login */
    const char *sql = "SELECT 1 FROM users u JOIN teachers t ON t.teacher_id=u.user_id WHERE u.user_id=? AND u.role='teacher' AND u.status='approved' LIMIT 1;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi kiem tra quyen"); return 0; }
    sqlite3_bind_int(stmt, 1, client->user_id);
    int ok = (sqlite3_step(stmt) == SQLITE_ROW);
    sqlite3_finalize(stmt);
    if (!ok) snprintf(resp, resp_size, "ERR|FORBIDDEN|Tai khoan giang vien chua duoc duyet");
    return ok;
}

/**
 * @brief Kiểm tra Giảng viên có được phân công giảng dạy môn học chứa chapter_id không.
 * @param db         Kết nối SQLite.
 * @param teacher_id ID của giảng viên đang thao tác.
 * @param chapter_id ID chương học cần kiểm tra.
 * @return 1 nếu GV dạy môn chứa chương này; 0 nếu không phụ trách; -1 nếu lỗi truy vấn DB.
 */
static int teacher_owns_chapter(sqlite3 *db, int teacher_id, int chapter_id) {
    /* Nối bảng chapters -> teacher_courses để xác định chương có nằm trong môn của GV không */
    const char *sql = "SELECT 1 FROM chapters ch JOIN teacher_courses tc ON tc.course_id=ch.course_id WHERE ch.chapter_id=? AND tc.teacher_id=? LIMIT 1;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) return -1;
    sqlite3_bind_int(stmt, 1, chapter_id);
    sqlite3_bind_int(stmt, 2, teacher_id);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    return (rc == SQLITE_ROW) ? 1 : ((rc == SQLITE_DONE) ? 0 : -1);
}

/**
 * @brief Kiểm tra câu hỏi qid có tồn tại và do chính teacher_id tạo ra hay không.
 * @param db         Kết nối SQLite.
 * @param qid        ID câu hỏi muốn sửa hoặc xóa.
 * @param teacher_id ID giảng viên hiện tại.
 * @param resp       Buffer ghi mã lỗi QUESTION_NOT_FOUND hoặc FORBIDDEN nếu không đạt.
 * @param resp_size  Kích thước buffer resp.
 * @return 1 nếu đúng tác giả tạo câu hỏi; 0 nếu không tồn tại hoặc của giảng viên khác.
 */
static int require_question_owner(sqlite3 *db, int qid, int teacher_id, char *resp, size_t resp_size) {
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, "SELECT created_by FROM questions WHERE question_id=? LIMIT 1;", -1, &stmt, NULL) != SQLITE_OK) {
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi kiem tra cau hoi");
        return 0;
    }
    sqlite3_bind_int(stmt, 1, qid);
    int rc = sqlite3_step(stmt);
    int owner_id = (rc == SQLITE_ROW) ? sqlite3_column_int(stmt, 0) : -1;
    sqlite3_finalize(stmt);

    if (rc == SQLITE_DONE) { snprintf(resp, resp_size, "ERR|QUESTION_NOT_FOUND|Khong tim thay cau hoi"); return 0; }
    if (rc != SQLITE_ROW) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi truy van cau hoi"); return 0; }
    if (owner_id != teacher_id) { snprintf(resp, resp_size, "ERR|FORBIDDEN|Chi tac gia tao cau hoi moi duoc chinh sua hoac xoa"); return 0; }
    return 1;
}

/** @brief Chuyển chuỗi toàn chữ số sang số nguyên >= 0 (trả 0 nếu hợp lệ, -1 nếu có ký tự lạ). */
static int parse_non_neg_int(const char *s, int *out_val) {
    if (!s || *s == '\0') return -1;
    for (const char *p = s; *p; p++) if (!isdigit((unsigned char)*p)) return -1;
    *out_val = atoi(s);
    return 0;
}

/** @brief Kiểm tra chuỗi có chứa ký tự phân cách giao thức ('|', ';', '~') hoặc ký tự điều khiển không. */
static int has_forbidden_chars(const char *s) {
    if (!s) return 1;
    for (const char *p = s; *p; p++) {
        unsigned char c = (unsigned char)*p;
        if (*p == '|' || *p == ';' || *p == '~' || c < 32 || c == 127) return 1;
    }
    return 0;
}

/** @brief Kiểm tra dạng câu hỏi có nằm trong 3 loại hợp lệ của schema hay không. */
static int is_valid_type(const char *t) {
    return t && (!strcmp(t, "single_choice") || !strcmp(t, "multiple_choice") || !strcmp(t, "short_answer"));
}

/** @brief Kiểm tra độ khó có nằm trong 4 mức chuẩn của schema hay không. */
static int is_valid_difficulty(const char *d) {
    return d && (!strcmp(d, "easy") || !strcmp(d, "medium") || !strcmp(d, "hard") || !strcmp(d, "very_hard"));
}

/**
 * @brief Tách chuỗi tại chỗ theo ký tự delim (thay delim bằng '\0', không dùng strtok để giữ trường rỗng).
 * @return Số phần tách được vào mảng out[].
 */
static int split_inplace(char *str, char delim, char *out[], int max_parts) {
    if (!str || *str == '\0' || !out || max_parts <= 0) return 0;
    int count = 0;
    out[count++] = str;
    for (char *p = str; *p; p++) {
        if (*p == delim) { *p = '\0'; if (count < max_parts) out[count++] = p + 1; else break; }
    }
    return count;
}

/**
 * @brief Thay thế các ký tự phân cách ('|', ';', '~', '\r', '\n') trong dữ liệu DB thành khoảng trắng
 *        để bản tin gửi về Client không bao giờ bị lệch cột hoặc vỡ dòng.
 */
static void sanitize_wire_text(const char *src, char *dst, size_t dst_size) {
    if (!dst || dst_size == 0) return;
    if (!src) { dst[0] = '\0'; return; }
    size_t i = 0;
    for (; src[i] && i + 1 < dst_size; i++) {
        char c = src[i];
        dst[i] = (c == '|' || c == ';' || c == '~' || c == '\r' || c == '\n') ? ' ' : c;
    }
    dst[i] = '\0';
}

/**
 * @brief Tách và kiểm tra hợp lệ chuỗi answers_payload trước khi mở Transaction ghi DB.
 * @param q_type    Dạng câu hỏi ("single_choice", "multiple_choice", hoặc "short_answer").
 * @param payload   Chuỗi đáp án ("1~A;0~B" với trắc nghiệm hoặc "ans1;ans2" với điền từ).
 * @param opts      Mảng đầu ra nhận tối đa MAX_QUESTION_OPTIONS phương án đã làm sạch.
 * @param resp      Buffer ghi lỗi nếu số phương án hoặc số đáp án đúng sai quy định.
 * @param resp_size Kích thước buffer resp.
 * @return Số lượng phương án/đáp án hợp lệ (> 0), hoặc -1 nếu payload không hợp lệ.
 */
static int parse_answers_payload(const char *q_type, const char *payload, ParsedOption opts[], char *resp, size_t resp_size) {
    if (!payload || !*payload) { snprintf(resp, resp_size, "ERR|INVALID_OPTIONS|Thieu du lieu dap an"); return -1; }
    char buf[4096];
    strncpy(buf, payload, sizeof(buf) - 1);
    buf[sizeof(buf) - 1] = '\0';

    /* Bước 1: Tách các phương án ngăn cách nhau bởi ';' */
    char *items[MAX_QUESTION_OPTIONS];
    int n_items = split_inplace(buf, ';', items, MAX_QUESTION_OPTIONS);
    if (n_items <= 0) { snprintf(resp, resp_size, "ERR|INVALID_OPTIONS|Danh sach dap an rong"); return -1; }

    /* Bước 2A: Nếu là câu điền từ (short_answer) -> mỗi phần tử là một đáp án chấp nhận */
    if (strcmp(q_type, "short_answer") == 0) {
        for (int i = 0; i < n_items; i++) {
            if (!*items[i] || has_forbidden_chars(items[i])) { snprintf(resp, resp_size, "ERR|INVALID_OPTIONS|Dap an ngan khong hop le"); return -1; }
            opts[i].is_correct = 1;
            strncpy(opts[i].text, items[i], MAX_OPT_LEN - 1);
            opts[i].text[MAX_OPT_LEN - 1] = '\0';
        }
        return n_items;
    }

    /* Bước 2B: Nếu là câu trắc nghiệm -> tối thiểu 2 phương án, mỗi phương án có dạng "<0|1>~<noi_dung>" */
    if (n_items < 2) { snprintf(resp, resp_size, "ERR|INVALID_OPTIONS|Cau trac nghiem can it nhat 2 phuong an"); return -1; }
    int correct = 0;
    for (int i = 0; i < n_items; i++) {
        char *parts[2];
        if (split_inplace(items[i], '~', parts, 2) != 2 || (strcmp(parts[0], "0") && strcmp(parts[0], "1")) ||
            !*parts[1] || has_forbidden_chars(parts[1])) {
            snprintf(resp, resp_size, "ERR|INVALID_OPTIONS|Phuong an phai co dang <0|1>~<noi_dung>");
            return -1;
        }
        opts[i].is_correct = (parts[0][0] == '1');
        correct += opts[i].is_correct;
        strncpy(opts[i].text, parts[1], MAX_OPT_LEN - 1);
        opts[i].text[MAX_OPT_LEN - 1] = '\0';
    }

    /* Bước 3: Kiểm tra ràng buộc số lượng đáp án đúng theo loại câu hỏi */
    if (!strcmp(q_type, "single_choice") && correct != 1) { snprintf(resp, resp_size, "ERR|INVALID_OPTIONS|Cau 1 dap an phai chon dung 1 dap an dung"); return -1; }
    if (!strcmp(q_type, "multiple_choice") && correct < 1) { snprintf(resp, resp_size, "ERR|INVALID_OPTIONS|Cau nhieu dap an can it nhat 1 dap an dung"); return -1; }
    return n_items;
}

/**
 * @brief Gom chung bước kiểm tra đầu vào + quyền chương học + parse đáp án cho cả CREATE và UPDATE.
 * @return Số đáp án hợp lệ (> 0) và gán *out_ch_id nếu đạt tất cả kiểm tra; trả -1 nếu có lỗi.
 */
static int validate_and_prepare_question(sqlite3 *db, int teacher_id, const char *ch_str, const char *q_type, const char *diff, const char *content, const char *payload, int *out_ch_id, ParsedOption opts[], char *resp, size_t resp_size) {
    if (parse_non_neg_int(ch_str, out_ch_id) != 0 || *out_ch_id <= 0) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Ma chuong khong hop le"); return -1; }
    if (!is_valid_type(q_type)) { snprintf(resp, resp_size, "ERR|INVALID_QUESTION_TYPE|Dang cau hoi khong hop le"); return -1; }
    if (!is_valid_difficulty(diff)) { snprintf(resp, resp_size, "ERR|INVALID_DIFFICULTY|Muc do kho khong hop le"); return -1; }
    if (!content || strlen(content) < 3 || has_forbidden_chars(content)) { snprintf(resp, resp_size, "ERR|INVALID_CONTENT|Noi dung cau hoi qua ngan hoac chua ky tu cam"); return -1; }

    /* Không cho phép GV chèn câu hỏi vào chương của môn mà GV không giảng dạy */
    int owns = teacher_owns_chapter(db, teacher_id, *out_ch_id);
    if (owns <= 0) { snprintf(resp, resp_size, owns < 0 ? "ERR|DATABASE_ERROR|Loi kiem tra chuong" : "ERR|FORBIDDEN_COURSE|Ban khong phu trach mon hoc cua chuong nay"); return -1; }
    return parse_answers_payload(q_type, payload, opts, resp, resp_size);
}

/**
 * @brief Chèn toàn bộ đáp án trong mảng opts[] vào question_options hoặc question_short_answers.
 * @note  Hàm này được gọi bên trong Transaction của CREATE_QUESTION và UPDATE_QUESTION.
 * @return 0 nếu lưu đủ tất cả dòng; -1 nếu gặp lỗi SQLite (caller sẽ ROLLBACK).
 */
static int insert_question_answers(sqlite3 *db, int qid, const char *q_type, const ParsedOption opts[], int n_opts) {
    const char *sql = !strcmp(q_type, "short_answer")
        ? "INSERT INTO question_short_answers (question_id, answer_text) VALUES (?, ?);"
        : "INSERT INTO question_options (question_id, content, is_correct) VALUES (?, ?, ?);";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) return -1;
    for (int i = 0; i < n_opts; i++) {
        sqlite3_bind_int(stmt, 1, qid);
        sqlite3_bind_text(stmt, 2, opts[i].text, -1, SQLITE_TRANSIENT);
        if (strcmp(q_type, "short_answer") != 0) sqlite3_bind_int(stmt, 3, opts[i].is_correct);
        if (sqlite3_step(stmt) != SQLITE_DONE) { sqlite3_finalize(stmt); return -1; }
        sqlite3_reset(stmt); /* Đưa statement về trạng thái ban đầu để tái sử dụng cho dòng tiếp theo */
    }
    sqlite3_finalize(stmt);
    return 0;
}

/** @brief Thực thi câu SQL nhận đúng 1 tham số question_id (dùng để xóa đáp án cũ khi UPDATE). */
static int exec_by_qid(sqlite3 *db, const char *sql, int qid) {
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) return -1;
    sqlite3_bind_int(stmt, 1, qid);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    return (rc == SQLITE_DONE) ? 0 : -1;
}

/* ============================================================================
 * PHẦN 2: CÁC HÀM XỬ LÝ LỆNH CHÍNH (ĐƯỢC GỌI TRỰC TIẾP TỪ protocol.c)
 * ============================================================================ */

void manager_handle_list_chapters(sqlite3 *db, ClientSession *client, char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Lấy các môn học GV phụ trách trong teacher_courses và join sang chapters */
    const char *sql = "SELECT c.course_id, c.course_name, ch.chapter_id, ch.title FROM teacher_courses tc JOIN courses c ON c.course_id=tc.course_id JOIN chapters ch ON ch.course_id=c.course_id WHERE tc.teacher_id=? ORDER BY c.course_id, ch.chapter_id;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Khong the tai danh sach chuong"); return; }
    sqlite3_bind_int(stmt, 1, client->user_id);

    /* Bước 2: Lần lượt nối từng dòng vào resp (ngăn dòng bằng ';', ngăn cột bằng '~') */
    size_t offset = (size_t)snprintf(resp, resp_size, "OK|MY_CHAPTERS|");
    int first = 1, count = 0;
    while (sqlite3_step(stmt) == SQLITE_ROW) {
        char cname[128], title[128];
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 1), cname, sizeof(cname));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 3), title, sizeof(title));
        int w = snprintf(resp + offset, resp_size - offset, "%s%d~%s~%d~%s", first ? "" : ";", sqlite3_column_int(stmt, 0), cname, sqlite3_column_int(stmt, 2), title);
        /* Dừng ghi nếu buffer resp đầy để tránh tràn bộ nhớ */
        if (w < 0 || (size_t)w >= resp_size - offset) break;
        offset += (size_t)w; first = 0; count++;
    }
    sqlite3_finalize(stmt);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "LIST_MY_CHAPTERS", "OK", "rows=%d", count);
}

void manager_handle_list_questions(sqlite3 *db, ClientSession *client, const char *course_id_str, const char *q_type, const char *difficulty, const char *keyword, char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra tính hợp lệ của 4 tham số lọc */
    int course_id = 0;
    if (parse_non_neg_int(course_id_str, &course_id) != 0) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Ma mon hoc khong hop le"); return; }
    if (!q_type || (strcmp(q_type, "all") != 0 && !is_valid_type(q_type))) { snprintf(resp, resp_size, "ERR|INVALID_QUESTION_TYPE|Dang cau hoi khong hop le"); return; }
    if (!difficulty || (strcmp(difficulty, "all") != 0 && !is_valid_difficulty(difficulty))) { snprintf(resp, resp_size, "ERR|INVALID_DIFFICULTY|Muc do kho khong hop le"); return; }
    const char *kw = keyword ? keyword : "";

    /* Bước 2: Dùng 1 câu SQL Prepared Statement gom cả 4 điều kiện lọc (tránh nối chuỗi SQL thủ công) */
    /* Mẹo: khi truyền 0 / 'all' / '', biểu thức vế trái (? = 'all') đúng -> tự bỏ qua điều kiện lọc đó */
    const char *sql =
        "SELECT q.question_id, c.course_name, ch.title, q.question_type, q.difficulty, "
        "CASE WHEN q.created_by=? THEN 1 ELSE 0 END, u.fullname, q.content "
        "FROM questions q JOIN chapters ch ON ch.chapter_id=q.chapter_id JOIN courses c ON c.course_id=ch.course_id "
        "JOIN teacher_courses tc ON tc.course_id=c.course_id JOIN users u ON u.user_id=q.created_by "
        "WHERE tc.teacher_id=? AND (?=0 OR c.course_id=?) AND (?='all' OR q.question_type=?) AND (?='all' OR q.difficulty=?) AND (?='' OR q.content LIKE '%'||?||'%') "
        "ORDER BY q.question_id DESC;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi truy van danh sach cau hoi"); return; }
    sqlite3_bind_int(stmt, 1, client->user_id); sqlite3_bind_int(stmt, 2, client->user_id);
    sqlite3_bind_int(stmt, 3, course_id);       sqlite3_bind_int(stmt, 4, course_id);
    sqlite3_bind_text(stmt, 5, q_type, -1, SQLITE_STATIC);       sqlite3_bind_text(stmt, 6, q_type, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 7, difficulty, -1, SQLITE_STATIC);   sqlite3_bind_text(stmt, 8, difficulty, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 9, kw, -1, SQLITE_TRANSIENT);        sqlite3_bind_text(stmt, 10, kw, -1, SQLITE_TRANSIENT);

    /* Bước 3: Đóng gói kết quả kèm cờ is_owner (1/0) để Client biết câu nào được phép Sửa/Xóa */
    size_t offset = (size_t)snprintf(resp, resp_size, "OK|QUESTIONS|");
    int first = 1, count = 0;
    while (sqlite3_step(stmt) == SQLITE_ROW) {
        char cname[128], ch_t[128], author[128], content[512];
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 1), cname, sizeof(cname));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 2), ch_t, sizeof(ch_t));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 6), author, sizeof(author));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 7), content, sizeof(content));
        const char *type = (const char *)sqlite3_column_text(stmt, 3);
        const char *diff = (const char *)sqlite3_column_text(stmt, 4);
        int w = snprintf(resp + offset, resp_size - offset, "%s%d~%s~%s~%s~%s~%d~%s~%s", first ? "" : ";",
                         sqlite3_column_int(stmt, 0), cname, ch_t, type ? type : "", diff ? diff : "", sqlite3_column_int(stmt, 5), author, content);
        if (w < 0 || (size_t)w >= resp_size - offset) break;
        offset += (size_t)w; first = 0; count++;
    }
    sqlite3_finalize(stmt);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "LIST_QUESTIONS", "OK", "rows=%d", count);
}

void manager_handle_get_question(sqlite3 *db, ClientSession *client, const char *question_id_str, char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra ID và đọc phần đầu câu hỏi (chỉ cho xem nếu thuộc môn GV phụ trách) */
    int qid = 0;
    if (parse_non_neg_int(question_id_str, &qid) != 0 || qid <= 0) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Ma cau hoi khong hop le"); return; }
    const char *q_sql = "SELECT q.chapter_id, q.question_type, q.difficulty, q.content FROM questions q JOIN chapters ch ON ch.chapter_id=q.chapter_id JOIN teacher_courses tc ON tc.course_id=ch.course_id WHERE q.question_id=? AND tc.teacher_id=? LIMIT 1;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, q_sql, -1, &stmt, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi truy van chi tiet"); return; }
    sqlite3_bind_int(stmt, 1, qid);
    sqlite3_bind_int(stmt, 2, client->user_id);
    if (sqlite3_step(stmt) != SQLITE_ROW) { sqlite3_finalize(stmt); snprintf(resp, resp_size, "ERR|QUESTION_NOT_FOUND|Khong tim thay cau hoi"); return; }

    int chapter_id = sqlite3_column_int(stmt, 0);
    char q_type[32] = {0}, diff[32] = {0}, content[2048] = {0};
    if (sqlite3_column_text(stmt, 1)) strncpy(q_type, (const char *)sqlite3_column_text(stmt, 1), sizeof(q_type) - 1);
    if (sqlite3_column_text(stmt, 2)) strncpy(diff, (const char *)sqlite3_column_text(stmt, 2), sizeof(diff) - 1);
    sanitize_wire_text((const char *)sqlite3_column_text(stmt, 3), content, sizeof(content));
    sqlite3_finalize(stmt);

    /* Bước 2: Dựa vào q_type để đọc bảng đáp án tương ứng và nối vào cuối resp */
    size_t offset = (size_t)snprintf(resp, resp_size, "OK|QUESTION|%d|%d|%s|%s|%s|", qid, chapter_id, q_type, diff, content);
    const char *ans_sql = !strcmp(q_type, "short_answer")
        ? "SELECT 1, answer_text FROM question_short_answers WHERE question_id=? ORDER BY short_ans_id;"
        : "SELECT is_correct, content FROM question_options WHERE question_id=? ORDER BY option_id;";
    if (sqlite3_prepare_v2(db, ans_sql, -1, &stmt, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi tai dap an"); return; }
    sqlite3_bind_int(stmt, 1, qid);
    int first = 1;
    while (sqlite3_step(stmt) == SQLITE_ROW) {
        char opt[MAX_OPT_LEN];
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 1), opt, sizeof(opt));
        int w = !strcmp(q_type, "short_answer")
            ? snprintf(resp + offset, resp_size - offset, "%s%s", first ? "" : ";", opt)
            : snprintf(resp + offset, resp_size - offset, "%s%d~%s", first ? "" : ";", sqlite3_column_int(stmt, 0), opt);
        if (w < 0 || (size_t)w >= resp_size - offset) break;
        offset += (size_t)w; first = 0;
    }
    sqlite3_finalize(stmt);
}

void manager_handle_create_question(sqlite3 *db, ClientSession *client, const char *chapter_id_str, const char *q_type, const char *difficulty, const char *content, const char *answers_payload, char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra toàn bộ đầu vào & quyền chương học trước khi mở Transaction */
    int chapter_id = 0;
    ParsedOption opts[MAX_QUESTION_OPTIONS];
    int n_opts = validate_and_prepare_question(db, client->user_id, chapter_id_str, q_type, difficulty, content, answers_payload, &chapter_id, opts, resp, resp_size);
    if (n_opts <= 0) return;

    /* Bước 2: Dùng Transaction để bảo đảm lưu trọn vẹn cả bảng questions lẫn bảng đáp án (hoặc rollback hết) */
    if (sqlite3_exec(db, "BEGIN IMMEDIATE;", NULL, NULL, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi mo transaction"); return; }
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, "INSERT INTO questions (chapter_id, created_by, content, question_type, difficulty) VALUES (?, ?, ?, ?, ?);", -1, &stmt, NULL) != SQLITE_OK) {
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL); snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi luu cau hoi"); return;
    }
    sqlite3_bind_int(stmt, 1, chapter_id);
    sqlite3_bind_int(stmt, 2, client->user_id);
    sqlite3_bind_text(stmt, 3, content, -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(stmt, 4, q_type, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 5, difficulty, -1, SQLITE_STATIC);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);

    int new_qid = (rc == SQLITE_DONE) ? (int)sqlite3_last_insert_rowid(db) : 0;
    if (new_qid <= 0 || insert_question_answers(db, new_qid, q_type, opts, n_opts) != 0 || sqlite3_exec(db, "COMMIT;", NULL, NULL, NULL) != SQLITE_OK) {
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL);
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Khong the luu cau hoi va dap an");
        return;
    }
    snprintf(resp, resp_size, "OK|CREATE_QUESTION|%d", new_qid);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "CREATE_QUESTION", "OK", "qid=%d type=%s", new_qid, q_type);
}

void manager_handle_update_question(sqlite3 *db, ClientSession *client, const char *question_id_str, const char *chapter_id_str, const char *q_type, const char *difficulty, const char *content, const char *answers_payload, char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra ID, quyền tác giả (created_by) và dữ liệu mới */
    int qid = 0, chapter_id = 0;
    if (parse_non_neg_int(question_id_str, &qid) != 0 || qid <= 0) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Ma cau hoi khong hop le"); return; }
    if (!require_question_owner(db, qid, client->user_id, resp, resp_size)) return;
    ParsedOption opts[MAX_QUESTION_OPTIONS];
    int n_opts = validate_and_prepare_question(db, client->user_id, chapter_id_str, q_type, difficulty, content, answers_payload, &chapter_id, opts, resp, resp_size);
    if (n_opts <= 0) return;

    /* Bước 2: Mở Transaction -> Cập nhật bảng questions */
    if (sqlite3_exec(db, "BEGIN IMMEDIATE;", NULL, NULL, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi mo transaction"); return; }
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, "UPDATE questions SET chapter_id=?, content=?, question_type=?, difficulty=? WHERE question_id=? AND created_by=?;", -1, &stmt, NULL) != SQLITE_OK) {
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL); snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi cap nhat cau hoi"); return;
    }
    sqlite3_bind_int(stmt, 1, chapter_id);
    sqlite3_bind_text(stmt, 2, content, -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(stmt, 3, q_type, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 4, difficulty, -1, SQLITE_STATIC);
    sqlite3_bind_int(stmt, 5, qid);
    sqlite3_bind_int(stmt, 6, client->user_id);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);

    /* Bước 3: Xóa sạch đáp án cũ ở cả 2 bảng (hỗ trợ cả khi đổi dạng câu hỏi) rồi chèn bộ mới */
    if (rc != SQLITE_DONE ||
        exec_by_qid(db, "DELETE FROM question_options WHERE question_id=?;", qid) != 0 ||
        exec_by_qid(db, "DELETE FROM question_short_answers WHERE question_id=?;", qid) != 0 ||
        insert_question_answers(db, qid, q_type, opts, n_opts) != 0 ||
        sqlite3_exec(db, "COMMIT;", NULL, NULL, NULL) != SQLITE_OK) {
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL);
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Khong the cap nhat cau hoi");
        return;
    }
    snprintf(resp, resp_size, "OK|UPDATE_QUESTION|%d", qid);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "UPDATE_QUESTION", "OK", "qid=%d", qid);
}

void manager_handle_delete_question(sqlite3 *db, ClientSession *client, const char *question_id_str, char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra ID và xác nhận chỉ tác giả mới được xóa */
    int qid = 0;
    if (parse_non_neg_int(question_id_str, &qid) != 0 || qid <= 0) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Ma cau hoi khong hop le"); return; }
    if (!require_question_owner(db, qid, client->user_id, resp, resp_size)) return;

    /* Bước 2: Xóa câu hỏi (bảng đáp án tự xóa theo ON DELETE CASCADE) */
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, "DELETE FROM questions WHERE question_id=? AND created_by=?;", -1, &stmt, NULL) != SQLITE_OK) {
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi chuan bi xoa cau hoi"); return;
    }
    sqlite3_bind_int(stmt, 1, qid);
    sqlite3_bind_int(stmt, 2, client->user_id);
    int rc = sqlite3_step(stmt);
    int errcode = sqlite3_extended_errcode(db);
    sqlite3_finalize(stmt);

    /* Nếu câu hỏi đã có sinh viên thi (attempt_questions), SQLite trả lỗi khóa ngoại RESTRICT */
    if (rc != SQLITE_DONE) {
        snprintf(resp, resp_size, ((errcode & 0xFF) == SQLITE_CONSTRAINT)
                 ? "ERR|QUESTION_IN_USE|Cau hoi da duoc su dung trong bai thi, khong the xoa"
                 : "ERR|DATABASE_ERROR|Khong the xoa cau hoi");
        return;
    }
    snprintf(resp, resp_size, "OK|DELETE_QUESTION|%d", qid);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "DELETE_QUESTION", "OK", "qid=%d", qid);
}
