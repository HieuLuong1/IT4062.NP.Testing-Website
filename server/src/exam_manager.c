/**
 * =============================================================================
 * File: server/src/exam_manager.c
 * Mục đích: Xử lý toàn bộ nghiệp vụ phía Giảng viên cho hệ thống SOICTest:
 *   - Phần 1: Hàm tiện ích dùng chung (ghi lỗi, kiểm tra DB, xử lý chuỗi, kiểm quyền)
 *   - Phần 2: Phụ trợ câu hỏi (tách chuỗi đáp án, kiểm tra hợp lệ, lưu/xóa đáp án)
 *   - Phần 3: Quản lý Môn học và Chương học
 *   - Phần 4: Quản lý Ngân hàng câu hỏi (lọc, xem chi tiết, thêm, sửa, xóa)
 *   - Phần 5: Quản lý Đề thi và Mở / Điều khiển Ca thi (kíp thi)
 *
 * Ngữ cảnh kiến trúc:
 *   - Client PyQt6 gửi lệnh TCP dạng chuỗi phân cách bằng dấu '|'.
 *   - protocol.c tách lệnh và gọi vào các hàm manager_handle_* trong file này.
 *   - Kết quả ghi vào chuỗi resp: "OK|..." nếu thành công, "ERR|<MÃ>|<mô_tả>" nếu lỗi.
 *   - Luồng chung (fail-fast — sai bước nào chặn ngay bước đó):
 *       (1) guard_teacher() kiểm tra phiên đăng nhập & quyền Giảng viên đã duyệt
 *       (2) Kiểm tra định dạng tham số & chặn ký tự phân cách cấm ('|', ';', '~')
 *       (3) Kiểm tra quyền sở hữu môn học / tác giả câu hỏi / chủ phòng thi
 *       (4) Thực thi SQLite bằng Prepared Statement (chống SQL Injection);
 *           dùng Transaction (BEGIN IMMEDIATE / COMMIT / ROLLBACK) khi ghi nhiều bảng.
 * =============================================================================
 */
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include "exam_manager.h"
#include "logger.h"

#define MAX_QUESTION_OPTIONS 10   /* Số phương án tối đa cho 1 câu hỏi */
#define MAX_OPT_LEN          512  /* Độ dài tối đa (byte) của 1 phương án trả lời */
#define MAX_CHAPTER_IDS      64   /* Số chương tối đa khi chọn phạm vi cho 1 đề thi */

/* Cấu trúc tạm lưu 1 phương án sau khi tách từ chuỗi client gửi lên (chưa ghi DB) */
typedef struct {
    int is_correct;          /* 1: đáp án đúng, 0: phương án nhiễu */
    char text[MAX_OPT_LEN];  /* Nội dung phương án trắc nghiệm hoặc đáp án điền ngắn */
} ParsedOption;

/* ============================================================================
 * PHẦN 1: TIỆN ÍCH DÙNG CHUNG (LỖI, DB, CHUỖI, KIỂM TRA QUYỀN)
 * ============================================================================ */

/**
 * @brief Ghi phản hồi lỗi theo chuẩn giao thức "ERR|<code_lỗi>|<mô_tả>".
 * @param resp      Bộ đệm chuỗi đầu ra gửi lại protocol.c.
 * @param sz        Dung lượng tối đa của resp (tránh tràn bộ đệm).
 * @param code      Mã lỗi in hoa để Client/Test nhận diện (ví dụ: FORBIDDEN).
 * @param msg       Thông báo lỗi tiếng Việt không dấu để tránh vỡ mã hóa.
 */
static void reply_err(char *resp, size_t sz, const char *code, const char *msg) {
    snprintf(resp, sz, "ERR|%s|%s", code, msg);
}

/**
 * @brief Thực thi câu SQL điều khiển không trả dòng dữ liệu (BEGIN/COMMIT/ROLLBACK).
 * @param db   Kết nối SQLite đang mở.
 * @param sql  Câu lệnh SQL cần chạy.
 * @return int 0 nếu thành công (SQLITE_OK), -1 nếu lỗi.
 */
static int exec_sql(sqlite3 *db, const char *sql) {
    return sqlite3_exec(db, sql, NULL, NULL, NULL) == SQLITE_OK ? 0 : -1;
}

/**
 * @brief Kiểm tra câu SQL nhận 1 tham số int có trả về ít nhất 1 dòng hay không.
 * @param db   Kết nối SQLite đang mở.
 * @param sql  Câu SQL dạng "SELECT 1 FROM ... WHERE col=? LIMIT 1;".
 * @param p1   Giá trị số nguyên gán vào dấu '?' thứ nhất.
 * @return int 1 nếu có dòng khớp, 0 nếu không có, -1 nếu lỗi SQLite.
 */
static int db_exists_1(sqlite3 *db, const char *sql, int p1) {
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) return -1;
    sqlite3_bind_int(stmt, 1, p1);
    int rc = sqlite3_step(stmt); /* SQLITE_ROW: có dòng; SQLITE_DONE: chạy xong nhưng không có dòng */
    sqlite3_finalize(stmt);      /* Luôn giải phóng stmt để tránh rò rỉ bộ nhớ */
    return rc == SQLITE_ROW ? 1 : (rc == SQLITE_DONE ? 0 : -1);
}

/**
 * @brief Kiểm tra câu SQL nhận 2 tham số int có trả về ít nhất 1 dòng hay không.
 * @param db   Kết nối SQLite đang mở.
 * @param sql  Câu SQL dạng "SELECT 1 FROM ... WHERE a=? AND b=? LIMIT 1;".
 * @param p1   Giá trị int gán vào dấu '?' thứ nhất.
 * @param p2   Giá trị int gán vào dấu '?' thứ hai.
 * @return int 1 nếu có dòng khớp, 0 nếu không có, -1 nếu lỗi SQLite.
 */
static int db_exists_2(sqlite3 *db, const char *sql, int p1, int p2) {
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) return -1;
    sqlite3_bind_int(stmt, 1, p1);
    sqlite3_bind_int(stmt, 2, p2);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    return rc == SQLITE_ROW ? 1 : (rc == SQLITE_DONE ? 0 : -1);
}

/**
 * @brief Sao chép an toàn một cột kiểu TEXT từ kết quả SQLite sang mảng char.
 *        Lý do: nếu cột trong DB là NULL thì sqlite3_column_text() trả về NULL,
 *        gọi strncpy trực tiếp vào NULL sẽ làm crash server (Segmentation fault).
 * @param stmt Câu lệnh SQLite đang đứng ở dòng SQLITE_ROW.
 * @param col  Chỉ số cột (bắt đầu từ 0).
 * @param dst  Mảng char đích nhận chuỗi.
 * @param sz   Kích thước mảng dst.
 */
static void copy_col_text(sqlite3_stmt *stmt, int col, char *dst, size_t sz) {
    if (!dst || sz == 0) return;
    const unsigned char *s = sqlite3_column_text(stmt, col);
    if (!s) { dst[0] = '\0'; return; }
    strncpy(dst, (const char *)s, sz - 1);
    dst[sz - 1] = '\0'; /* Đảm bảo chuỗi luôn kết thúc bằng '\0' */
}

/**
 * @brief Chuyển chuỗi toàn chữ số sang số nguyên >= 0.
 *        Dùng kiểm tra từng ký tự thay vì gọi atoi() trực tiếp vì atoi("abc")
 *        âm thầm trả về 0, không phát hiện được dữ liệu sai.
 * @param s    Chuỗi đầu vào.
 * @param out  Con trỏ nhận giá trị số nguyên nếu hợp lệ.
 * @return int 0 nếu hợp lệ, -1 nếu rỗng hoặc chứa ký tự không phải chữ số.
 */
static int parse_non_neg_int(const char *s, int *out) {
    if (!s || !*s) return -1;
    /* Ép kiểu (unsigned char) để tránh lỗi khi gặp byte tiếng Việt UTF-8 (> 127) */
    for (const char *p = s; *p; p++)
        if (!isdigit((unsigned char)*p)) return -1;
    *out = atoi(s);
    return 0;
}

/**
 * @brief Giống parse_non_neg_int() nhưng coi chuỗi rỗng hoặc NULL là 0.
 *        Dùng cho các tham số tùy chọn khi tạo đề (số câu dễ/trung bình/khó...).
 * @param s    Chuỗi đầu vào (có thể NULL hoặc "").
 * @param out  Con trỏ nhận số nguyên >= 0.
 * @return int 0 nếu hợp lệ, -1 nếu chứa ký tự lạ.
 */
static int parse_opt_int(const char *s, int *out) {
    if (!s || !*s) { *out = 0; return 0; }
    return parse_non_neg_int(s, out);
}

/**
 * @brief Kiểm tra chuỗi client gửi lên có chứa ký tự cấm hay không.
 *        Vì giao thức dùng '|', ';', '~' để tách cột/dòng và '\n' để hết bản tin,
 *        nếu dữ liệu nhập chứa chúng thì cấu trúc gói tin TCP sẽ bị phá vỡ.
 * @param s    Chuỗi cần kiểm tra.
 * @return int 1 nếu có ký tự cấm hoặc s == NULL; 0 nếu chuỗi sạch.
 */
static int has_forbidden_chars(const char *s) {
    if (!s) return 1;
    for (const char *p = s; *p; p++) {
        unsigned char c = (unsigned char)*p;
        /* c < 32: ký tự điều khiển (\r, \n, \t...); c == 127: ký tự DEL */
        if (*p == '|' || *p == ';' || *p == '~' || c < 32 || c == 127) return 1;
    }
    return 0;
}

/**
 * @brief Thay ký tự phân cách ('|', ';', '~', '\r', '\n') trong dữ liệu đọc từ DB
 *        thành dấu cách trước khi gửi về Client, tránh làm lệch cột trên giao diện.
 * @param src  Chuỗi gốc từ SQLite (có thể NULL).
 * @param dst  Mảng đích chứa chuỗi đã làm sạch.
 * @param sz   Kích thước mảng dst.
 */
static void sanitize_wire_text(const char *src, char *dst, size_t sz) {
    if (!dst || sz == 0) return;
    if (!src) { dst[0] = '\0'; return; }
    size_t i = 0;
    for (; src[i] && i + 1 < sz; i++) {
        char c = src[i];
        dst[i] = (c == '|' || c == ';' || c == '~' || c == '\r' || c == '\n') ? ' ' : c;
    }
    dst[i] = '\0';
}

/**
 * @brief Tách chuỗi tại chỗ theo ký tự phân cách delim (thay delim bằng '\0').
 *        Lý do tự viết thay vì dùng strtok(): strtok() bỏ qua trường rỗng liên tiếp
 *        và dùng biến tĩnh nội bộ không an toàn khi xử lý lồng nhau.
 * @param str        Chuỗi có thể chỉnh sửa (sẽ bị chèn '\0' vào vị trí delim).
 * @param delim      Ký tự dùng để cắt (ví dụ: ';', '~', ',').
 * @param out        Mảng con trỏ nhận từng phần sau khi cắt.
 * @param max_parts  Số phần tối đa được phép lưu vào out[].
 * @return int       Số phần thực tế tách được.
 */
