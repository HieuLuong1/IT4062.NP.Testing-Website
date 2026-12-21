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

void manager_handle_list_courses(sqlite3 *db, ClientSession *client, char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;

    /* Lấy toàn bộ môn học kèm cờ đã phân công cho GV (1/0), số chương và số câu hỏi hiện có */
    const char *sql =
        "SELECT c.course_id, c.course_name, "
        "EXISTS(SELECT 1 FROM teacher_courses tc WHERE tc.course_id=c.course_id AND tc.teacher_id=?1), "
        "(SELECT COUNT(*) FROM chapters ch WHERE ch.course_id=c.course_id), "
        "(SELECT COUNT(*) FROM questions q JOIN chapters ch ON ch.chapter_id=q.chapter_id WHERE ch.course_id=c.course_id) "
        "FROM courses c ORDER BY c.course_id;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Khong the tai danh sach mon hoc");
        return;
    }
    sqlite3_bind_int(stmt, 1, client->user_id);

    size_t offset = (size_t)snprintf(resp, resp_size, "OK|COURSES|");
    int first = 1, count = 0;
    while (sqlite3_step(stmt) == SQLITE_ROW) {
        char cname[128];
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 1), cname, sizeof(cname));
        int w = snprintf(resp + offset, resp_size - offset, "%s%d~%s~%d~%d~%d",
                         first ? "" : ";",
                         sqlite3_column_int(stmt, 0),
                         cname,
                         sqlite3_column_int(stmt, 2),
                         sqlite3_column_int(stmt, 3),
                         sqlite3_column_int(stmt, 4));
        if (w < 0 || (size_t)w >= resp_size - offset) break;
        offset += (size_t)w;
        first = 0;
        count++;
    }
    sqlite3_finalize(stmt);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "LIST_COURSES", "OK", "rows=%d", count);
}

void manager_handle_create_course(sqlite3 *db, ClientSession *client, const char *course_name, char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;
    if (!course_name || strlen(course_name) < 2 || strlen(course_name) > 120 || has_forbidden_chars(course_name)) {
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Ten mon hoc phai tu 2 den 120 ky tu va khong chua ky tu cam");
        return;
    }

    /* Tạo môn mới và tự động gắn môn đó cho giảng viên đang thao tác trong 1 transaction */
    if (sqlite3_exec(db, "BEGIN IMMEDIATE;", NULL, NULL, NULL) != SQLITE_OK) {
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi mo giao dich tao mon hoc");
        return;
    }
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, "INSERT INTO courses (course_name) VALUES (?);", -1, &stmt, NULL) != SQLITE_OK) {
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL);
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi tao mon hoc");
        return;
    }
    sqlite3_bind_text(stmt, 1, course_name, -1, SQLITE_TRANSIENT);
    int rc = sqlite3_step(stmt);
    int errcode = sqlite3_extended_errcode(db);
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE) {
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL);
        if ((errcode & 0xFF) == SQLITE_CONSTRAINT) {
            snprintf(resp, resp_size, "ERR|COURSE_EXISTS|Ten mon hoc nay da ton tai");
        } else {
            snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Khong the tao mon hoc moi");
        }
        return;
    }

    int new_cid = (int)sqlite3_last_insert_rowid(db);
    if (sqlite3_prepare_v2(db, "INSERT OR IGNORE INTO teacher_courses (teacher_id, course_id) VALUES (?, ?);", -1, &stmt, NULL) != SQLITE_OK) {
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL);
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi gan mon cho giang vien");
        return;
    }
    sqlite3_bind_int(stmt, 1, client->user_id);
    sqlite3_bind_int(stmt, 2, new_cid);
    rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE || sqlite3_exec(db, "COMMIT;", NULL, NULL, NULL) != SQLITE_OK) {
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL);
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Khong the hoan tat tao mon hoc");
        return;
    }

    snprintf(resp, resp_size, "OK|CREATE_COURSE|%d", new_cid);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "CREATE_COURSE", "OK", "cid=%d", new_cid);
}

void manager_handle_toggle_teacher_course(sqlite3 *db, ClientSession *client, const char *course_id_str, const char *assign_str, char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;

    int course_id = 0;
    if (parse_non_neg_int(course_id_str, &course_id) != 0 || course_id <= 0) {
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Ma mon hoc khong hop le");
        return;
    }
    if (!assign_str || (strcmp(assign_str, "0") != 0 && strcmp(assign_str, "1") != 0)) {
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Trang thai phan cong phai la 0 hoac 1");
        return;
    }

    /* Kiểm tra môn học có tồn tại trong bảng courses */
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, "SELECT 1 FROM courses WHERE course_id=? LIMIT 1;", -1, &stmt, NULL) != SQLITE_OK) {
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi kiem tra mon hoc");
        return;
    }
    sqlite3_bind_int(stmt, 1, course_id);
    int exists = (sqlite3_step(stmt) == SQLITE_ROW);
    sqlite3_finalize(stmt);
    if (!exists) {
        snprintf(resp, resp_size, "ERR|COURSE_NOT_FOUND|Khong tim thay mon hoc");
        return;
    }

    const char *sql = (assign_str[0] == '1')
        ? "INSERT OR IGNORE INTO teacher_courses (teacher_id, course_id) VALUES (?, ?);"
        : "DELETE FROM teacher_courses WHERE teacher_id=? AND course_id=?;";
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi cap nhat mon phu trach");
        return;
    }
    sqlite3_bind_int(stmt, 1, client->user_id);
    sqlite3_bind_int(stmt, 2, course_id);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE) {
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Khong the cap nhat mon phu trach");
        return;
    }

    snprintf(resp, resp_size, "OK|TOGGLE_TEACHER_COURSE|%d|%s", course_id, assign_str);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "TOGGLE_TEACHER_COURSE", "OK", "cid=%d assign=%s", course_id, assign_str);
}

void manager_handle_create_chapter(sqlite3 *db, ClientSession *client, const char *course_id_str, const char *title, char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;

    int course_id = 0;
    if (parse_non_neg_int(course_id_str, &course_id) != 0 || course_id <= 0) {
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Ma mon hoc khong hop le");
        return;
    }
    if (!title || strlen(title) < 2 || strlen(title) > 120 || has_forbidden_chars(title)) {
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Ten chuong phai tu 2 den 120 ky tu va khong chua ky tu cam");
        return;
    }

    /* Chỉ giảng viên đang phụ trách môn mới được thêm chương vào môn đó */
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, "SELECT 1 FROM teacher_courses WHERE course_id=? AND teacher_id=? LIMIT 1;", -1, &stmt, NULL) != SQLITE_OK) {
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi kiem tra quyen mon hoc");
        return;
    }
    sqlite3_bind_int(stmt, 1, course_id);
    sqlite3_bind_int(stmt, 2, client->user_id);
    int owns = (sqlite3_step(stmt) == SQLITE_ROW);
    sqlite3_finalize(stmt);
    if (!owns) {
        snprintf(resp, resp_size, "ERR|FORBIDDEN|Ban chua nhan phu trach mon hoc nay");
        return;
    }

    if (sqlite3_prepare_v2(db, "INSERT INTO chapters (course_id, title) VALUES (?, ?);", -1, &stmt, NULL) != SQLITE_OK) {
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi tao chuong moi");
        return;
    }
    sqlite3_bind_int(stmt, 1, course_id);
    sqlite3_bind_text(stmt, 2, title, -1, SQLITE_TRANSIENT);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE) {
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Khong the tao chuong moi");
        return;
    }

    int new_chid = (int)sqlite3_last_insert_rowid(db);
    snprintf(resp, resp_size, "OK|CREATE_CHAPTER|%d", new_chid);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "CREATE_CHAPTER", "OK", "cid=%d chid=%d", course_id, new_chid);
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
    const char *q_sql = "SELECT q.chapter_id, q.question_type, q.difficulty, q.content, coalesce(q.image_name,'') FROM questions q JOIN chapters ch ON ch.chapter_id=q.chapter_id JOIN teacher_courses tc ON tc.course_id=ch.course_id WHERE q.question_id=? AND tc.teacher_id=? LIMIT 1;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, q_sql, -1, &stmt, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi truy van chi tiet"); return; }
    sqlite3_bind_int(stmt, 1, qid);
    sqlite3_bind_int(stmt, 2, client->user_id);
    if (sqlite3_step(stmt) != SQLITE_ROW) { sqlite3_finalize(stmt); snprintf(resp, resp_size, "ERR|QUESTION_NOT_FOUND|Khong tim thay cau hoi"); return; }

    int chapter_id = sqlite3_column_int(stmt, 0);
    char q_type[32] = {0}, diff[32] = {0}, content[2048] = {0}, image_name[256] = {0};
    if (sqlite3_column_text(stmt, 1)) strncpy(q_type, (const char *)sqlite3_column_text(stmt, 1), sizeof(q_type) - 1);
    if (sqlite3_column_text(stmt, 2)) strncpy(diff, (const char *)sqlite3_column_text(stmt, 2), sizeof(diff) - 1);
    sanitize_wire_text((const char *)sqlite3_column_text(stmt, 3), content, sizeof(content));
    sanitize_wire_text((const char *)sqlite3_column_text(stmt, 4), image_name, sizeof(image_name));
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
    snprintf(resp + offset, resp_size - offset, "|%s", image_name);
}