static int split_inplace(char *str, char delim, char *out[], int max_parts) {
    if (!str || !*str || !out || max_parts <= 0) return 0;
    int count = 0;
    out[count++] = str; /* Phần tử đầu tiên luôn bắt đầu từ đầu chuỗi */
    for (char *p = str; *p; p++) {
        if (*p != delim) continue;
        *p = '\0'; /* Biến dấu phân cách thành kết thúc của phần hiện tại */
        if (count < max_parts) out[count++] = p + 1;
        else break;
    }
    return count;
}

/** @brief Kiểm tra dạng câu hỏi có thuộc 3 giá trị hợp lệ của schema không (1: hợp lệ, 0: sai). */
static int is_valid_type(const char *t) {
    return t && (!strcmp(t, "single_choice") || !strcmp(t, "multiple_choice") || !strcmp(t, "short_answer"));
}

/** @brief Kiểm tra mức độ khó có thuộc 4 mức chuẩn của schema không (1: hợp lệ, 0: sai). */
static int is_valid_difficulty(const char *d) {
    return d && (!strcmp(d, "easy") || !strcmp(d, "medium") || !strcmp(d, "hard") || !strcmp(d, "very_hard"));
}

/**
 * @brief Kiểm tra chuỗi thời gian đúng chuẩn SQLite "YYYY-MM-DD HH:MM:SS" (đủ 19 ký tự).
 *        Thiết kế chuẩn này giúp so sánh trực tiếp start_time < end_time bằng strcmp().
 * @param s    Chuỗi thời gian cần kiểm tra.
 * @return int 1 nếu đúng định dạng và khoảng tháng/ngày/giờ hợp lệ; 0 nếu sai.
 */
static int is_valid_timestamp(const char *s) {
    if (!s || strlen(s) != 19) return 0;
    for (int i = 0; i < 19; i++) {
        if ((i == 4 || i == 7) ? s[i] != '-'
            : (i == 10) ? s[i] != ' '
            : (i == 13 || i == 16) ? s[i] != ':'
            : !isdigit((unsigned char)s[i])) return 0;
    }
    /* s+5 trỏ vào "MM-...", s+8 trỏ vào "DD ...", atoi đọc dừng ở dấu '-'/' '/':' */
    int mo = atoi(s + 5), da = atoi(s + 8), hh = atoi(s + 11), mi = atoi(s + 14), ss = atoi(s + 17);
    return mo >= 1 && mo <= 12 && da >= 1 && da <= 31 && hh >= 0 && hh <= 23 && mi >= 0 && mi <= 59 && ss >= 0 && ss <= 59;
}

/**
 * @brief Chốt bảo vệ đầu mỗi lệnh: xác minh buffer hợp lệ và người gọi là Giảng viên
 *        đã được Admin duyệt (phối hợp với auth.c và bảng users/teachers).
 * @param db      Kết nối SQLite.
 * @param client  Phiên kết nối của người gửi lệnh.
 * @param resp    Bộ đệm ghi mã lỗi nếu bị từ chối.
 * @param sz      Dung lượng bộ đệm resp.
 * @return int    1 nếu được phép tiếp tục; 0 nếu bị từ chối (đã ghi sẵn lỗi vào resp).
 */
static int guard_teacher(sqlite3 *db, ClientSession *client, char *resp, size_t sz) {
    if (!resp || sz == 0) return 0;
    if (!db || !client) { reply_err(resp, sz, "INTERNAL_ERROR", "Loi he thong"); return 0; }
    if (!client->is_authenticated || client->user_id <= 0) {
        reply_err(resp, sz, "UNAUTHENTICATED", "Vui long dang nhap");
        return 0;
    }
    if (strcasecmp(client->role, "teacher") != 0) {
        reply_err(resp, sz, "FORBIDDEN", "Chuc nang chi danh cho Giang vien");
        return 0;
    }
    /* Luôn đối chiếu lại DB (không chỉ tin RAM) phòng trường hợp Admin khóa GV sau khi GV đã login */
    const char *sql =
        "SELECT 1 FROM users u JOIN teachers t ON t.teacher_id=u.user_id "
        "WHERE u.user_id=? AND u.role='teacher' AND u.status='approved' LIMIT 1;";
    int ok = db_exists_1(db, sql, client->user_id);
    if (ok < 0) { reply_err(resp, sz, "DATABASE_ERROR", "Loi kiem tra quyen"); return 0; }
    if (ok == 0) { reply_err(resp, sz, "FORBIDDEN", "Tai khoan giang vien chua duoc duyet"); return 0; }
    return 1;
}

/**
 * @brief Kiểm tra giảng viên có được phân công môn học chứa chapter_id không.
 * @param db          Kết nối SQLite.
 * @param teacher_id  ID giảng viên.
 * @param chapter_id  ID chương cần kiểm tra.
 * @return int        1 nếu GV phụ trách môn chứa chương; 0 nếu không; -1 nếu lỗi DB.
 */
static int teacher_owns_chapter(sqlite3 *db, int teacher_id, int chapter_id) {
    const char *sql =
        "SELECT 1 FROM chapters ch JOIN teacher_courses tc ON tc.course_id=ch.course_id "
        "WHERE ch.chapter_id=? AND tc.teacher_id=? LIMIT 1;";
    return db_exists_2(db, sql, chapter_id, teacher_id);
}

/**
 * @brief Kiểm tra câu hỏi có tồn tại và do chính teacher_id tạo ra hay không.
 *        Quy tắc nghiệp vụ: GV cùng môn được xem/dùng câu hỏi chung, nhưng chỉ
 *        tác giả tạo (created_by) mới có quyền Sửa hoặc Xóa.
 * @param db          Kết nối SQLite.
 * @param qid         ID câu hỏi.
 * @param teacher_id  ID giảng viên đang thao tác.
 * @param resp        Bộ đệm ghi mã lỗi (QUESTION_NOT_FOUND / FORBIDDEN).
 * @param sz          Dung lượng bộ đệm resp.
 * @return int        1 nếu đúng chủ sở hữu; 0 nếu không tồn tại hoặc của người khác.
 */
static int require_question_owner(sqlite3 *db, int qid, int teacher_id, char *resp, size_t sz) {
    sqlite3_stmt *stmt = NULL;
    const char *sql = "SELECT created_by FROM questions WHERE question_id=? LIMIT 1;";
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, sz, "DATABASE_ERROR", "Loi kiem tra cau hoi");
        return 0;
    }
    sqlite3_bind_int(stmt, 1, qid);
    int rc = sqlite3_step(stmt);
    int owner_id = (rc == SQLITE_ROW) ? sqlite3_column_int(stmt, 0) : -1;
    sqlite3_finalize(stmt);

    if (rc == SQLITE_DONE) { reply_err(resp, sz, "QUESTION_NOT_FOUND", "Khong tim thay cau hoi"); return 0; }
    if (rc != SQLITE_ROW) { reply_err(resp, sz, "DATABASE_ERROR", "Loi truy van cau hoi"); return 0; }
    if (owner_id != teacher_id) {
        reply_err(resp, sz, "FORBIDDEN", "Chi tac gia tao cau hoi moi duoc chinh sua hoac xoa");
        return 0;
    }
    return 1;
}

/* ============================================================================
 * PHẦN 2: PHỤ TRỢ CÂU HỎI (TÁCH ĐÁP ÁN, KIỂM TRA, LƯU / XÓA BẢNG ĐÁP ÁN)
 * ============================================================================ */

/**
 * @brief Tách và kiểm tra hợp lệ chuỗi đáp án client gửi lên TRƯỚC KHI mở Transaction.
 *        Lý do tách trước: tránh mở Transaction khóa DB trong lúc kiểm tra dữ liệu lỗi.
 * @param q_type   Dạng câu hỏi ("single_choice", "multiple_choice", hoặc "short_answer").
 * @param payload  Trắc nghiệm: "1~A;0~B" | Điền ngắn: "đáp_án_1;đáp_án_2".
 * @param opts     Mảng đầu ra chứa tối đa MAX_QUESTION_OPTIONS phương án sạch.
 * @param resp     Bộ đệm ghi lỗi nếu sai định dạng hoặc sai số đáp án đúng.
 * @param sz       Dung lượng bộ đệm resp.
 * @return int     Số lượng phương án hợp lệ (> 0), hoặc -1 nếu lỗi.
 */
static int parse_answers_payload(const char *q_type, const char *payload,
                                 ParsedOption opts[], char *resp, size_t sz) {
    if (!payload || !*payload) { reply_err(resp, sz, "INVALID_OPTIONS", "Thieu du lieu dap an"); return -1; }

    /* Bước 1: Sao chép sang buffer tạm vì split_inplace() sẽ ghi '\0' trực tiếp lên chuỗi */
    char buf[4096];
    strncpy(buf, payload, sizeof(buf) - 1);
    buf[sizeof(buf) - 1] = '\0';

    char *items[MAX_QUESTION_OPTIONS];
    int n_items = split_inplace(buf, ';', items, MAX_QUESTION_OPTIONS);
    if (n_items <= 0) { reply_err(resp, sz, "INVALID_OPTIONS", "Danh sach dap an rong"); return -1; }

    /* Bước 2A: Câu điền ngắn — mỗi phần tử là một đáp án đúng được chấp nhận */
    if (!strcmp(q_type, "short_answer")) {
        for (int i = 0; i < n_items; i++) {
            if (!*items[i] || has_forbidden_chars(items[i])) {
                reply_err(resp, sz, "INVALID_OPTIONS", "Dap an ngan khong hop le");
                return -1;
            }
            opts[i].is_correct = 1;
            strncpy(opts[i].text, items[i], MAX_OPT_LEN - 1);
            opts[i].text[MAX_OPT_LEN - 1] = '\0';
        }
        return n_items;
    }

    /* Bước 2B: Câu trắc nghiệm — cần ít nhất 2 phương án dạng "<0|1>~<nội_dung>" */
    if (n_items < 2) { reply_err(resp, sz, "INVALID_OPTIONS", "Cau trac nghiem can it nhat 2 phuong an"); return -1; }
    int correct = 0; /* Đếm số đáp án được đánh dấu đúng (is_correct == 1) */
    for (int i = 0; i < n_items; i++) {
        char *parts[2]; /* parts[0] là cờ '0'/'1', parts[1] là nội dung phương án */
        int ok = split_inplace(items[i], '~', parts, 2) == 2
              && (!strcmp(parts[0], "0") || !strcmp(parts[0], "1"))
              && *parts[1] && !has_forbidden_chars(parts[1]);
        if (!ok) { reply_err(resp, sz, "INVALID_OPTIONS", "Phuong an phai co dang <0|1>~<noi_dung>"); return -1; }
        opts[i].is_correct = (parts[0][0] == '1');
        correct += opts[i].is_correct;
        strncpy(opts[i].text, parts[1], MAX_OPT_LEN - 1);
        opts[i].text[MAX_OPT_LEN - 1] = '\0';
    }

    /* Bước 3: Kiểm tra ràng buộc số lượng đáp án đúng theo từng dạng trắc nghiệm */
    if (!strcmp(q_type, "single_choice") && correct != 1) {
        reply_err(resp, sz, "INVALID_OPTIONS", "Cau 1 dap an phai chon dung 1 dap an dung");
        return -1;
    }
    if (!strcmp(q_type, "multiple_choice") && correct < 1) {
        reply_err(resp, sz, "INVALID_OPTIONS", "Cau nhieu dap an can it nhat 1 dap an dung");
        return -1;
    }
    return n_items;
}