void manager_handle_create_question(sqlite3 *db, ClientSession *client, const char *chapter_id_str, const char *q_type, const char *difficulty, const char *content, const char *answers_payload, const char *image_name, char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra toàn bộ đầu vào & quyền chương học trước khi mở Transaction */
    int chapter_id = 0;
    ParsedOption opts[MAX_QUESTION_OPTIONS];
    int n_opts = validate_and_prepare_question(db, client->user_id, chapter_id_str, q_type, difficulty, content, answers_payload, &chapter_id, opts, resp, resp_size);
    if (n_opts <= 0) return;

    /* Bước 2: Dùng Transaction để bảo đảm lưu trọn vẹn cả bảng questions lẫn bảng đáp án (hoặc rollback hết) */
    if (sqlite3_exec(db, "BEGIN IMMEDIATE;", NULL, NULL, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi mo transaction"); return; }
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, "INSERT INTO questions (chapter_id, created_by, content, question_type, difficulty, image_name) VALUES (?, ?, ?, ?, ?, NULLIF(?, ''));", -1, &stmt, NULL) != SQLITE_OK) {
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL); snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi luu cau hoi"); return;
    }
    sqlite3_bind_int(stmt, 1, chapter_id);
    sqlite3_bind_int(stmt, 2, client->user_id);
    sqlite3_bind_text(stmt, 3, content, -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(stmt, 4, q_type, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 5, difficulty, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 6, image_name ? image_name : "", -1, SQLITE_TRANSIENT);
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

void manager_handle_update_question(sqlite3 *db, ClientSession *client, const char *question_id_str, const char *chapter_id_str, const char *q_type, const char *difficulty, const char *content, const char *answers_payload, const char *image_name, char *resp, size_t resp_size) {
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
    if (sqlite3_prepare_v2(db, "UPDATE questions SET chapter_id=?, content=?, question_type=?, difficulty=?, image_name=NULLIF(?, '') WHERE question_id=? AND created_by=?;", -1, &stmt, NULL) != SQLITE_OK) {
        sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL); snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi cap nhat cau hoi"); return;
    }
    sqlite3_bind_int(stmt, 1, chapter_id);
    sqlite3_bind_text(stmt, 2, content, -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(stmt, 3, q_type, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 4, difficulty, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 5, image_name ? image_name : "", -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(stmt, 6, qid);
    sqlite3_bind_int(stmt, 7, client->user_id);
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

/* ============================================================================
 * PHẦN 3: QUẢN LÝ ĐỀ THI & MỞ CA THI (EXAMS & SESSIONS)
 * ============================================================================ */

/** @brief Hàm dùng chung kiểm tra 1 bản ghi có tồn tại gắn với teacher_id qua câu SQL 2 tham số int. */
static int check_teacher_pair(sqlite3 *db, const char *sql, int target_id, int teacher_id) {
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) return -1;
    sqlite3_bind_int(stmt, 1, target_id);
    sqlite3_bind_int(stmt, 2, teacher_id);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    return (rc == SQLITE_ROW) ? 1 : ((rc == SQLITE_DONE) ? 0 : -1);
}

/** @brief Kiểm tra định dạng thời gian chuẩn SQLite "YYYY-MM-DD HH:MM:SS" (đủ 19 ký tự, đúng giới hạn lịch). */
static int is_valid_timestamp(const char *s) {
    if (!s || strlen(s) != 19) return 0;
    for (int i = 0; i < 19; i++) {
        if (i == 4 || i == 7) { if (s[i] != '-') return 0; }
        else if (i == 10) { if (s[i] != ' ') return 0; }
        else if (i == 13 || i == 16) { if (s[i] != ':') return 0; }
        else if (!isdigit((unsigned char)s[i])) return 0;
    }
    int mo = atoi(s + 5), da = atoi(s + 8), hh = atoi(s + 11), mi = atoi(s + 14), ss = atoi(s + 17);
    return mo >= 1 && mo <= 12 && da >= 1 && da <= 31 && hh >= 0 && hh <= 23 && mi >= 0 && mi <= 59 && ss >= 0 && ss <= 59;
}

/** @brief Kiểm tra và chuẩn hóa chuỗi danh sách chapter_id phân cách bởi dấu ',' thuộc course_id.
 *         Trả về 0 nếu hợp lệ (clean_out chứa chuỗi gọn như "1,2" hoặc ""), -1 nếu có ID sai môn/sai định dạng. */
static int validate_chapter_ids(sqlite3 *db, int course_id, const char *raw_ids, char *clean_out, size_t out_size) {
    if (!clean_out || out_size == 0) return -1;
    clean_out[0] = '\0';
    if (!raw_ids || *raw_ids == '\0' || strcmp(raw_ids, "all") == 0) return 0;

    char buf[512];
    strncpy(buf, raw_ids, sizeof(buf) - 1);
    buf[sizeof(buf) - 1] = '\0';

    int seen[64];
    int n_seen = 0;
    size_t offset = 0;
    char *items[64];
    int n_items = split_inplace(buf, ',', items, 64);

    for (int i = 0; i < n_items; i++) {
        int ch_id = 0;
        if (parse_non_neg_int(items[i], &ch_id) != 0 || ch_id <= 0) return -1;

        /* Bỏ qua nếu ID bị lặp trong danh sách */
        int dup = 0;
        for (int j = 0; j < n_seen; j++) {
            if (seen[j] == ch_id) { dup = 1; break; }
        }
        if (dup) continue;

        /* Đảm bảo chương này thực sự thuộc môn học đang tạo đề */
        sqlite3_stmt *stmt = NULL;
        if (sqlite3_prepare_v2(db, "SELECT 1 FROM chapters WHERE chapter_id=? AND course_id=? LIMIT 1;", -1, &stmt, NULL) != SQLITE_OK) return -1;
        sqlite3_bind_int(stmt, 1, ch_id);
        sqlite3_bind_int(stmt, 2, course_id);
        int ok = (sqlite3_step(stmt) == SQLITE_ROW);
        sqlite3_finalize(stmt);
        if (!ok) return -1;

        if (n_seen < 64) seen[n_seen++] = ch_id;
        int w = snprintf(clean_out + offset, out_size - offset, "%s%d", offset == 0 ? "" : ",", ch_id);
        if (w < 0 || (size_t)w >= out_size - offset) return -1;
        offset += (size_t)w;
    }
    return 0;
}

/** @brief Đếm số câu hỏi trong ngân hàng theo môn học, phạm vi chương (rỗng = cả môn) và độ khó (rỗng = mọi mức). */
static int count_scoped_questions(sqlite3 *db, int course_id, const char *chapter_ids, const char *difficulty) {
    const char *ch_filter = (chapter_ids && *chapter_ids) ? chapter_ids : "";
    const char *diff_filter = (difficulty && *difficulty) ? difficulty : "";
    const char *sql =
        "SELECT COUNT(*) FROM questions q JOIN chapters ch ON ch.chapter_id=q.chapter_id "
        "WHERE ch.course_id=?1 AND (?2='' OR instr(','||?2||',', ','||ch.chapter_id||',')>0) "
        "AND (?3='' OR q.difficulty=?3);";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) return -1;
    sqlite3_bind_int(stmt, 1, course_id);
    sqlite3_bind_text(stmt, 2, ch_filter, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 3, diff_filter, -1, SQLITE_STATIC);
    int cnt = (sqlite3_step(stmt) == SQLITE_ROW) ? sqlite3_column_int(stmt, 0) : -1;
    sqlite3_finalize(stmt);
    return cnt;
}

void manager_handle_list_exams(sqlite3 *db, ClientSession *client, const char *course_id_str, char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra mã môn học lọc (0 = lấy tất cả môn GV phụ trách) */
    int course_id = 0;
    if (parse_non_neg_int(course_id_str, &course_id) != 0) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Ma mon hoc khong hop le"); return; }

    /* Bước 2: Truy vấn đề thi kèm số câu phù hợp phạm vi và các trường cấu hình (tương thích ngược ở 8 cột đầu) */
    const char *sql =
        "SELECT e.exam_id, e.course_id, c.course_name, e.title, e.duration_minute, e.question_count, e.status, "
        "(SELECT COUNT(*) FROM questions q JOIN chapters ch ON ch.chapter_id=q.chapter_id "
        " WHERE ch.course_id=e.course_id AND (e.chapter_ids='' OR instr(','||e.chapter_ids||',', ','||ch.chapter_id||',')>0)), "
        "e.mode, e.chapter_ids, e.easy_count, e.medium_count, e.hard_count, e.very_hard_count, e.balance_chapters, "
        "coalesce((SELECT group_concat(ch.title, ', ') FROM chapters ch WHERE ch.course_id=e.course_id AND e.chapter_ids!='' AND instr(','||e.chapter_ids||',', ','||ch.chapter_id||',')>0), '') "
        "FROM exams e JOIN courses c ON c.course_id=e.course_id JOIN teacher_courses tc ON tc.course_id=c.course_id "
        "WHERE tc.teacher_id=? AND (?=0 OR e.course_id=?) ORDER BY e.exam_id DESC;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi tai danh sach de thi"); return; }
    sqlite3_bind_int(stmt, 1, client->user_id); sqlite3_bind_int(stmt, 2, course_id); sqlite3_bind_int(stmt, 3, course_id);

    /* Bước 3: Đóng gói danh sách về client theo định dạng '~' và ';' */
    size_t offset = (size_t)snprintf(resp, resp_size, "OK|EXAMS|");
    int first = 1, count = 0;
    while (sqlite3_step(stmt) == SQLITE_ROW) {
        char cname[128], title[256], ch_ids[256], ch_names[512];
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 2), cname, sizeof(cname));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 3), title, sizeof(title));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 9), ch_ids, sizeof(ch_ids));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 15), ch_names, sizeof(ch_names));
        const char *st = (const char *)sqlite3_column_text(stmt, 6);
        const char *mode = (const char *)sqlite3_column_text(stmt, 8);
        int w = snprintf(resp + offset, resp_size - offset,
                         "%s%d~%d~%s~%s~%d~%d~%s~%d~%s~%s~%d~%d~%d~%d~%d~%s",
                         first ? "" : ";",
                         sqlite3_column_int(stmt, 0), sqlite3_column_int(stmt, 1), cname, title,
                         sqlite3_column_int(stmt, 4), sqlite3_column_int(stmt, 5), st ? st : "draft",
                         sqlite3_column_int(stmt, 7), mode ? mode : "official", ch_ids,
                         sqlite3_column_int(stmt, 10), sqlite3_column_int(stmt, 11),
                         sqlite3_column_int(stmt, 12), sqlite3_column_int(stmt, 13),
                         sqlite3_column_int(stmt, 14), ch_names);
        if (w < 0 || (size_t)w >= resp_size - offset) break;
        offset += (size_t)w; first = 0; count++;
    }
    sqlite3_finalize(stmt);
    loggerWrite(LOG_INFO, "EXAM", client->fd, client->user_id, "LIST_EXAMS", "OK", "rows=%d", count);
}