/**
 * @brief Gom chung bước kiểm tra đầu vào + quyền chương + tách đáp án cho CREATE và UPDATE.
 *        Lý do gom chung: tránh lặp code và đảm bảo luật kiểm tra khi tạo mới và khi sửa giống hệt nhau.
 * @param db          Kết nối SQLite.
 * @param teacher_id  ID giảng viên hiện tại.
 * @param ch_str      Chuỗi mã chương.
 * @param q_type      Dạng câu hỏi.
 * @param diff        Mức độ khó.
 * @param content     Nội dung đề bài.
 * @param payload     Chuỗi đáp án.
 * @param out_ch_id   Đầu ra nhận chapter_id dạng int.
 * @param opts        Mảng đầu ra nhận các đáp án đã tách.
 * @param resp        Bộ đệm ghi lỗi.
 * @param sz          Dung lượng bộ đệm resp.
 * @return int        Số đáp án hợp lệ (> 0), hoặc -1 nếu có bất kỳ kiểm tra nào thất bại.
 */
static int validate_and_prepare_question(sqlite3 *db, int teacher_id, const char *ch_str,
                                         const char *q_type, const char *diff, const char *content,
                                         const char *payload, int *out_ch_id, ParsedOption opts[],
                                         char *resp, size_t sz) {
    if (parse_non_neg_int(ch_str, out_ch_id) != 0 || *out_ch_id <= 0) {
        reply_err(resp, sz, "INVALID_PARAMS", "Ma chuong khong hop le");
        return -1;
    }
    if (!is_valid_type(q_type)) { reply_err(resp, sz, "INVALID_QUESTION_TYPE", "Dang cau hoi khong hop le"); return -1; }
    if (!is_valid_difficulty(diff)) { reply_err(resp, sz, "INVALID_DIFFICULTY", "Muc do kho khong hop le"); return -1; }
    if (!content || strlen(content) < 3 || has_forbidden_chars(content)) {
        reply_err(resp, sz, "INVALID_CONTENT", "Noi dung cau hoi qua ngan hoac chua ky tu cam");
        return -1;
    }
    int owns = teacher_owns_chapter(db, teacher_id, *out_ch_id);
    if (owns < 0) { reply_err(resp, sz, "DATABASE_ERROR", "Loi kiem tra chuong"); return -1; }
    if (owns == 0) { reply_err(resp, sz, "FORBIDDEN_COURSE", "Ban khong phu trach mon hoc cua chuong nay"); return -1; }
    return parse_answers_payload(q_type, payload, opts, resp, sz);
}

/**
 * @brief Chèn toàn bộ đáp án trong opts[] vào bảng đáp án tương ứng (gọi trong Transaction).
 *        Trắc nghiệm -> question_options; Điền ngắn -> question_short_answers.
 * @param db      Kết nối SQLite.
 * @param qid     ID câu hỏi vừa thêm/sửa.
 * @param q_type  Dạng câu hỏi để chọn đúng bảng.
 * @param opts    Mảng đáp án đã chuẩn hóa.
 * @param n_opts  Số phần tử trong opts[].
 * @return int    0 nếu lưu đủ tất cả dòng; -1 nếu lỗi SQLite (hàm gọi sẽ ROLLBACK).
 */
static int insert_question_answers(sqlite3 *db, int qid, const char *q_type,
                                   const ParsedOption opts[], int n_opts) {
    int is_short = !strcmp(q_type, "short_answer");
    const char *sql = is_short
        ? "INSERT INTO question_short_answers (question_id, answer_text) VALUES (?, ?);"
        : "INSERT INTO question_options (question_id, content, is_correct) VALUES (?, ?, ?);";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) return -1;

    for (int i = 0; i < n_opts; i++) {
        sqlite3_bind_int(stmt, 1, qid);
        /* SQLITE_TRANSIENT: nhờ SQLite tự copy chuỗi để an toàn khi vòng lặp đổi giá trị */
        sqlite3_bind_text(stmt, 2, opts[i].text, -1, SQLITE_TRANSIENT);
        if (!is_short) sqlite3_bind_int(stmt, 3, opts[i].is_correct);
        if (sqlite3_step(stmt) != SQLITE_DONE) { sqlite3_finalize(stmt); return -1; }
        /* Đưa statement về trạng thái ban đầu để tái sử dụng cho dòng tiếp theo (nhanh hơn prepare lại) */
        sqlite3_reset(stmt);
    }
    sqlite3_finalize(stmt);
    return 0;
}

/**
 * @brief Thực thi câu SQL xóa/cập nhật nhận đúng 1 tham số question_id.
 * @param db   Kết nối SQLite.
 * @param sql  Câu SQL có đúng 1 dấu '?'.
 * @param qid  ID câu hỏi cần thao tác.
 * @return int 0 nếu thực thi xong (SQLITE_DONE), -1 nếu lỗi.
 */
static int exec_by_qid(sqlite3 *db, const char *sql, int qid) {
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) return -1;
    sqlite3_bind_int(stmt, 1, qid);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    return rc == SQLITE_DONE ? 0 : -1;
}

/* ============================================================================
 * PHẦN 3: QUẢN LÝ MÔN HỌC VÀ CHƯƠNG HỌC
 * ============================================================================ */

/**
 * @brief Xử lý lệnh LIST_MY_CHAPTERS: liệt kê các chương thuộc những môn GV đang phụ trách.
 *        Phản hồi: OK|MY_CHAPTERS|<course_id>~<tên_môn>~<chapter_id>~<tên_chương>;...
 * @param db         Kết nối SQLite.
 * @param client     Phiên kết nối của GV.
 * @param resp       Bộ đệm ghi phản hồi.
 * @param resp_size  Dung lượng bộ đệm resp.
 */
void manager_handle_list_chapters(sqlite3 *db, ClientSession *client, char *resp, size_t resp_size) {
    if (!guard_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Join teacher_courses -> courses -> chapters để chỉ lấy chương thuộc môn của GV */
    const char *sql =
        "SELECT c.course_id, c.course_name, ch.chapter_id, ch.title "
        "FROM teacher_courses tc JOIN courses c ON c.course_id=tc.course_id "
        "JOIN chapters ch ON ch.course_id=c.course_id "
        "WHERE tc.teacher_id=? ORDER BY c.course_id, ch.chapter_id;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Khong the tai danh sach chuong");
        return;
    }
    sqlite3_bind_int(stmt, 1, client->user_id);

    /* Bước 2: Nối từng dòng kết quả vào resp (offset là vị trí byte trống tiếp theo) */
    size_t offset = (size_t)snprintf(resp, resp_size, "OK|MY_CHAPTERS|");
    int first = 1; /* Dùng để không chèn dấu ';' trước phần tử đầu tiên */
    int count = 0;
    while (sqlite3_step(stmt) == SQLITE_ROW) {
        char cname[128], title[128];
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 1), cname, sizeof(cname));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 3), title, sizeof(title));
        int w = snprintf(resp + offset, resp_size - offset, "%s%d~%s~%d~%s", first ? "" : ";",
                         sqlite3_column_int(stmt, 0), cname, sqlite3_column_int(stmt, 2), title);
        /* Nếu resp sắp đầy (w >= số byte còn lại) thì dừng sớm để tránh tràn bộ nhớ */
        if (w < 0 || (size_t)w >= resp_size - offset) break;
        offset += (size_t)w;
        first = 0;
        count++;
    }
    sqlite3_finalize(stmt);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "LIST_MY_CHAPTERS", "OK", "rows=%d", count);
}

/**
 * @brief Xử lý lệnh LIST_COURSES: liệt kê TẤT CẢ môn học kèm cờ GV có phụ trách hay không,
 *        số chương và số câu hỏi hiện có (phục vụ màn hình thẻ môn học của Ngân hàng câu hỏi).
 *        Phản hồi: OK|COURSES|<course_id>~<tên_môn>~<assigned 0|1>~<số_chương>~<số_câu>;...
 * @param db         Kết nối SQLite.
 * @param client     Phiên kết nối của GV.
 * @param resp       Bộ đệm ghi phản hồi.
 * @param resp_size  Dung lượng bộ đệm resp.
 */
void manager_handle_list_courses(sqlite3 *db, ClientSession *client, char *resp, size_t resp_size) {
    if (!guard_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Dùng subquery EXISTS(...) để trả 1 nếu GV đã nhận môn, 0 nếu chưa */
    const char *sql =
        "SELECT c.course_id, c.course_name, "
        "  EXISTS(SELECT 1 FROM teacher_courses tc WHERE tc.course_id=c.course_id AND tc.teacher_id=?1), "
        "  (SELECT COUNT(*) FROM chapters ch WHERE ch.course_id=c.course_id), "
        "  (SELECT COUNT(*) FROM questions q JOIN chapters ch ON ch.chapter_id=q.chapter_id WHERE ch.course_id=c.course_id) "
        "FROM courses c ORDER BY c.course_id;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Khong the tai danh sach mon hoc");
        return;
    }
    sqlite3_bind_int(stmt, 1, client->user_id);

    /* Bước 2: Đóng gói danh sách môn thành chuỗi gửi về Client */
    size_t offset = (size_t)snprintf(resp, resp_size, "OK|COURSES|");
    int first = 1, count = 0;
    while (sqlite3_step(stmt) == SQLITE_ROW) {
        char cname[128];
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 1), cname, sizeof(cname));
        int w = snprintf(resp + offset, resp_size - offset, "%s%d~%s~%d~%d~%d", first ? "" : ";",
                         sqlite3_column_int(stmt, 0), cname, sqlite3_column_int(stmt, 2),
                         sqlite3_column_int(stmt, 3), sqlite3_column_int(stmt, 4));
        if (w < 0 || (size_t)w >= resp_size - offset) break;
        offset += (size_t)w;
        first = 0;
        count++;
    }
    sqlite3_finalize(stmt);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "LIST_COURSES", "OK", "rows=%d", count);
}

/**
 * @brief Xử lý lệnh CREATE_COURSE: tạo môn học mới và tự động gán môn đó cho GV tạo.
 *        Dùng Transaction để tránh tạo môn xong nhưng lỗi bước gán GV (tạo ra "môn mồ côi").
 * @param db           Kết nối SQLite.
 * @param client       Phiên kết nối của GV.
 * @param course_name  Tên môn học (2–120 ký tự, không chứa ký tự cấm).
 * @param resp         Bộ đệm ghi phản hồi ("OK|CREATE_COURSE|<id>" hoặc lỗi).
 * @param resp_size    Dung lượng bộ đệm resp.
 */