void manager_handle_create_exam_ex(sqlite3 *db, ClientSession *client, const char *course_id_str, const char *title,
                                   const char *duration_str, const char *q_count_str, const char *status,
                                   const char *mode, const char *chapter_ids_str,
                                   const char *easy_str, const char *medium_str, const char *hard_str,
                                   const char *very_hard_str, const char *balance_str,
                                   char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra chế độ đề thi (official: thi thật, practice: luyện tập bỏ thời lượng) */
    const char *exam_mode = (mode && *mode) ? mode : "official";
    if (strcmp(exam_mode, "official") != 0 && strcmp(exam_mode, "practice") != 0) {
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Che do de thi phai la official hoac practice"); return;
    }

    int course_id = 0, duration = 0, q_count = 0;
    if (parse_non_neg_int(course_id_str, &course_id) != 0 || course_id <= 0 ||
        parse_non_neg_int(duration_str, &duration) != 0 ||
        parse_non_neg_int(q_count_str, &q_count) != 0 || q_count <= 0) {
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Mon hoc va so cau hoi phai hop le"); return;
    }
    if (strcmp(exam_mode, "official") == 0 && duration <= 0) {
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS|De thi that bat buoc thoi luong lon hon 0 phut"); return;
    }
    if (strcmp(exam_mode, "practice") == 0) {
        duration = 0; /* Đề luyện tập không áp dụng thời lượng */
    }
    if (!title || !*title || has_forbidden_chars(title)) {
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Tieu de de thi khong hop le"); return;
    }
    if (!status || (strcmp(status, "draft") != 0 && strcmp(status, "published") != 0)) {
        snprintf(resp, resp_size, "ERR|INVALID_STATUS|Trang thai de thi chi chap nhan draft hoac published"); return;
    }

    int easy = 0, medium = 0, hard = 0, very_hard = 0, balance = 0;
    if (parse_non_neg_int(easy_str && *easy_str ? easy_str : "0", &easy) != 0 ||
        parse_non_neg_int(medium_str && *medium_str ? medium_str : "0", &medium) != 0 ||
        parse_non_neg_int(hard_str && *hard_str ? hard_str : "0", &hard) != 0 ||
        parse_non_neg_int(very_hard_str && *very_hard_str ? very_hard_str : "0", &very_hard) != 0 ||
        parse_non_neg_int(balance_str && *balance_str ? balance_str : "0", &balance) != 0 ||
        (balance != 0 && balance != 1)) {
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Cau hinh phan bo cau hoi khong hop le"); return;
    }
    if (easy + medium + hard + very_hard > q_count) {
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Tong so cau theo do kho (%d) vuot qua tong so cau cua de (%d)",
                 easy + medium + hard + very_hard, q_count);
        return;
    }

    /* Bước 2: Xác minh quyền phụ trách môn học và tính hợp lệ của các chương được chọn */
    int own = check_teacher_pair(db, "SELECT 1 FROM teacher_courses WHERE course_id=? AND teacher_id=? LIMIT 1;", course_id, client->user_id);
    if (own < 0) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi kiem tra quyen mon hoc"); return; }
    if (own == 0) { snprintf(resp, resp_size, "ERR|FORBIDDEN|Ban khong duoc phan cong mon hoc nay"); return; }

    char clean_chapters[512] = {0};
    if (validate_chapter_ids(db, course_id, chapter_ids_str, clean_chapters, sizeof(clean_chapters)) != 0) {
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Danh sach chuong duoc chon khong thuoc mon hoc nay"); return;
    }

    /* Bước 3: Nếu xuất bản ngay -> kiểm tra tổng câu hỏi và từng mức độ khó trong phạm vi đã chọn */
    if (strcmp(status, "published") == 0) {
        int avail = count_scoped_questions(db, course_id, clean_chapters, "");
        if (avail < 0) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi dem cau hoi ngan hang"); return; }
        if (avail < q_count) {
            snprintf(resp, resp_size, "ERR|INSUFFICIENT_QUESTIONS|Pham vi da chon moi co %d cau hoi (de can %d cau)", avail, q_count);
            return;
        }
        const char *diff_keys[4] = {"easy", "medium", "hard", "very_hard"};
        const char *diff_names[4] = {"De", "Trung binh", "Kho", "Cuc kho"};
        int diff_req[4] = {easy, medium, hard, very_hard};
        for (int i = 0; i < 4; i++) {
            if (diff_req[i] <= 0) continue;
            int d_avail = count_scoped_questions(db, course_id, clean_chapters, diff_keys[i]);
            if (d_avail < 0) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi dem cau hoi theo do kho"); return; }
            if (d_avail < diff_req[i]) {
                snprintf(resp, resp_size, "ERR|INSUFFICIENT_QUESTIONS|Muc %s chi co %d cau (yeu cau %d cau)", diff_names[i], d_avail, diff_req[i]);
                return;
            }
        }
    }

    /* Bước 4: Lưu đề thi mới vào bảng exams */
    const char *sql =
        "INSERT INTO exams (course_id, created_by, title, duration_minute, question_count, status, "
        "mode, chapter_ids, easy_count, medium_count, hard_count, very_hard_count, balance_chapters) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi tao de thi"); return; }
    sqlite3_bind_int(stmt, 1, course_id); sqlite3_bind_int(stmt, 2, client->user_id);
    sqlite3_bind_text(stmt, 3, title, -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(stmt, 4, duration); sqlite3_bind_int(stmt, 5, q_count);
    sqlite3_bind_text(stmt, 6, status, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 7, exam_mode, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 8, clean_chapters, -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(stmt, 9, easy); sqlite3_bind_int(stmt, 10, medium);
    sqlite3_bind_int(stmt, 11, hard); sqlite3_bind_int(stmt, 12, very_hard);
    sqlite3_bind_int(stmt, 13, balance);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Khong the luu de thi moi"); return; }

    long long exam_id = (long long)sqlite3_last_insert_rowid(db);
    snprintf(resp, resp_size, "OK|CREATE_EXAM|%lld", exam_id);
    loggerWrite(LOG_INFO, "EXAM", client->fd, client->user_id, "CREATE_EXAM", "OK", "eid=%lld mode=%s", exam_id, exam_mode);
}

void manager_handle_create_exam(sqlite3 *db, ClientSession *client, const char *course_id_str, const char *title, const char *duration_str, const char *q_count_str, const char *status, char *resp, size_t resp_size) {
    /* Giữ nguyên hàm cũ (5 tham số) cho tương thích ngược với giao thức/test trước đây */
    manager_handle_create_exam_ex(db, client, course_id_str, title, duration_str, q_count_str, status,
                                  "official", "", "0", "0", "0", "0", "0", resp, resp_size);
}

void manager_handle_list_sessions(sqlite3 *db, ClientSession *client, const char *room_id_str, char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra room_id lọc (0 = lấy mọi phòng GV quản lý) */
    int room_id = 0;
    if (parse_non_neg_int(room_id_str, &room_id) != 0) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Ma phong thi khong hop le"); return; }

    /* Bước 2: Join sessions -> exam_rooms -> exams -> courses, lọc theo exam_rooms.managed_by */
    const char *sql =
        "SELECT s.session_id, r.room_id, r.room_code, r.room_name, e.exam_id, e.title, c.course_name, "
        "s.session_name, s.start_time, s.end_time, s.status, r.type "
        "FROM sessions s JOIN exam_rooms r ON r.room_id=s.room_id JOIN exams e ON e.exam_id=s.exam_id JOIN courses c ON c.course_id=e.course_id "
        "WHERE r.managed_by=? AND (?=0 OR r.room_id=?) ORDER BY s.session_id DESC;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi tai danh sach ca thi"); return; }
    sqlite3_bind_int(stmt, 1, client->user_id); sqlite3_bind_int(stmt, 2, room_id); sqlite3_bind_int(stmt, 3, room_id);

    /* Bước 3: Ghi thông tin từng ca thi về client (nối thêm room_type ở cuối cho UI phân biệt practice/official) */
    size_t offset = (size_t)snprintf(resp, resp_size, "OK|SESSIONS|");
    int first = 1, count = 0;
    while (sqlite3_step(stmt) == SQLITE_ROW) {
        char rcode[64], rname[128], etitle[256], cname[128], sname[256];
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 2), rcode, sizeof(rcode));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 3), rname, sizeof(rname));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 5), etitle, sizeof(etitle));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 6), cname, sizeof(cname));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 7), sname, sizeof(sname));
        const char *st = (const char *)sqlite3_column_text(stmt, 8), *en = (const char *)sqlite3_column_text(stmt, 9);
        const char *status = (const char *)sqlite3_column_text(stmt, 10), *rtype = (const char *)sqlite3_column_text(stmt, 11);
        int w = snprintf(resp + offset, resp_size - offset, "%s%d~%d~%s~%s~%d~%s~%s~%s~%s~%s~%s~%s", first ? "" : ";",
                         sqlite3_column_int(stmt, 0), sqlite3_column_int(stmt, 1), rcode, rname,
                         sqlite3_column_int(stmt, 4), etitle, cname, sname,
                         st ? st : "", en ? en : "", status ? status : "", rtype ? rtype : "official");
        if (w < 0 || (size_t)w >= resp_size - offset) break;
        offset += (size_t)w; first = 0; count++;
    }
    sqlite3_finalize(stmt);
    loggerWrite(LOG_INFO, "SESSION", client->fd, client->user_id, "LIST_MY_SESSIONS", "OK", "rows=%d", count);
}