void manager_handle_create_course(sqlite3 *db, ClientSession *client, const char *course_name,
                                  char *resp, size_t resp_size) {
    if (!guard_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra tên môn học hợp lệ */
    if (!course_name || strlen(course_name) < 2 || strlen(course_name) > 120 || has_forbidden_chars(course_name)) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Ten mon hoc phai tu 2 den 120 ky tu va khong chua ky tu cam");
        return;
    }

    /* Bước 2: Mở Transaction và thêm môn mới vào bảng courses */
    if (exec_sql(db, "BEGIN IMMEDIATE;") != 0) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi mo giao dich tao mon hoc");
        return;
    }
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, "INSERT INTO courses (course_name) VALUES (?);", -1, &stmt, NULL) != SQLITE_OK) {
        exec_sql(db, "ROLLBACK;");
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi tao mon hoc");
        return;
    }
    sqlite3_bind_text(stmt, 1, course_name, -1, SQLITE_TRANSIENT);
    int rc = sqlite3_step(stmt);
    int errcode = sqlite3_extended_errcode(db); /* Lấy mã lỗi chi tiết trước khi finalize */
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE) {
        exec_sql(db, "ROLLBACK;");
        /* (errcode & 0xFF) tách lấy mã lỗi chính của SQLite để phát hiện trùng tên UNIQUE */
        if ((errcode & 0xFF) == SQLITE_CONSTRAINT) reply_err(resp, resp_size, "COURSE_EXISTS", "Ten mon hoc nay da ton tai");
        else reply_err(resp, resp_size, "DATABASE_ERROR", "Khong the tao mon hoc moi");
        return;
    }

    /* Bước 3: Tự động gán môn vừa tạo cho chính GV đang thao tác rồi COMMIT */
    int new_cid = (int)sqlite3_last_insert_rowid(db);
    const char *link_sql = "INSERT OR IGNORE INTO teacher_courses (teacher_id, course_id) VALUES (?, ?);";
    if (sqlite3_prepare_v2(db, link_sql, -1, &stmt, NULL) != SQLITE_OK) {
        exec_sql(db, "ROLLBACK;");
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi gan mon cho giang vien");
        return;
    }
    sqlite3_bind_int(stmt, 1, client->user_id);
    sqlite3_bind_int(stmt, 2, new_cid);
    rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE || exec_sql(db, "COMMIT;") != 0) {
        exec_sql(db, "ROLLBACK;");
        reply_err(resp, resp_size, "DATABASE_ERROR", "Khong the hoan tat tao mon hoc");
        return;
    }
    snprintf(resp, resp_size, "OK|CREATE_COURSE|%d", new_cid);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "CREATE_COURSE", "OK", "cid=%d", new_cid);
}

/**
 * @brief Xử lý lệnh TOGGLE_TEACHER_COURSE: nhận phụ trách ("1") hoặc bỏ phụ trách ("0") 1 môn.
 * @param db             Kết nối SQLite.
 * @param client         Phiên kết nối của GV.
 * @param course_id_str  Chuỗi mã môn học.
 * @param assign_str     "1" để nhận môn, "0" để bỏ môn.
 * @param resp           Bộ đệm ghi phản hồi ("OK|TOGGLE_TEACHER_COURSE|<cid>|<0|1>").
 * @param resp_size      Dung lượng bộ đệm resp.
 */
void manager_handle_toggle_teacher_course(sqlite3 *db, ClientSession *client, const char *course_id_str,
                                          const char *assign_str, char *resp, size_t resp_size) {
    if (!guard_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra course_id, cờ "0"/"1" và xác nhận môn có tồn tại */
    int course_id = 0;
    if (parse_non_neg_int(course_id_str, &course_id) != 0 || course_id <= 0) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Ma mon hoc khong hop le");
        return;
    }
    if (!assign_str || (strcmp(assign_str, "0") && strcmp(assign_str, "1"))) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Trang thai phan cong phai la 0 hoac 1");
        return;
    }
    int exists = db_exists_1(db, "SELECT 1 FROM courses WHERE course_id=? LIMIT 1;", course_id);
    if (exists < 0) { reply_err(resp, resp_size, "DATABASE_ERROR", "Loi kiem tra mon hoc"); return; }
    if (exists == 0) { reply_err(resp, resp_size, "COURSE_NOT_FOUND", "Khong tim thay mon hoc"); return; }

    /* Bước 2: Thêm hoặc xóa dòng liên kết trong bảng teacher_courses */
    const char *sql = (assign_str[0] == '1')
        ? "INSERT OR IGNORE INTO teacher_courses (teacher_id, course_id) VALUES (?, ?);"
        : "DELETE FROM teacher_courses WHERE teacher_id=? AND course_id=?;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi cap nhat mon phu trach");
        return;
    }
    sqlite3_bind_int(stmt, 1, client->user_id);
    sqlite3_bind_int(stmt, 2, course_id);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE) { reply_err(resp, resp_size, "DATABASE_ERROR", "Khong the cap nhat mon phu trach"); return; }

    snprintf(resp, resp_size, "OK|TOGGLE_TEACHER_COURSE|%d|%s", course_id, assign_str);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "TOGGLE_TEACHER_COURSE", "OK", "cid=%d assign=%s", course_id, assign_str);
}

/**
 * @brief Xử lý lệnh CREATE_CHAPTER: thêm chương mới vào môn mà GV đang phụ trách.
 * @param db             Kết nối SQLite.
 * @param client         Phiên kết nối của GV.
 * @param course_id_str  Chuỗi mã môn học.
 * @param title          Tên chương (2–120 ký tự, không chứa ký tự cấm).
 * @param resp           Bộ đệm ghi phản hồi ("OK|CREATE_CHAPTER|<chapter_id>").
 * @param resp_size      Dung lượng bộ đệm resp.
 */
void manager_handle_create_chapter(sqlite3 *db, ClientSession *client, const char *course_id_str,
                                   const char *title, char *resp, size_t resp_size) {
    if (!guard_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra mã môn học và tên chương */
    int course_id = 0;
    if (parse_non_neg_int(course_id_str, &course_id) != 0 || course_id <= 0) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Ma mon hoc khong hop le");
        return;
    }
    if (!title || strlen(title) < 2 || strlen(title) > 120 || has_forbidden_chars(title)) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Ten chuong phai tu 2 den 120 ky tu va khong chua ky tu cam");
        return;
    }

    /* Bước 2: Chỉ GV đã nhận phụ trách môn mới được thêm chương vào môn đó */
    int owns = db_exists_2(db, "SELECT 1 FROM teacher_courses WHERE course_id=? AND teacher_id=? LIMIT 1;",
                           course_id, client->user_id);
    if (owns < 0) { reply_err(resp, resp_size, "DATABASE_ERROR", "Loi kiem tra quyen mon hoc"); return; }
    if (owns == 0) { reply_err(resp, resp_size, "FORBIDDEN", "Ban chua nhan phu trach mon hoc nay"); return; }

    /* Bước 3: Lưu chương mới vào bảng chapters và trả ID vừa sinh */
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, "INSERT INTO chapters (course_id, title) VALUES (?, ?);", -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi tao chuong moi");
        return;
    }
    sqlite3_bind_int(stmt, 1, course_id);
    sqlite3_bind_text(stmt, 2, title, -1, SQLITE_TRANSIENT);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE) { reply_err(resp, resp_size, "DATABASE_ERROR", "Khong the tao chuong moi"); return; }

    int new_chid = (int)sqlite3_last_insert_rowid(db);
    snprintf(resp, resp_size, "OK|CREATE_CHAPTER|%d", new_chid);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "CREATE_CHAPTER", "OK", "cid=%d chid=%d", course_id, new_chid);
}

/* ============================================================================
 * PHẦN 4: NGÂN HÀNG CÂU HỎI (LỌC, XEM CHI TIẾT, THÊM, SỬA, XÓA)
 * ============================================================================ */

/**
 * @brief Xử lý lệnh LIST_QUESTIONS: lọc động câu hỏi theo môn, dạng, độ khó và từ khóa.
 *        Phản hồi: OK|QUESTIONS|<qid>~<môn>~<chương>~<dạng>~<độ_khó>~<is_owner 0|1>~<tác_giả>~<nội_dung>;...
 *        Cờ is_owner giúp Client biết dòng nào được phép bật nút Sửa/Xóa.
 * @param db             Kết nối SQLite.
 * @param client         Phiên kết nối của GV.
 * @param course_id_str  Mã môn học ("0" = tất cả môn GV phụ trách).
 * @param q_type         Dạng câu hỏi ("all" = mọi dạng).
 * @param difficulty     Độ khó ("all" = mọi mức).
 * @param keyword        Từ khóa tìm trong nội dung câu hỏi (rỗng = không lọc).
 * @param resp           Bộ đệm ghi phản hồi.
 * @param resp_size      Dung lượng bộ đệm resp.
 */
void manager_handle_list_questions(sqlite3 *db, ClientSession *client, const char *course_id_str,
                                   const char *q_type, const char *difficulty, const char *keyword,
                                   char *resp, size_t resp_size) {
    if (!guard_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra tính hợp lệ của các tham số lọc */
    int course_id = 0;
    if (parse_non_neg_int(course_id_str, &course_id) != 0) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Ma mon hoc khong hop le");
        return;
    }
    if (!q_type || (strcmp(q_type, "all") && !is_valid_type(q_type))) {
        reply_err(resp, resp_size, "INVALID_QUESTION_TYPE", "Dang cau hoi khong hop le");
        return;
    }
    if (!difficulty || (strcmp(difficulty, "all") && !is_valid_difficulty(difficulty))) {
        reply_err(resp, resp_size, "INVALID_DIFFICULTY", "Muc do kho khong hop le");
        return;
    }
    const char *kw = keyword ? keyword : ""; /* Tránh truyền NULL vào sqlite3_bind_text */

    /* Bước 2: Dùng 1 Prepared Statement cho cả 4 bộ lọc (tránh nối chuỗi SQL gây SQL Injection).
     *         Mẹo: khi tham số là 0 / 'all' / '', vế trái (? = 'all') luôn đúng -> bỏ qua bộ lọc đó. */
    const char *sql =
        "SELECT q.question_id, c.course_name, ch.title, q.question_type, q.difficulty, "
        "  CASE WHEN q.created_by=? THEN 1 ELSE 0 END, u.fullname, q.content "
        "FROM questions q JOIN chapters ch ON ch.chapter_id=q.chapter_id "
        "JOIN courses c ON c.course_id=ch.course_id JOIN teacher_courses tc ON tc.course_id=c.course_id "
        "JOIN users u ON u.user_id=q.created_by "
        "WHERE tc.teacher_id=? AND (?=0 OR c.course_id=?) AND (?='all' OR q.question_type=?) "
        "  AND (?='all' OR q.difficulty=?) AND (?='' OR q.content LIKE '%'||?||'%') "
        "ORDER BY q.question_id DESC;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi truy van danh sach cau hoi");
        return;
    }
    sqlite3_bind_int(stmt, 1, client->user_id);
    sqlite3_bind_int(stmt, 2, client->user_id);
    sqlite3_bind_int(stmt, 3, course_id);
    sqlite3_bind_int(stmt, 4, course_id);
    /* SQLITE_STATIC dùng cho chuỗi có vòng đời dài hơn stmt; TRANSIENT cho kw có thể thay đổi */
    sqlite3_bind_text(stmt, 5, q_type, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 6, q_type, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 7, difficulty, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 8, difficulty, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 9, kw, -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(stmt, 10, kw, -1, SQLITE_TRANSIENT);

    /* Bước 3: Lần lượt làm sạch chuỗi và đóng gói danh sách gửi về Client */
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
                         sqlite3_column_int(stmt, 0), cname, ch_t, type ? type : "",
                         diff ? diff : "", sqlite3_column_int(stmt, 5), author, content);
        if (w < 0 || (size_t)w >= resp_size - offset) break;
        offset += (size_t)w;
        first = 0;
        count++;
    }
    sqlite3_finalize(stmt);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "LIST_QUESTIONS", "OK", "rows=%d", count);
}

/**
 * @brief Xử lý lệnh GET_QUESTION: lấy thông tin chi tiết 1 câu hỏi kèm danh sách đáp án và tên ảnh.
 *        Phản hồi: OK|QUESTION|<qid>|<ch_id>|<type>|<diff>|<content>|<answers>|<image_name>
 *        (Trường image_name đặt cuối cùng để giữ tương thích ngược với giao thức cũ của nhóm.)
 * @param db               Kết nối SQLite.
 * @param client           Phiên kết nối của GV.
 * @param question_id_str  Chuỗi mã câu hỏi.
 * @param resp             Bộ đệm ghi phản hồi.
 * @param resp_size        Dung lượng bộ đệm resp.
 */
void manager_handle_get_question(sqlite3 *db, ClientSession *client, const char *question_id_str,
                                 char *resp, size_t resp_size) {
    if (!guard_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra ID và đọc thông tin chính của câu hỏi (chỉ cho xem nếu thuộc môn GV dạy) */
    int qid = 0;
    if (parse_non_neg_int(question_id_str, &qid) != 0 || qid <= 0) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Ma cau hoi khong hop le");
        return;
    }
    /* coalesce(q.image_name, '') đổi NULL thành chuỗi rỗng để tránh lỗi khi copy sang buffer */
    const char *q_sql =
        "SELECT q.chapter_id, q.question_type, q.difficulty, q.content, coalesce(q.image_name,'') "
        "FROM questions q JOIN chapters ch ON ch.chapter_id=q.chapter_id "
        "JOIN teacher_courses tc ON tc.course_id=ch.course_id "
        "WHERE q.question_id=? AND tc.teacher_id=? LIMIT 1;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, q_sql, -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi truy van chi tiet");
        return;
    }
    sqlite3_bind_int(stmt, 1, qid);
    sqlite3_bind_int(stmt, 2, client->user_id);
    if (sqlite3_step(stmt) != SQLITE_ROW) {
        sqlite3_finalize(stmt);
        reply_err(resp, resp_size, "QUESTION_NOT_FOUND", "Khong tim thay cau hoi");
        return;
    }

    int chapter_id = sqlite3_column_int(stmt, 0);
    char q_type[32], diff[32], content[2048], image_name[256];
    copy_col_text(stmt, 1, q_type, sizeof(q_type));
    copy_col_text(stmt, 2, diff, sizeof(diff));
    sanitize_wire_text((const char *)sqlite3_column_text(stmt, 3), content, sizeof(content));
    sanitize_wire_text((const char *)sqlite3_column_text(stmt, 4), image_name, sizeof(image_name));
    sqlite3_finalize(stmt);

    /* Bước 2: Dựa vào dạng câu hỏi để truy vấn bảng đáp án tương ứng và nối vào resp */
    size_t offset = (size_t)snprintf(resp, resp_size, "OK|QUESTION|%d|%d|%s|%s|%s|",
                                     qid, chapter_id, q_type, diff, content);
    int is_short = !strcmp(q_type, "short_answer");
    const char *ans_sql = is_short
        ? "SELECT 1, answer_text FROM question_short_answers WHERE question_id=? ORDER BY short_ans_id;"
        : "SELECT is_correct, content FROM question_options WHERE question_id=? ORDER BY option_id;";
    if (sqlite3_prepare_v2(db, ans_sql, -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi tai dap an");
        return;
    }
    sqlite3_bind_int(stmt, 1, qid);

    int first = 1;
    while (sqlite3_step(stmt) == SQLITE_ROW) {
        char opt[MAX_OPT_LEN];
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 1), opt, sizeof(opt));
        int w = is_short
            ? snprintf(resp + offset, resp_size - offset, "%s%s", first ? "" : ";", opt)
            : snprintf(resp + offset, resp_size - offset, "%s%d~%s", first ? "" : ";", sqlite3_column_int(stmt, 0), opt);
        if (w < 0 || (size_t)w >= resp_size - offset) break;
        offset += (size_t)w;
        first = 0;
    }
    sqlite3_finalize(stmt);

    /* Bước 3: Nối tên ảnh đính kèm (có thể rỗng) vào cuối bản tin */
    snprintf(resp + offset, resp_size - offset, "|%s", image_name);
}

/**
 * @brief Xử lý lệnh CREATE_QUESTION: thêm câu hỏi mới và toàn bộ đáp án trong 1 Transaction.
 * @param db               Kết nối SQLite.
 * @param client           Phiên kết nối của GV.
 * @param chapter_id_str   Chuỗi mã chương học.
 * @param q_type           Dạng câu hỏi (single_choice / multiple_choice / short_answer).
 * @param difficulty       Mức độ khó (easy / medium / hard / very_hard).
 * @param content          Nội dung câu hỏi.
 * @param answers_payload  Chuỗi đáp án ("1~A;0~B" hoặc "ans1;ans2").
 * @param image_name       Tên file ảnh đính kèm trên server (rỗng/NULL nếu không có ảnh).
 * @param resp             Bộ đệm ghi phản hồi ("OK|CREATE_QUESTION|<new_qid>").
 * @param resp_size        Dung lượng bộ đệm resp.
 */
void manager_handle_create_question(sqlite3 *db, ClientSession *client, const char *chapter_id_str,
                                    const char *q_type, const char *difficulty, const char *content,
                                    const char *answers_payload, const char *image_name,
                                    char *resp, size_t resp_size) {
    if (!guard_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra toàn bộ đầu vào & quyền chương trước khi mở Transaction */
    int chapter_id = 0;
    ParsedOption opts[MAX_QUESTION_OPTIONS];
    int n_opts = validate_and_prepare_question(db, client->user_id, chapter_id_str, q_type, difficulty,
                                               content, answers_payload, &chapter_id, opts, resp, resp_size);
    if (n_opts <= 0) return;

    /* Bước 2: Mở Transaction — đảm bảo câu hỏi và đáp án cùng được lưu hoặc cùng bị hủy.
     *         NULLIF(?, '') chuyển chuỗi rỗng thành NULL trong SQLite khi câu không có ảnh. */
    if (exec_sql(db, "BEGIN IMMEDIATE;") != 0) { reply_err(resp, resp_size, "DATABASE_ERROR", "Loi mo transaction"); return; }
    const char *sql =
        "INSERT INTO questions (chapter_id, created_by, content, question_type, difficulty, image_name) "
        "VALUES (?, ?, ?, ?, ?, NULLIF(?, ''));";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        exec_sql(db, "ROLLBACK;");
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi luu cau hoi");
        return;
    }
    sqlite3_bind_int(stmt, 1, chapter_id);
    sqlite3_bind_int(stmt, 2, client->user_id);
    sqlite3_bind_text(stmt, 3, content, -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(stmt, 4, q_type, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 5, difficulty, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 6, image_name ? image_name : "", -1, SQLITE_TRANSIENT);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);

    /* Bước 3: Lấy ID câu hỏi vừa tạo, chèn đáp án rồi COMMIT (lỗi bất kỳ bước nào -> ROLLBACK) */
    int new_qid = (rc == SQLITE_DONE) ? (int)sqlite3_last_insert_rowid(db) : 0;
    if (new_qid <= 0 || insert_question_answers(db, new_qid, q_type, opts, n_opts) != 0 || exec_sql(db, "COMMIT;") != 0) {
        exec_sql(db, "ROLLBACK;");
        reply_err(resp, resp_size, "DATABASE_ERROR", "Khong the luu cau hoi va dap an");
        return;
    }
    snprintf(resp, resp_size, "OK|CREATE_QUESTION|%d", new_qid);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "CREATE_QUESTION", "OK", "qid=%d type=%s", new_qid, q_type);
}

/**
 * @brief Xử lý lệnh UPDATE_QUESTION: cập nhật câu hỏi (chỉ tác giả) và thay mới toàn bộ đáp án.
 * @param db               Kết nối SQLite.
 * @param client           Phiên kết nối của GV.
 * @param question_id_str  Chuỗi mã câu hỏi cần sửa.
 * @param chapter_id_str   Chuỗi mã chương mới.
 * @param q_type           Dạng câu hỏi mới (cho phép đổi từ trắc nghiệm sang điền ngắn và ngược lại).
 * @param difficulty       Mức độ khó mới.
 * @param content          Nội dung câu hỏi mới.
 * @param answers_payload  Chuỗi đáp án mới.
 * @param image_name       Tên file ảnh mới (rỗng/NULL để gỡ ảnh).
 * @param resp             Bộ đệm ghi phản hồi ("OK|UPDATE_QUESTION|<qid>").
 * @param resp_size        Dung lượng bộ đệm resp.
 */
void manager_handle_update_question(sqlite3 *db, ClientSession *client, const char *question_id_str,
                                    const char *chapter_id_str, const char *q_type, const char *difficulty,
                                    const char *content, const char *answers_payload, const char *image_name,
                                    char *resp, size_t resp_size) {
    if (!guard_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra ID, quyền tác giả và tính hợp lệ của dữ liệu mới */
    int qid = 0, chapter_id = 0;
    if (parse_non_neg_int(question_id_str, &qid) != 0 || qid <= 0) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Ma cau hoi khong hop le");
        return;
    }
    if (!require_question_owner(db, qid, client->user_id, resp, resp_size)) return;

    ParsedOption opts[MAX_QUESTION_OPTIONS];
    int n_opts = validate_and_prepare_question(db, client->user_id, chapter_id_str, q_type, difficulty,
                                               content, answers_payload, &chapter_id, opts, resp, resp_size);
    if (n_opts <= 0) return;

    /* Bước 2: Mở Transaction và cập nhật thông tin chính ở bảng questions */
    if (exec_sql(db, "BEGIN IMMEDIATE;") != 0) { reply_err(resp, resp_size, "DATABASE_ERROR", "Loi mo transaction"); return; }
    const char *sql =
        "UPDATE questions SET chapter_id=?, content=?, question_type=?, difficulty=?, image_name=NULLIF(?, '') "
        "WHERE question_id=? AND created_by=?;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        exec_sql(db, "ROLLBACK;");
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi cap nhat cau hoi");
        return;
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

    /* Bước 3: Xóa sạch đáp án cũ ở CẢ 2 bảng (tránh sót đáp án rác khi GV đổi dạng câu hỏi)
     *         rồi chèn bộ đáp án mới và COMMIT */
    if (rc != SQLITE_DONE ||
        exec_by_qid(db, "DELETE FROM question_options WHERE question_id=?;", qid) != 0 ||
        exec_by_qid(db, "DELETE FROM question_short_answers WHERE question_id=?;", qid) != 0 ||
        insert_question_answers(db, qid, q_type, opts, n_opts) != 0 ||
        exec_sql(db, "COMMIT;") != 0) {
        exec_sql(db, "ROLLBACK;");
        reply_err(resp, resp_size, "DATABASE_ERROR", "Khong the cap nhat cau hoi");
        return;
    }
    snprintf(resp, resp_size, "OK|UPDATE_QUESTION|%d", qid);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "UPDATE_QUESTION", "OK", "qid=%d", qid);
}