void manager_handle_create_session(sqlite3 *db, ClientSession *client, const char *room_id_str, const char *exam_id_str, const char *session_name, const char *start_time, const char *end_time, char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra room_id, exam_id và tên ca thi */
    int room_id = 0, exam_id = 0;
    if (parse_non_neg_int(room_id_str, &room_id) != 0 || room_id <= 0 || parse_non_neg_int(exam_id_str, &exam_id) != 0 || exam_id <= 0) {
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Ma phong va ma de thi phai la so duong"); return;
    }
    if (!session_name || !*session_name || has_forbidden_chars(session_name)) {
        snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Ten ca thi khong hop le"); return;
    }

    /* Bước 2: Đọc quyền quản lý phòng và loại phòng (official hay practice) */
    sqlite3_stmt *stmt = NULL;
    const char *r_sql = "SELECT managed_by, type FROM exam_rooms WHERE room_id=? LIMIT 1;";
    if (sqlite3_prepare_v2(db, r_sql, -1, &stmt, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi kiem tra phong thi"); return; }
    sqlite3_bind_int(stmt, 1, room_id);
    int rc = sqlite3_step(stmt);
    int owner_id = -1;
    char room_type[16] = {0};
    if (rc == SQLITE_ROW) {
        owner_id = sqlite3_column_int(stmt, 0);
        if (sqlite3_column_text(stmt, 1)) strncpy(room_type, (const char *)sqlite3_column_text(stmt, 1), sizeof(room_type) - 1);
    }
    sqlite3_finalize(stmt);
    if (rc == SQLITE_DONE) { snprintf(resp, resp_size, "ERR|FORBIDDEN|Ban khong quan ly phong thi nay"); return; }
    if (rc != SQLITE_ROW) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi truy van phong thi"); return; }
    if (owner_id != client->user_id) { snprintf(resp, resp_size, "ERR|FORBIDDEN|Ban khong quan ly phong thi nay"); return; }

    /* Nếu là phòng Thi thật -> bắt buộc có khung giờ mở/đóng hợp lệ. Phòng Luyện tập -> bỏ qua lịch */
    int is_practice = (strcmp(room_type, "practice") == 0);
    const char *save_start = "";
    const char *save_end = "";
    if (!is_practice) {
        if (!is_valid_timestamp(start_time) || !is_valid_timestamp(end_time) || strcmp(start_time, end_time) >= 0) {
            snprintf(resp, resp_size, "ERR|INVALID_TIME_RANGE|Thoi gian phai theo dinh dang YYYY-MM-DD HH:MM:SS va bat dau truoc ket thuc"); return;
        }
        save_start = start_time;
        save_end = end_time;
    }

    /* Bước 3: Kiểm tra đề thi thuộc môn GV phụ trách, trạng thái published và đúng chế độ với phòng */
    const char *e_sql = "SELECT e.status, e.mode FROM exams e JOIN teacher_courses tc ON tc.course_id=e.course_id WHERE e.exam_id=? AND tc.teacher_id=? LIMIT 1;";
    if (sqlite3_prepare_v2(db, e_sql, -1, &stmt, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi kiem tra de thi"); return; }
    sqlite3_bind_int(stmt, 1, exam_id); sqlite3_bind_int(stmt, 2, client->user_id);
    rc = sqlite3_step(stmt);
    char ex_status[32] = {0}, ex_mode[32] = {0};
    if (rc == SQLITE_ROW) {
        if (sqlite3_column_text(stmt, 0)) strncpy(ex_status, (const char *)sqlite3_column_text(stmt, 0), sizeof(ex_status) - 1);
        if (sqlite3_column_text(stmt, 1)) strncpy(ex_mode, (const char *)sqlite3_column_text(stmt, 1), sizeof(ex_mode) - 1);
    }
    sqlite3_finalize(stmt);
    if (rc == SQLITE_DONE) { snprintf(resp, resp_size, "ERR|EXAM_NOT_FOUND|De thi khong ton tai hoac khong thuoc mon ban phu trach"); return; }
    if (rc != SQLITE_ROW) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi truy van de thi"); return; }
    if (strcmp(ex_status, "published") != 0) { snprintf(resp, resp_size, "ERR|EXAM_NOT_PUBLISHED|Chi co the gan de thi o trang thai published vao ca thi"); return; }
    if (strcmp(ex_mode, room_type) != 0) {
        snprintf(resp, resp_size, is_practice
                 ? "ERR|MODE_MISMATCH|Phong luyen tap chi nhan de thi che do luyen tap"
                 : "ERR|MODE_MISMATCH|Phong thi that chi nhan de thi che do thi that");
        return;
    }

    /* Bước 4: Tạo ca thi mới ở trạng thái scheduled (chờ GV bấm Mở thi -> running) */
    const char *ins = "INSERT INTO sessions (room_id, exam_id, session_name, start_time, end_time, status) VALUES (?, ?, ?, ?, ?, 'scheduled');";
    if (sqlite3_prepare_v2(db, ins, -1, &stmt, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi tao ca thi"); return; }
    sqlite3_bind_int(stmt, 1, room_id); sqlite3_bind_int(stmt, 2, exam_id);
    sqlite3_bind_text(stmt, 3, session_name, -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(stmt, 4, save_start, -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(stmt, 5, save_end, -1, SQLITE_TRANSIENT);
    rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Khong the tao ca thi"); return; }

    long long sid = (long long)sqlite3_last_insert_rowid(db);
    snprintf(resp, resp_size, "OK|CREATE_SESSION|%lld", sid);
    loggerWrite(LOG_INFO, "SESSION", client->fd, client->user_id, "CREATE_SESSION", "OK", "sid=%lld room=%d type=%s", sid, room_id, room_type);
}

void manager_handle_update_session_status(sqlite3 *db, ClientSession *client, const char *session_id_str, const char *new_status, char *resp, size_t resp_size) {
    if (!resp || resp_size == 0 || !require_approved_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra session_id và trạng thái đích hợp lệ */
    int sid = 0;
    if (parse_non_neg_int(session_id_str, &sid) != 0 || sid <= 0) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS|Ma ca thi khong hop le"); return; }
    if (!new_status || (strcmp(new_status, "running") != 0 && strcmp(new_status, "completed") != 0 && strcmp(new_status, "cancelled") != 0)) {
        snprintf(resp, resp_size, "ERR|INVALID_STATUS|Trang thai dich phai la running, completed hoac cancelled"); return;
    }

    /* Bước 2: Đọc trạng thái hiện tại + chủ sở hữu phòng thi */
    const char *q_sql = "SELECT s.status, r.managed_by FROM sessions s JOIN exam_rooms r ON r.room_id=s.room_id WHERE s.session_id=? LIMIT 1;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, q_sql, -1, &stmt, NULL) != SQLITE_OK) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi truy van ca thi"); return; }
    sqlite3_bind_int(stmt, 1, sid);
    int rc = sqlite3_step(stmt);
    char cur_status[32] = {0};
    int owner_id = -1;
    if (rc == SQLITE_ROW) {
        if (sqlite3_column_text(stmt, 0)) strncpy(cur_status, (const char *)sqlite3_column_text(stmt, 0), sizeof(cur_status) - 1);
        owner_id = sqlite3_column_int(stmt, 1);
    }
    sqlite3_finalize(stmt);
    if (rc == SQLITE_DONE) { snprintf(resp, resp_size, "ERR|SESSION_NOT_FOUND|Khong tim thay ca thi"); return; }
    if (rc != SQLITE_ROW) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi doc trang thai ca thi"); return; }
    if (owner_id != client->user_id) { snprintf(resp, resp_size, "ERR|FORBIDDEN|Chi giang vien quan ly phong moi duoc doi trang thai ca thi"); return; }

    /* Bước 3: Kiểm tra chuyển trạng thái hợp lệ (scheduled -> running/cancelled; running -> completed/cancelled) */
    int allow = (!strcmp(cur_status, "scheduled") && (!strcmp(new_status, "running") || !strcmp(new_status, "cancelled"))) ||
                (!strcmp(cur_status, "running") && (!strcmp(new_status, "completed") || !strcmp(new_status, "cancelled")));
    if (!allow) { snprintf(resp, resp_size, "ERR|INVALID_TRANSITION|Khong the chuyen trang thai ca thi tu %s sang %s", cur_status, new_status); return; }

    /* Bước 4: Cập nhật trạng thái mới trong DB */
    if (sqlite3_prepare_v2(db, "UPDATE sessions SET status=? WHERE session_id=?;", -1, &stmt, NULL) != SQLITE_OK) {
        snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Loi cap nhat ca thi"); return;
    }
    sqlite3_bind_text(stmt, 1, new_status, -1, SQLITE_STATIC); sqlite3_bind_int(stmt, 2, sid);
    rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE) { snprintf(resp, resp_size, "ERR|DATABASE_ERROR|Khong the cap nhat trang thai ca thi"); return; }

    snprintf(resp, resp_size, "OK|UPDATE_SESSION_STATUS|%d|%s", sid, new_status);
    loggerWrite(LOG_INFO, "SESSION", client->fd, client->user_id, "UPDATE_SESSION_STATUS", "OK", "sid=%d %s->%s", sid, cur_status, new_status);
}