/**
 * @brief Xử lý lệnh DELETE_QUESTION: xóa câu hỏi (chỉ tác giả).
 *        Ngữ cảnh thiết kế DB:
 *        - Đáp án con (question_options / question_short_answers) tự xóa theo ON DELETE CASCADE.
 *        - Nếu câu đã xuất hiện trong bài làm sinh viên (attempt_questions), SQLite tự chặn
 *          bằng ràng buộc ON DELETE RESTRICT để không làm mất lịch sử thi.
 * @param db               Kết nối SQLite.
 * @param client           Phiên kết nối của GV.
 * @param question_id_str  Chuỗi mã câu hỏi cần xóa.
 * @param resp             Bộ đệm ghi phản hồi ("OK|DELETE_QUESTION|<qid>" hoặc QUESTION_IN_USE).
 * @param resp_size        Dung lượng bộ đệm resp.
 */
void manager_handle_delete_question(sqlite3 *db, ClientSession *client, const char *question_id_str,
                                    char *resp, size_t resp_size) {
    if (!guard_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra ID và xác nhận quyền tác giả */
    int qid = 0;
    if (parse_non_neg_int(question_id_str, &qid) != 0 || qid <= 0) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Ma cau hoi khong hop le");
        return;
    }
    if (!require_question_owner(db, qid, client->user_id, resp, resp_size)) return;

    /* Bước 2: Thực thi DELETE (kèm điều kiện created_by để bảo vệ kép) */
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, "DELETE FROM questions WHERE question_id=? AND created_by=?;", -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi chuan bi xoa cau hoi");
        return;
    }
    sqlite3_bind_int(stmt, 1, qid);
    sqlite3_bind_int(stmt, 2, client->user_id);
    int rc = sqlite3_step(stmt);
    int errcode = sqlite3_extended_errcode(db);
    sqlite3_finalize(stmt);

    if (rc != SQLITE_DONE) {
        if ((errcode & 0xFF) == SQLITE_CONSTRAINT)
            reply_err(resp, resp_size, "QUESTION_IN_USE", "Cau hoi da duoc su dung trong bai thi, khong the xoa");
        else
            reply_err(resp, resp_size, "DATABASE_ERROR", "Khong the xoa cau hoi");
        return;
    }
    snprintf(resp, resp_size, "OK|DELETE_QUESTION|%d", qid);
    loggerWrite(LOG_INFO, "BANK", client->fd, client->user_id, "DELETE_QUESTION", "OK", "qid=%d", qid);
}

/* ============================================================================
 * PHẦN 5: QUẢN LÝ ĐỀ THI VÀ MỞ / ĐIỀU KHIỂN CA THI (KÍP THI)
 * ============================================================================ */

/**
 * @brief Kiểm tra và loại bỏ trùng lặp danh sách mã chương (ví dụ "1,2,1" -> "1,2").
 *        Đảm bảo mọi chương được chọn đều thực sự thuộc course_id đang tạo đề.
 * @param db         Kết nối SQLite.
 * @param course_id  ID môn học của đề thi.
 * @param raw_ids    Chuỗi đầu vào ("" hoặc "all" nghĩa là lấy cả môn).
 * @param clean_out  Bộ đệm nhận chuỗi sạch sau chuẩn hóa (rỗng = cả môn).
 * @param out_size   Dung lượng bộ đệm clean_out.
 * @return int       0 nếu hợp lệ, -1 nếu có ID sai định dạng hoặc không thuộc môn học.
 */
static int validate_chapter_ids(sqlite3 *db, int course_id, const char *raw_ids,
                                char *clean_out, size_t out_size) {
    if (!clean_out || out_size == 0) return -1;
    clean_out[0] = '\0';
    if (!raw_ids || !*raw_ids || !strcmp(raw_ids, "all")) return 0;

    char buf[512];
    strncpy(buf, raw_ids, sizeof(buf) - 1);
    buf[sizeof(buf) - 1] = '\0';

    char *items[MAX_CHAPTER_IDS];
    int n_items = split_inplace(buf, ',', items, MAX_CHAPTER_IDS);
    int seen[MAX_CHAPTER_IDS]; /* Lưu các ID đã duyệt để phát hiện và bỏ qua ID trùng */
    int n_seen = 0;
    size_t offset = 0;

    for (int i = 0; i < n_items; i++) {
        int ch_id = 0, is_dup = 0;
        if (parse_non_neg_int(items[i], &ch_id) != 0 || ch_id <= 0) return -1;
        for (int j = 0; j < n_seen; j++)
            if (seen[j] == ch_id) { is_dup = 1; break; }
        if (is_dup) continue;

        if (db_exists_2(db, "SELECT 1 FROM chapters WHERE chapter_id=? AND course_id=? LIMIT 1;",
                        ch_id, course_id) != 1) return -1;
        if (n_seen < MAX_CHAPTER_IDS) seen[n_seen++] = ch_id;
        int w = snprintf(clean_out + offset, out_size - offset, "%s%d", offset ? "," : "", ch_id);
        if (w < 0 || (size_t)w >= out_size - offset) return -1;
        offset += (size_t)w;
    }
    return 0;
}

/**
 * @brief Đếm số câu hỏi hiện có trong kho theo môn, phạm vi chương và độ khó.
 *        Mẹo SQL: instr(','||?2||',', ','||ch.chapter_id||',') > 0 bọc dấu phẩy ở cả 2 đầu
 *        (thành ",1,2,12," và tìm ",1,") để ID '1' không bị khớp nhầm vào '12' hay '21'.
 * @param db           Kết nối SQLite.
 * @param course_id    ID môn học.
 * @param chapter_ids  Chuỗi ID chương phân cách bằng ',' (rỗng = cả môn).
 * @param difficulty   Mức độ khó cần đếm (rỗng = mọi mức).
 * @return int         Số lượng câu hỏi phù hợp, hoặc -1 nếu lỗi DB.
 */
static int count_scoped_questions(sqlite3 *db, int course_id,
                                  const char *chapter_ids, const char *difficulty) {
    const char *ch_f = (chapter_ids && *chapter_ids) ? chapter_ids : "";
    const char *df_f = (difficulty && *difficulty) ? difficulty : "";
    const char *sql =
        "SELECT COUNT(*) FROM questions q JOIN chapters ch ON ch.chapter_id=q.chapter_id "
        "WHERE ch.course_id=?1 AND (?2='' OR instr(','||?2||',', ','||ch.chapter_id||',')>0) "
        "  AND (?3='' OR q.difficulty=?3);";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) return -1;
    sqlite3_bind_int(stmt, 1, course_id);
    sqlite3_bind_text(stmt, 2, ch_f, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 3, df_f, -1, SQLITE_STATIC);
    int cnt = (sqlite3_step(stmt) == SQLITE_ROW) ? sqlite3_column_int(stmt, 0) : -1;
    sqlite3_finalize(stmt);
    return cnt;
}

/**
 * @brief Xử lý lệnh LIST_EXAMS: liệt kê các đề thi thuộc môn GV phụ trách.
 *        Tương thích ngược: 8 cột đầu giữ nguyên định dạng cũ, các cột mới (mode,
 *        chapter_ids, số câu từng độ khó, balance_chapters, tên chương) nối ở phía sau.
 * @param db             Kết nối SQLite.
 * @param client         Phiên kết nối của GV.
 * @param course_id_str  Mã môn học lọc ("0" = lấy tất cả môn GV phụ trách).
 * @param resp           Bộ đệm ghi phản hồi ("OK|EXAMS|...").
 * @param resp_size      Dung lượng bộ đệm resp.
 */
void manager_handle_list_exams(sqlite3 *db, ClientSession *client, const char *course_id_str,
                               char *resp, size_t resp_size) {
    if (!guard_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra mã môn học lọc */
    int course_id = 0;
    if (parse_non_neg_int(course_id_str, &course_id) != 0) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Ma mon hoc khong hop le");
        return;
    }

    /* Bước 2: Truy vấn đề thi kèm tổng số câu khả dụng trong phạm vi và tên các chương */
    const char *sql =
        "SELECT e.exam_id, e.course_id, c.course_name, e.title, e.duration_minute, e.question_count, e.status, "
        "  (SELECT COUNT(*) FROM questions q JOIN chapters ch ON ch.chapter_id=q.chapter_id "
        "   WHERE ch.course_id=e.course_id AND (e.chapter_ids='' OR instr(','||e.chapter_ids||',', ','||ch.chapter_id||',')>0)), "
        "  e.mode, e.chapter_ids, e.easy_count, e.medium_count, e.hard_count, e.very_hard_count, e.balance_chapters, "
        "  coalesce((SELECT group_concat(ch.title, ', ') FROM chapters ch WHERE ch.course_id=e.course_id "
        "            AND e.chapter_ids!='' AND instr(','||e.chapter_ids||',', ','||ch.chapter_id||',')>0), '') "
        "FROM exams e JOIN courses c ON c.course_id=e.course_id JOIN teacher_courses tc ON tc.course_id=c.course_id "
        "WHERE tc.teacher_id=? AND (?=0 OR e.course_id=?) ORDER BY e.exam_id DESC;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi tai danh sach de thi");
        return;
    }
    sqlite3_bind_int(stmt, 1, client->user_id);
    sqlite3_bind_int(stmt, 2, course_id);
    sqlite3_bind_int(stmt, 3, course_id);

    /* Bước 3: Làm sạch chuỗi và đóng gói 16 trường cho mỗi đề thi */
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
                         "%s%d~%d~%s~%s~%d~%d~%s~%d~%s~%s~%d~%d~%d~%d~%d~%s", first ? "" : ";",
                         sqlite3_column_int(stmt, 0), sqlite3_column_int(stmt, 1), cname, title,
                         sqlite3_column_int(stmt, 4), sqlite3_column_int(stmt, 5), st ? st : "draft",
                         sqlite3_column_int(stmt, 7), mode ? mode : "official", ch_ids,
                         sqlite3_column_int(stmt, 10), sqlite3_column_int(stmt, 11),
                         sqlite3_column_int(stmt, 12), sqlite3_column_int(stmt, 13),
                         sqlite3_column_int(stmt, 14), ch_names);
        if (w < 0 || (size_t)w >= resp_size - offset) break;
        offset += (size_t)w;
        first = 0;
        count++;
    }
    sqlite3_finalize(stmt);
    loggerWrite(LOG_INFO, "EXAM", client->fd, client->user_id, "LIST_EXAMS", "OK", "rows=%d", count);
}

/**
 * @brief Xử lý lệnh CREATE_EXAM bản đầy đủ (13 trường).
 *        Ngữ cảnh thiết kế: đề thi CHỈ lưu "công thức bốc câu" (phạm vi chương, tổng câu,
 *        chỉ tiêu độ khó, cờ chia đều), KHÔNG gắn cứng danh sách câu hỏi. Nhờ vậy mỗi kíp
 *        và mỗi lượt luyện tập đều bốc được bộ câu ngẫu nhiên mới qua pick_questions_for_attempt().
 * @param db               Kết nối SQLite.
 * @param client           Phiên kết nối của GV.
 * @param course_id_str    Mã môn học.
 * @param title            Tiêu đề đề thi.
 * @param duration_str     Thời lượng (phút). Đề practice luôn bị ép về 0 (không giới hạn).
 * @param q_count_str      Tổng số câu hỏi (> 0).
 * @param status           "draft" (nháp, chưa kiểm kho) hoặc "published" (bắt buộc kho đủ câu).
 * @param mode             "official" (thi thật) hoặc "practice" (luyện tập).
 * @param chapter_ids_str  Danh sách chương phân cách bằng ',' (rỗng / "all" = cả môn).
 * @param easy_str         Số câu Dễ mong muốn (tùy chọn).
 * @param medium_str       Số câu Trung bình mong muốn (tùy chọn).
 * @param hard_str         Số câu Khó mong muốn (tùy chọn).
 * @param very_hard_str    Số câu Cực khó mong muốn (tùy chọn).
 * @param balance_str      "1" để chia đều phần câu còn lại giữa các chương, "0" để bốc ngẫu nhiên tự do.
 * @param resp             Bộ đệm ghi phản hồi ("OK|CREATE_EXAM|<exam_id>").
 * @param resp_size        Dung lượng bộ đệm resp.
 */
void manager_handle_create_exam_ex(sqlite3 *db, ClientSession *client, const char *course_id_str,
                                   const char *title, const char *duration_str, const char *q_count_str,
                                   const char *status, const char *mode, const char *chapter_ids_str,
                                   const char *easy_str, const char *medium_str, const char *hard_str,
                                   const char *very_hard_str, const char *balance_str,
                                   char *resp, size_t resp_size) {
    if (!guard_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra chế độ đề (practice ép duration = 0, official bắt buộc > 0) và tham số cơ bản */
    const char *exam_mode = (mode && *mode) ? mode : "official";
    int is_practice = !strcmp(exam_mode, "practice");
    if (strcmp(exam_mode, "official") && !is_practice) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Che do de thi phai la official hoac practice");
        return;
    }

    int course_id = 0, duration = 0, q_count = 0;
    if (parse_non_neg_int(course_id_str, &course_id) != 0 || course_id <= 0 ||
        parse_non_neg_int(duration_str, &duration) != 0 ||
        parse_non_neg_int(q_count_str, &q_count) != 0 || q_count <= 0) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Mon hoc va so cau hoi phai hop le");
        return;
    }
    if (!is_practice && duration <= 0) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "De thi that bat buoc thoi luong lon hon 0 phut");
        return;
    }
    if (is_practice) duration = 0; /* Đề luyện tập không áp dụng giới hạn thời gian */
    if (!title || !*title || has_forbidden_chars(title)) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Tieu de de thi khong hop le");
        return;
    }
    if (!status || (strcmp(status, "draft") && strcmp(status, "published"))) {
        reply_err(resp, resp_size, "INVALID_STATUS", "Trang thai de thi chi chap nhan draft hoac published");
        return;
    }

    /* Bước 2: Kiểm tra chỉ tiêu phân bổ theo độ khó (tổng các mức không được vượt quá q_count) */
    int easy = 0, medium = 0, hard = 0, very_hard = 0, balance = 0;
    if (parse_opt_int(easy_str, &easy) != 0 || parse_opt_int(medium_str, &medium) != 0 ||
        parse_opt_int(hard_str, &hard) != 0 || parse_opt_int(very_hard_str, &very_hard) != 0 ||
        parse_opt_int(balance_str, &balance) != 0 || (balance != 0 && balance != 1)) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Cau hinh phan bo cau hoi khong hop le");
        return;
    }
    int diff_sum = easy + medium + hard + very_hard;
    if (diff_sum > q_count) {
        snprintf(resp, resp_size,
                 "ERR|INVALID_PARAMS|Tong so cau theo do kho (%d) vuot qua tong so cau cua de (%d)",
                 diff_sum, q_count);
        return;
    }

    /* Bước 3: Kiểm tra GV phụ trách môn học và chuẩn hóa danh sách chương đã chọn */
    int own = db_exists_2(db, "SELECT 1 FROM teacher_courses WHERE course_id=? AND teacher_id=? LIMIT 1;",
                          course_id, client->user_id);
    if (own < 0) { reply_err(resp, resp_size, "DATABASE_ERROR", "Loi kiem tra quyen mon hoc"); return; }
    if (own == 0) { reply_err(resp, resp_size, "FORBIDDEN", "Ban khong duoc phan cong mon hoc nay"); return; }

    char clean_chapters[512] = {0};
    if (validate_chapter_ids(db, course_id, chapter_ids_str, clean_chapters, sizeof(clean_chapters)) != 0) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Danh sach chuong duoc chon khong thuoc mon hoc nay");
        return;
    }

    /* Bước 4: Chỉ kiểm tra kho khi XUẤT BẢN ('published'); bản nháp ('draft') được lưu tạm
     *         kể cả khi GV chưa soạn đủ ngân hàng câu hỏi. */
    if (!strcmp(status, "published")) {
        int avail = count_scoped_questions(db, course_id, clean_chapters, "");
        if (avail < 0) { reply_err(resp, resp_size, "DATABASE_ERROR", "Loi dem cau hoi ngan hang"); return; }
        if (avail < q_count) {
            snprintf(resp, resp_size,
                     "ERR|INSUFFICIENT_QUESTIONS|Pham vi da chon moi co %d cau hoi (de can %d cau)",
                     avail, q_count);
            return;
        }
        /* Duyệt lần lượt 4 mức độ khó để đảm bảo mức nào có yêu cầu thì kho đều đủ câu */
        const char *keys[4]  = {"easy", "medium", "hard", "very_hard"};
        const char *names[4] = {"De", "Trung binh", "Kho", "Cuc kho"};
        int reqs[4]          = {easy, medium, hard, very_hard};
        for (int i = 0; i < 4; i++) {
            if (reqs[i] <= 0) continue;
            int d_avail = count_scoped_questions(db, course_id, clean_chapters, keys[i]);
            if (d_avail < 0) { reply_err(resp, resp_size, "DATABASE_ERROR", "Loi dem cau hoi theo do kho"); return; }
            if (d_avail < reqs[i]) {
                snprintf(resp, resp_size, "ERR|INSUFFICIENT_QUESTIONS|Muc %s chi co %d cau (yeu cau %d cau)",
                         names[i], d_avail, reqs[i]);
                return;
            }
        }
    }

    /* Bước 5: Lưu công thức đề thi vào bảng exams */
    const char *sql =
        "INSERT INTO exams (course_id, created_by, title, duration_minute, question_count, status, "
        "  mode, chapter_ids, easy_count, medium_count, hard_count, very_hard_count, balance_chapters) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi tao de thi");
        return;
    }
    sqlite3_bind_int(stmt, 1, course_id);
    sqlite3_bind_int(stmt, 2, client->user_id);
    sqlite3_bind_text(stmt, 3, title, -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(stmt, 4, duration);
    sqlite3_bind_int(stmt, 5, q_count);
    sqlite3_bind_text(stmt, 6, status, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 7, exam_mode, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 8, clean_chapters, -1, SQLITE_TRANSIENT);
    sqlite3_bind_int(stmt, 9, easy);
    sqlite3_bind_int(stmt, 10, medium);
    sqlite3_bind_int(stmt, 11, hard);
    sqlite3_bind_int(stmt, 12, very_hard);
    sqlite3_bind_int(stmt, 13, balance);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE) { reply_err(resp, resp_size, "DATABASE_ERROR", "Khong the luu de thi moi"); return; }

    long long exam_id = (long long)sqlite3_last_insert_rowid(db);
    snprintf(resp, resp_size, "OK|CREATE_EXAM|%lld", exam_id);
    loggerWrite(LOG_INFO, "EXAM", client->fd, client->user_id, "CREATE_EXAM", "OK", "eid=%lld mode=%s", exam_id, exam_mode);
}

/**
 * @brief Phiên bản cũ (5 tham số) của CREATE_EXAM, giữ lại để tương thích ngược với test/client cũ.
 *        Chuyển tiếp sang manager_handle_create_exam_ex với chế độ mặc định official và cả môn.
 */
void manager_handle_create_exam(sqlite3 *db, ClientSession *client, const char *course_id_str,
                                const char *title, const char *duration_str, const char *q_count_str,
                                const char *status, char *resp, size_t resp_size) {
    manager_handle_create_exam_ex(db, client, course_id_str, title, duration_str, q_count_str, status,
                                  "official", "", "0", "0", "0", "0", "0", resp, resp_size);
}

/**
 * @brief Xử lý lệnh LIST_MY_SESSIONS: liệt kê các ca thi trong những phòng GV quản lý.
 *        Nối thêm cột room_type ("official"/"practice") ở cuối để UI phân biệt hiển thị giờ thi.
 * @param db           Kết nối SQLite.
 * @param client       Phiên kết nối của GV.
 * @param room_id_str  Mã phòng lọc ("0" = lấy tất cả phòng GV quản lý).
 * @param resp         Bộ đệm ghi phản hồi ("OK|SESSIONS|...").
 * @param resp_size    Dung lượng bộ đệm resp.
 */
void manager_handle_list_sessions(sqlite3 *db, ClientSession *client, const char *room_id_str,
                                  char *resp, size_t resp_size) {
    if (!guard_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra room_id lọc */
    int room_id = 0;
    if (parse_non_neg_int(room_id_str, &room_id) != 0) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Ma phong thi khong hop le");
        return;
    }

    /* Bước 2: Join 4 bảng để lấy đầy đủ tên phòng, tên đề, tên môn và loại phòng */
    const char *sql =
        "SELECT s.session_id, r.room_id, r.room_code, r.room_name, e.exam_id, e.title, "
        "  c.course_name, s.session_name, s.start_time, s.end_time, s.status, r.type "
        "FROM sessions s JOIN exam_rooms r ON r.room_id=s.room_id "
        "JOIN exams e ON e.exam_id=s.exam_id JOIN courses c ON c.course_id=e.course_id "
        "WHERE r.managed_by=? AND (?=0 OR r.room_id=?) ORDER BY s.session_id DESC;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi tai danh sach ca thi");
        return;
    }
    sqlite3_bind_int(stmt, 1, client->user_id);
    sqlite3_bind_int(stmt, 2, room_id);
    sqlite3_bind_int(stmt, 3, room_id);

    /* Bước 3: Làm sạch chuỗi và đóng gói 12 trường cho mỗi ca thi */
    size_t offset = (size_t)snprintf(resp, resp_size, "OK|SESSIONS|");
    int first = 1, count = 0;
    while (sqlite3_step(stmt) == SQLITE_ROW) {
        char rcode[64], rname[128], etitle[256], cname[128], sname[256];
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 2), rcode, sizeof(rcode));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 3), rname, sizeof(rname));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 5), etitle, sizeof(etitle));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 6), cname, sizeof(cname));
        sanitize_wire_text((const char *)sqlite3_column_text(stmt, 7), sname, sizeof(sname));
        const char *st = (const char *)sqlite3_column_text(stmt, 8);
        const char *en = (const char *)sqlite3_column_text(stmt, 9);
        const char *status = (const char *)sqlite3_column_text(stmt, 10);
        const char *rtype = (const char *)sqlite3_column_text(stmt, 11);
        int w = snprintf(resp + offset, resp_size - offset,
                         "%s%d~%d~%s~%s~%d~%s~%s~%s~%s~%s~%s~%s", first ? "" : ";",
                         sqlite3_column_int(stmt, 0), sqlite3_column_int(stmt, 1), rcode, rname,
                         sqlite3_column_int(stmt, 4), etitle, cname, sname,
                         st ? st : "", en ? en : "", status ? status : "", rtype ? rtype : "official");
        if (w < 0 || (size_t)w >= resp_size - offset) break;
        offset += (size_t)w;
        first = 0;
        count++;
    }
    sqlite3_finalize(stmt);
    loggerWrite(LOG_INFO, "SESSION", client->fd, client->user_id, "LIST_MY_SESSIONS", "OK", "rows=%d", count);
}

/**
 * @brief Xử lý lệnh CREATE_SESSION: tạo ca thi (kíp thi) mới ở trạng thái 'scheduled'.
 *        Ngữ cảnh thiết kế:
 *        - Phòng thi thật ('official'): bắt buộc khung giờ mở/đóng hợp lệ, chỉ nhận đề 'official'.
 *        - Phòng luyện tập ('practice'): bỏ qua lịch mở/đóng (lưu chuỗi rỗng), chỉ nhận đề 'practice'.
 * @param db            Kết nối SQLite.
 * @param client        Phiên kết nối của GV.
 * @param room_id_str   Mã phòng thi (phải do GV quản lý).
 * @param exam_id_str   Mã đề thi (phải published và cùng chế độ với phòng).
 * @param session_name  Tên ca thi/kíp thi.
 * @param start_time    Giờ mở ("YYYY-MM-DD HH:MM:SS" với official; bỏ qua với practice).
 * @param end_time      Giờ đóng ("YYYY-MM-DD HH:MM:SS" với official; bỏ qua với practice).
 * @param resp          Bộ đệm ghi phản hồi ("OK|CREATE_SESSION|<sid>").
 * @param resp_size     Dung lượng bộ đệm resp.
 */
void manager_handle_create_session(sqlite3 *db, ClientSession *client, const char *room_id_str,
                                   const char *exam_id_str, const char *session_name,
                                   const char *start_time, const char *end_time,
                                   char *resp, size_t resp_size) {
    if (!guard_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra room_id, exam_id và tên ca thi */
    int room_id = 0, exam_id = 0;
    if (parse_non_neg_int(room_id_str, &room_id) != 0 || room_id <= 0 ||
        parse_non_neg_int(exam_id_str, &exam_id) != 0 || exam_id <= 0) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Ma phong va ma de thi phai la so duong");
        return;
    }
    if (!session_name || !*session_name || has_forbidden_chars(session_name)) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Ten ca thi khong hop le");
        return;
    }

    /* Bước 2: Đọc quyền quản lý phòng và loại phòng (official hay practice) */
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, "SELECT managed_by, type FROM exam_rooms WHERE room_id=? LIMIT 1;", -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi kiem tra phong thi");
        return;
    }
    sqlite3_bind_int(stmt, 1, room_id);
    int rc = sqlite3_step(stmt), owner_id = -1;
    char room_type[16] = {0};
    if (rc == SQLITE_ROW) { owner_id = sqlite3_column_int(stmt, 0); copy_col_text(stmt, 1, room_type, sizeof(room_type)); }
    sqlite3_finalize(stmt);

    if (rc == SQLITE_DONE) { reply_err(resp, resp_size, "FORBIDDEN", "Ban khong quan ly phong thi nay"); return; }
    if (rc != SQLITE_ROW) { reply_err(resp, resp_size, "DATABASE_ERROR", "Loi truy van phong thi"); return; }
    if (owner_id != client->user_id) { reply_err(resp, resp_size, "FORBIDDEN", "Ban khong quan ly phong thi nay"); return; }

    /* Nếu là thi thật -> bắt buộc start_time < end_time. Nếu luyện tập -> lưu rỗng "" */
    int is_practice = !strcmp(room_type, "practice");
    const char *save_start = "", *save_end = "";
    if (!is_practice) {
        if (!is_valid_timestamp(start_time) || !is_valid_timestamp(end_time) || strcmp(start_time, end_time) >= 0) {
            reply_err(resp, resp_size, "INVALID_TIME_RANGE",
                      "Thoi gian phai theo dinh dang YYYY-MM-DD HH:MM:SS va bat dau truoc ket thuc");
            return;
        }
        save_start = start_time;
        save_end = end_time;
    }

    /* Bước 3: Kiểm tra đề thi thuộc môn GV phụ trách, đã published và khớp chế độ với phòng */
    const char *e_sql =
        "SELECT e.status, e.mode FROM exams e JOIN teacher_courses tc ON tc.course_id=e.course_id "
        "WHERE e.exam_id=? AND tc.teacher_id=? LIMIT 1;";
    if (sqlite3_prepare_v2(db, e_sql, -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi kiem tra de thi");
        return;
    }
    sqlite3_bind_int(stmt, 1, exam_id);
    sqlite3_bind_int(stmt, 2, client->user_id);
    rc = sqlite3_step(stmt);
    char ex_status[32] = {0}, ex_mode[32] = {0};
    if (rc == SQLITE_ROW) {
        copy_col_text(stmt, 0, ex_status, sizeof(ex_status));
        copy_col_text(stmt, 1, ex_mode, sizeof(ex_mode));
    }
    sqlite3_finalize(stmt);

    if (rc == SQLITE_DONE) {
        reply_err(resp, resp_size, "EXAM_NOT_FOUND", "De thi khong ton tai hoac khong thuoc mon ban phu trach");
        return;
    }
    if (rc != SQLITE_ROW) { reply_err(resp, resp_size, "DATABASE_ERROR", "Loi truy van de thi"); return; }
    if (strcmp(ex_status, "published")) {
        reply_err(resp, resp_size, "EXAM_NOT_PUBLISHED", "Chi co the gan de thi o trang thai published vao ca thi");
        return;
    }
    if (strcmp(ex_mode, room_type)) {
        reply_err(resp, resp_size, "MODE_MISMATCH",
                  is_practice ? "Phong luyen tap chi nhan de thi che do luyen tap"
                              : "Phong thi that chi nhan de thi che do thi that");
        return;
    }

    /* Bước 4: Lưu ca thi mới ở trạng thái 'scheduled' (chờ GV bấm Mở thi -> 'running') */
    const char *ins =
        "INSERT INTO sessions (room_id, exam_id, session_name, start_time, end_time, status) "
        "VALUES (?, ?, ?, ?, ?, 'scheduled');";
    if (sqlite3_prepare_v2(db, ins, -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi tao ca thi");
        return;
    }
    sqlite3_bind_int(stmt, 1, room_id);
    sqlite3_bind_int(stmt, 2, exam_id);
    sqlite3_bind_text(stmt, 3, session_name, -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(stmt, 4, save_start, -1, SQLITE_TRANSIENT);
    sqlite3_bind_text(stmt, 5, save_end, -1, SQLITE_TRANSIENT);
    rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE) { reply_err(resp, resp_size, "DATABASE_ERROR", "Khong the tao ca thi"); return; }

    long long sid = (long long)sqlite3_last_insert_rowid(db);
    snprintf(resp, resp_size, "OK|CREATE_SESSION|%lld", sid);
    loggerWrite(LOG_INFO, "SESSION", client->fd, client->user_id, "CREATE_SESSION", "OK",
                "sid=%lld room=%d type=%s", sid, room_id, room_type);
}

/**
 * @brief Xử lý lệnh UPDATE_SESSION_STATUS: điều khiển vòng đời ca thi theo máy trạng thái.
 *        Quy tắc chuyển hợp lệ (ngăn mở lại ca đã kết thúc hoặc đã hủy):
 *          - scheduled -> running | cancelled
 *          - running   -> completed | cancelled
 * @param db              Kết nối SQLite.
 * @param client          Phiên kết nối của GV.
 * @param session_id_str  Mã ca thi cần đổi trạng thái.
 * @param new_status      Trạng thái đích ("running", "completed", hoặc "cancelled").
 * @param resp            Bộ đệm ghi phản hồi ("OK|UPDATE_SESSION_STATUS|<sid>|<status>").
 * @param resp_size       Dung lượng bộ đệm resp.
 */
void manager_handle_update_session_status(sqlite3 *db, ClientSession *client, const char *session_id_str,
                                          const char *new_status, char *resp, size_t resp_size) {
    if (!guard_teacher(db, client, resp, resp_size)) return;

    /* Bước 1: Kiểm tra session_id và trạng thái đích có nằm trong tập hợp lệ không */
    int sid = 0;
    if (parse_non_neg_int(session_id_str, &sid) != 0 || sid <= 0) {
        reply_err(resp, resp_size, "INVALID_PARAMS", "Ma ca thi khong hop le");
        return;
    }
    if (!new_status || (strcmp(new_status, "running") && strcmp(new_status, "completed") && strcmp(new_status, "cancelled"))) {
        reply_err(resp, resp_size, "INVALID_STATUS", "Trang thai dich phai la running, completed hoac cancelled");
        return;
    }

    /* Bước 2: Đọc trạng thái hiện tại và người quản lý phòng chứa ca thi */
    const char *q_sql =
        "SELECT s.status, r.managed_by FROM sessions s JOIN exam_rooms r ON r.room_id=s.room_id "
        "WHERE s.session_id=? LIMIT 1;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, q_sql, -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi truy van ca thi");
        return;
    }
    sqlite3_bind_int(stmt, 1, sid);
    int rc = sqlite3_step(stmt), owner_id = -1;
    char cur_status[32] = {0};
    if (rc == SQLITE_ROW) { copy_col_text(stmt, 0, cur_status, sizeof(cur_status)); owner_id = sqlite3_column_int(stmt, 1); }
    sqlite3_finalize(stmt);

    if (rc == SQLITE_DONE) { reply_err(resp, resp_size, "SESSION_NOT_FOUND", "Khong tim thay ca thi"); return; }
    if (rc != SQLITE_ROW) { reply_err(resp, resp_size, "DATABASE_ERROR", "Loi doc trang thai ca thi"); return; }
    if (owner_id != client->user_id) {
        reply_err(resp, resp_size, "FORBIDDEN", "Chi giang vien quan ly phong moi duoc doi trang thai ca thi");
        return;
    }

    /* Bước 3: Kiểm tra chuyển trạng thái theo máy trạng thái đã quy định */
    int allow = (!strcmp(cur_status, "scheduled") && (!strcmp(new_status, "running") || !strcmp(new_status, "cancelled")))
             || (!strcmp(cur_status, "running")   && (!strcmp(new_status, "completed") || !strcmp(new_status, "cancelled")));
    if (!allow) {
        snprintf(resp, resp_size, "ERR|INVALID_TRANSITION|Khong the chuyen trang thai ca thi tu %s sang %s",
                 cur_status, new_status);
        return;
    }

    /* Bước 4: Ghi trạng thái mới vào bảng sessions */
    if (sqlite3_prepare_v2(db, "UPDATE sessions SET status=? WHERE session_id=?;", -1, &stmt, NULL) != SQLITE_OK) {
        reply_err(resp, resp_size, "DATABASE_ERROR", "Loi cap nhat ca thi");
        return;
    }
    sqlite3_bind_text(stmt, 1, new_status, -1, SQLITE_STATIC);
    sqlite3_bind_int(stmt, 2, sid);
    rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc != SQLITE_DONE) { reply_err(resp, resp_size, "DATABASE_ERROR", "Khong the cap nhat trang thai ca thi"); return; }

    snprintf(resp, resp_size, "OK|UPDATE_SESSION_STATUS|%d|%s", sid, new_status);
    loggerWrite(LOG_INFO, "SESSION", client->fd, client->user_id, "UPDATE_SESSION_STATUS", "OK",
                "sid=%d %s->%s", sid, cur_status, new_status);
}
