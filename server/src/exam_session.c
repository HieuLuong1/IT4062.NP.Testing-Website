/*
 * =============================================================================
 * File: server/src/exam_session.c
 * Mục đích: Xử lý Phiên làm bài trực tuyến, Đồng bộ thời gian, Chống gian lận,
 *           Chấm điểm và Thống kê kết quả thi.
 * =============================================================================
 *
 * LUỒNG PHỐI HỢP (DATA FLOW):
 *   Đầu vào:
 *     1. Các lệnh từ Sinh viên trong lúc thi (Vào phòng, Chọn đáp án, Chuyển cửa sổ, Nộp bài).
 *     2. Nhịp kiểm tra thời gian định kỳ (Timer Tick mỗi giây) gọi từ vòng lặp main.c.
 *   Xử lý :
 *     - Lưu vết bài làm tức thì vào SQLite (đảm bảo rớt mạng vào lại không mất bài).
 *     - Kiểm tra các điều kiện thời gian (luật 2/3 giờ) và số lần vi phạm (luật 3 lần).
 *   Đầu ra :
 *     - Gửi đề thi, xác nhận lưu đáp án, kết quả điểm (hoặc thống kê) về Client.
 *     - Gửi bản tin Server Push (cảnh báo vi phạm, hết giờ tự động thu bài).
 *
 * GỢI Ý CÁC TÍNH NĂNG CẦN XỬ LÝ:
 * 1. Tham gia phòng thi & Bắt đầu làm bài (Chức năng 9 & 10):
 *    - Sinh viên nhập mã phòng 6 ký tự -> Kiểm tra phòng có tồn tại và đang mở không.
 *    - Khởi tạo bản ghi lượt làm bài (Attempt). Nếu sinh viên bị mất mạng kết nối lại
 *      khi chưa hết giờ, trả lại danh sách câu hỏi kèm các đáp án đã chọn trước đó
 *      và số giây còn lại.
 * 2. Lưu & Chỉnh sửa đáp án tức thì (Chức năng 11):
 *    - Mỗi khi sinh viên chọn hoặc thay đổi đáp án trên giao diện, Client gửi ngay
 *      bản tin về Server để cập nhật vào DB ( kèm thời gian thao tác nếu cần thống kê).
 * 3. Chống gian lận - Phát hiện chuyển cửa sổ (Chức năng 10 & 14):
 *    - Khi nhận bản tin báo mất tiêu điểm cửa sổ (Focus Lost / Alt+Tab) từ Client:
 *      + Tăng biến đếm số lần vi phạm của lượt thi đó và ghi Log.
 *      + Nếu vi phạm <= 3 lần: gửi thông báo nhắc nhở số lần còn lại.
 *      + Nếu vi phạm > 3 lần (lần thứ 4): **Cưỡng chế kết thúc bài thi ngay lập tức,
 *        hủy kết quả (0 điểm)** và gửi bản tin khóa màn hình làm bài về Client.
 * 4. Nộp bài & Kiểm tra điều kiện 2/3 thời gian (Chức năng 12):
 *    - Khi sinh viên bấm Nộp bài:
 *      + Nếu phòng ở chế độ **Thi thật (OFFICIAL)**: kiểm tra thời gian đã làm bài;
 *        chỉ cho phép nộp nếu đã trôi qua tối thiểu **2/3 tổng thời gian** của bài thi.
 *      + Nếu phòng ở chế độ **Luyện tập (PRACTICE)**: cho phép nộp bất cứ lúc nào.
 *    - Khi hết giờ làm bài (kiểm tra trong hàm Timer Tick gọi từ main.c):
 *      + Tự động chấm điểm dựa trên các đáp án đã lưu gần nhất và gửi bản tin
 *        `PUSH` thông báo hết giờ kèm điểm số về cho sinh viên.
 *    - Quy tắc hiển thị kết quả cho Sinh viên:
 *      + Chế độ **Thi thật**: Chỉ trả về tổng điểm đạt được, **KHÔNG** trả về đáp án
 *        đúng/sai chi tiết của từng câu.
 *      + Chế độ **Luyện tập**: Trả về tổng điểm kèm chi tiết đúng/sai từng câu.
 * 5. Thống kê bài làm của học sinh - Dành cho Giảng viên (Chức năng 13):
 *    - Tổng hợp bảng điểm và xếp hạng thí sinh trong phòng thi.
 *    - Tính các chỉ số phổ điểm: Điểm trung bình, Trung vị (Median), Cao nhất, Thấp nhất.
 *    - Thống kê theo từng câu hỏi: Tỷ lệ % trả lời đúng/sai và thời gian suy nghĩ
 *      trung bình của học sinh cho mỗi câu.
 * =============================================================================
 */

#include "../include/server.h"

#include "exam_session.h"
#include <errno.h>

/* Tạo phản hồi lỗi thống nhất. Nếu có transaction, caller rollback trước khi trả. */
static int attempt_error(char *reply, size_t capacity, const char *code) {
    if (reply && capacity) snprintf(reply, capacity, "ERR|%s\n", code);
    return -1;
}

/**
 * @brief Đếm số câu hỏi đã được bốc vào một lượt làm bài cụ thể.
 *        Dùng để biết sau mỗi bước bốc câu (độ khó / chia chương) còn thiếu bao nhiêu câu.
 * @param db          Kết nối SQLite đang mở.
 * @param attempt_id  ID lượt làm bài (dùng kiểu sqlite3_int64 khớp với ROWID của SQLite).
 * @return int        Số lượng câu đã gán trong attempt_questions, hoặc -1 nếu lỗi DB.
 */
static int count_attempt_questions(sqlite3 *db, sqlite3_int64 attempt_id) {
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, "SELECT COUNT(*) FROM attempt_questions WHERE attempt_id=?;", -1, &stmt, NULL) != SQLITE_OK) return -1;
    sqlite3_bind_int64(stmt, 1, attempt_id);
    int cnt = (sqlite3_step(stmt) == SQLITE_ROW) ? sqlite3_column_int(stmt, 0) : -1;
    sqlite3_finalize(stmt);
    return cnt;
}

/**
 * @brief Bốc ngẫu nhiên tối đa limit câu hỏi CHƯA CÓ trong lượt thi và ghi thẳng vào attempt_questions.
 *        Ngữ cảnh thiết kế: gọi ORDER BY random() ngay lúc tạo lượt nên mỗi sinh viên / mỗi lượt
 *        luyện tập nhận một bộ câu hỏi ngẫu nhiên riêng. Mệnh đề NOT IN đảm bảo không bốc trùng.
 * @param db                 Kết nối SQLite.
 * @param attempt_id         ID lượt làm bài cần thêm câu.
 * @param course_id          ID môn học của đề thi.
 * @param chapter_ids        Chuỗi danh sách chương cho phép dạng "1,2" (rỗng = cả môn).
 * @param diff_filter        Mức độ khó cần lọc (rỗng = mọi mức).
 * @param single_chapter_id  Nếu > 0 thì ép chỉ bốc trong đúng chương đó (dùng khi chia đều chương).
 * @param limit              Số câu tối đa muốn bốc ở lần gọi này.
 * @return int               0 nếu thành công, -1 nếu lỗi SQLite.
 */
static int insert_random_questions(sqlite3 *db, sqlite3_int64 attempt_id, int course_id,
                                   const char *chapter_ids, const char *diff_filter,
                                   int single_chapter_id, int limit) {
    if (limit <= 0) return 0;
    const char *ch_str = (chapter_ids && *chapter_ids) ? chapter_ids : "";
    const char *df_str = (diff_filter && *diff_filter) ? diff_filter : "";
    /* Mẹo SQL:
     *   - instr(','||?3||',', ','||ch.chapter_id||',') > 0: bọc dấu phẩy 2 đầu để ID '1' không khớp nhầm '12'.
     *   - NOT IN (...): bỏ qua các câu đã bốc ở bước trước (tránh trùng câu trong 1 lượt).
     *   - INSERT OR IGNORE: lớp bảo vệ phụ nếu có trùng khóa chính. */
    const char *sql =
        "INSERT OR IGNORE INTO attempt_questions(attempt_id, question_id) "
        "SELECT ?1, q.question_id FROM questions q JOIN chapters ch ON ch.chapter_id=q.chapter_id "
        "WHERE ch.course_id=?2 AND (?3='' OR instr(','||?3||',', ','||ch.chapter_id||',')>0) "
        "  AND (?4='' OR q.difficulty=?4) AND (?5=0 OR ch.chapter_id=?5) "
        "  AND q.question_id NOT IN (SELECT question_id FROM attempt_questions WHERE attempt_id=?1) "
        "ORDER BY random() LIMIT ?6;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) return -1;
    sqlite3_bind_int64(stmt, 1, attempt_id);
    sqlite3_bind_int(stmt, 2, course_id);
    sqlite3_bind_text(stmt, 3, ch_str, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 4, df_str, -1, SQLITE_STATIC);
    sqlite3_bind_int(stmt, 5, single_chapter_id);
    sqlite3_bind_int(stmt, 6, limit);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    return rc == SQLITE_DONE ? 0 : -1;
}

/**
 * @brief Chia đều số câu còn thiếu (remaining) cho các chương nằm trong phạm vi đề thi.
 *        Ví dụ: remaining = 10, n_ch = 3 -> base = 3, extra = 1 -> chương đầu lấy 4 câu, 2 chương sau mỗi chương 3 câu.
 * @param db           Kết nối SQLite.
 * @param attempt_id   ID lượt làm bài.
 * @param course_id    ID môn học.
 * @param chapter_ids  Chuỗi ID chương được chọn (rỗng = tất cả chương của môn).
 * @param remaining    Số câu còn thiếu sau khi bốc theo độ khó.
 * @return int         0 nếu thành công, -1 nếu lỗi SQLite.
 */
static int pick_balanced_by_chapters(sqlite3 *db, sqlite3_int64 attempt_id, int course_id,
                                     const char *chapter_ids, int remaining) {
    if (remaining <= 0) return 0;

    /* Bước 1: Lấy danh sách ID các chương hợp lệ thuộc phạm vi đề */
    const char *ch_str = (chapter_ids && *chapter_ids) ? chapter_ids : "";
    const char *ch_sql =
        "SELECT chapter_id FROM chapters WHERE course_id=?1 "
        "  AND (?2='' OR instr(','||?2||',', ','||chapter_id||',')>0) ORDER BY chapter_id;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, ch_sql, -1, &stmt, NULL) != SQLITE_OK) return -1;
    sqlite3_bind_int(stmt, 1, course_id);
    sqlite3_bind_text(stmt, 2, ch_str, -1, SQLITE_STATIC);
    int ch_list[64], n_ch = 0; /* Mảng lưu tạm tối đa 64 ID chương */
    while (sqlite3_step(stmt) == SQLITE_ROW && n_ch < 64) ch_list[n_ch++] = sqlite3_column_int(stmt, 0);
    sqlite3_finalize(stmt);
    if (n_ch == 0) return 0;

    /* Bước 2: Chia đều định mức cho từng chương (phần dư extra phân cho các chương đầu) */
    int base = remaining / n_ch, extra = remaining % n_ch;
    for (int i = 0; i < n_ch; i++) {
        int quota = base + (i < extra ? 1 : 0);
        if (quota > 0 && insert_random_questions(db, attempt_id, course_id, chapter_ids, "", ch_list[i], quota) != 0)
            return -1;
    }
    return 0;
}

/**
 * @brief Điều phối bốc đủ q_count câu hỏi cho một lượt làm bài theo 3 bước (ưu tiên giảm dần):
 *        - Bước 1: Bốc đúng chỉ tiêu từng mức độ khó (nếu GV có cấu hình trong CREATE_EXAM).
 *        - Bước 2: Nếu còn thiếu và bật chia đều chương -> chia đều cho các chương.
 *        - Bước 3: Nếu vẫn thiếu (vd 1 chương ít câu hơn định mức) -> bốc bù ngẫu nhiên trong phạm vi.
 *        Được gọi bên trong Transaction của exam_session_start(): nếu trả -1, caller sẽ ROLLBACK.
 * @param db                Kết nối SQLite.
 * @param attempt_id        ID lượt làm bài vừa tạo.
 * @param course_id         ID môn học của đề.
 * @param chapter_ids       Phạm vi chương dạng "1,2" (rỗng = cả môn).
 * @param q_count           Tổng số câu bắt buộc của đề.
 * @param easy..very_hard   Số câu tối thiểu theo 4 mức độ khó (0 = không ép).
 * @param balance_chapters  1 nếu bật chia đều theo chương, 0 nếu không.
 * @return int              0 nếu bốc đủ đúng q_count câu; -1 nếu thiếu câu hoặc lỗi DB.
 */
static int pick_questions_for_attempt(sqlite3 *db, sqlite3_int64 attempt_id, int course_id,
                                      const char *chapter_ids, int q_count, int easy, int medium,
                                      int hard, int very_hard, int balance_chapters) {
    /* Bước 1: Ưu tiên chỉ tiêu 4 mức độ khó */
    const char *diffs[4] = {"easy", "medium", "hard", "very_hard"};
    int reqs[4] = {easy, medium, hard, very_hard};
    for (int i = 0; i < 4; i++)
        if (reqs[i] > 0 && insert_random_questions(db, attempt_id, course_id, chapter_ids, diffs[i], 0, reqs[i]) != 0)
            return -1;

    int picked = count_attempt_questions(db, attempt_id);
    if (picked < 0) return -1;
    int rem = q_count - picked; /* Số câu còn thiếu */

    /* Bước 2: Chia đều theo chương nếu GV bật cờ balance_chapters == 1 */
    if (rem > 0 && balance_chapters == 1) {
        if (pick_balanced_by_chapters(db, attempt_id, course_id, chapter_ids, rem) != 0) return -1;
        picked = count_attempt_questions(db, attempt_id);
        if (picked < 0) return -1;
        rem = q_count - picked;
    }

    /* Bước 3: Bốc bù ngẫu nhiên phần còn lại từ toàn phạm vi đề */
    if (rem > 0 && insert_random_questions(db, attempt_id, course_id, chapter_ids, "", 0, rem) != 0) return -1;
    return count_attempt_questions(db, attempt_id) == q_count ? 0 : -1;
}

/**
 * @brief Xử lý START_ATTEMPT: tạo hoặc mở lại lượt làm bài và trả câu hỏi.
 * @param db Kết nối SQLite đang mở.
 * @param student_id ID lấy từ phiên đăng nhập, không lấy từ nội dung client gửi.
 * @param command Bản tin START_ATTEMPT|session_id đã được tách khỏi luồng TCP.
 * @param reply Bộ đệm nhận OK|START_ATTEMPT|JSON hoặc ERR|mã_lỗi, kết thúc bằng LF.
 * @param capacity Dung lượng reply tính cả byte NUL kết thúc chuỗi C.
 * @return 0 nếu thành công; -1 nếu lỗi. Hàm chỉ tạo nội dung phản hồi, không gửi socket.
 */
int exam_session_start(sqlite3 *db, int student_id, const char *command,
                       char *reply, size_t capacity) {
    if (!db || !command || !reply || capacity < 128)
        return attempt_error(reply, capacity, "INVALID_REQUEST");
    if (student_id <= 0) return attempt_error(reply, capacity, "UNAUTHENTICATED");

    /* 1. Đọc đúng một session_id; không nhận student_id do client tự gửi. */
    const char prefix[] = "START_ATTEMPT|";
    if (strncmp(command, prefix, sizeof(prefix) - 1))
        return attempt_error(reply, capacity, "INVALID_REQUEST");
    const char *id_text = command + sizeof(prefix) - 1;
    if (!*id_text) return attempt_error(reply, capacity, "INVALID_REQUEST");
    for (const char *p = id_text; *p; p++)
        if (*p < '0' || *p > '9') return attempt_error(reply, capacity, "INVALID_REQUEST");
    errno = 0;
    char *end;
    sqlite3_int64 session_id = strtoll(id_text, &end, 10);
    if (errno || *end || session_id <= 0)
        return attempt_error(reply, capacity, "INVALID_REQUEST");

    const char *error = "DATABASE_ERROR";
    sqlite3_stmt *stmt = NULL;
    sqlite3_int64 attempt_id = 0;
    int course_id = 0, question_count = 0, is_practice = 0;
    int easy = 0, medium = 0, hard = 0, very_hard = 0, balance_chapters = 0;
    char chapter_ids[512] = {0};
    int rc;
    /* Tạo lượt và chọn câu phải cùng thành công; lỗi thì rollback toàn bộ. */
    if (sqlite3_exec(db, "BEGIN IMMEDIATE", NULL, NULL, NULL) != SQLITE_OK)
        return attempt_error(reply, capacity, error);

    /* 2. Kiểm tra tài khoản còn là sinh viên approved trong DB. */
    const char *sql = "SELECT 1 FROM users u JOIN students st ON st.student_id=u.user_id "
                      "WHERE u.user_id=? AND u.role='student' AND u.status='approved'";
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) goto fail;
    sqlite3_bind_int(stmt, 1, student_id);
    rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt); stmt = NULL;
    if (rc != SQLITE_ROW) { if (rc == SQLITE_DONE) error = "FORBIDDEN"; goto fail; }

    /* 3. Kiểm tra thành viên, đề published, ca running và quy tắc thời gian (thi thật vs luyện tập). */
    sql = "SELECT rs.status,s.status,e.status,e.course_id,e.question_count,"
          "r.type='practice',s.start_time<=datetime('now','localtime'),s.end_time>datetime('now','localtime'),"
          "e.chapter_ids,e.easy_count,e.medium_count,e.hard_count,e.very_hard_count,e.balance_chapters "
          "FROM sessions s JOIN exams e ON e.exam_id=s.exam_id "
          "JOIN exam_rooms r ON r.room_id=s.room_id "
          "LEFT JOIN room_students rs ON rs.room_id=s.room_id AND rs.student_id=? "
          "WHERE s.session_id=?";
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) goto fail;
    sqlite3_bind_int(stmt, 1, student_id);
    sqlite3_bind_int64(stmt, 2, session_id);
    rc = sqlite3_step(stmt);
    if (rc != SQLITE_ROW) { if (rc == SQLITE_DONE) error = "SESSION_NOT_FOUND"; goto fail; }
    const char *membership = (const char *)sqlite3_column_text(stmt, 0);
    if (!membership || strcmp(membership, "active")) {
        error = membership && !strcmp(membership, "banned") ? "ROOM_BANNED" : "ROOM_NOT_JOINED";
        goto fail;
    }
    if (strcmp((const char *)sqlite3_column_text(stmt, 1), "running")) {
        error = "SESSION_NOT_RUNNING"; goto fail;
    }
    if (strcmp((const char *)sqlite3_column_text(stmt, 2), "published")) {
        error = "EXAM_NOT_AVAILABLE"; goto fail;
    }
    is_practice = sqlite3_column_int(stmt, 5);
    /* Phòng luyện tập bỏ qua lịch mở/đóng, chỉ cần kíp đang ở trạng thái running */
    if (!is_practice) {
        if (!sqlite3_column_int(stmt, 6)) { error = "SESSION_NOT_DUE"; goto fail; }
        if (!sqlite3_column_int(stmt, 7)) { error = "SESSION_ENDED"; goto fail; }
    }
    course_id = sqlite3_column_int(stmt, 3);
    question_count = sqlite3_column_int(stmt, 4);
    if (sqlite3_column_text(stmt, 8)) snprintf(chapter_ids, sizeof(chapter_ids), "%s", (const char *)sqlite3_column_text(stmt, 8));
    easy = sqlite3_column_int(stmt, 9);
    medium = sqlite3_column_int(stmt, 10);
    hard = sqlite3_column_int(stmt, 11);
    very_hard = sqlite3_column_int(stmt, 12);
    balance_chapters = sqlite3_column_int(stmt, 13);
    sqlite3_finalize(stmt); stmt = NULL;

    /* 4. Vào lại cùng ca phải giữ giờ bắt đầu và danh sách câu của lượt trước. */
    sql = "SELECT a.attempt_id,a.status,"
          "datetime(a.start_at,'+'||e.duration_minute||' minutes')>datetime('now','localtime') "
          "FROM attempts a JOIN sessions s ON s.session_id=a.session_id "
          "JOIN exams e ON e.exam_id=s.exam_id WHERE a.session_id=? AND a.student_id=? "
          "ORDER BY a.attempt_id DESC LIMIT 1";
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) goto fail;
    sqlite3_bind_int64(stmt, 1, session_id);
    sqlite3_bind_int(stmt, 2, student_id);
    rc = sqlite3_step(stmt);
    if (rc == SQLITE_ROW) {
        attempt_id = sqlite3_column_int64(stmt, 0);
        if (strcmp((const char *)sqlite3_column_text(stmt, 1), "in_progress")) {
            if (!is_practice) { error = "ATTEMPT_CLOSED"; goto fail; }
            /* Luyện tập đã nộp: tạo lượt mới, không ghi đè câu/đáp án cũ. */
            attempt_id = 0;
        }
        /* Chỉ kiểm tra hết thời lượng khi là thi thật */
        if (attempt_id && !is_practice && !sqlite3_column_int(stmt, 2)) { error = "ATTEMPT_ENDED"; goto fail; }
    } else if (rc != SQLITE_DONE) goto fail;
    sqlite3_finalize(stmt); stmt = NULL;

    /* Chỉ tạo lượt khi chưa có: vào lại không cấp thêm thời gian hay bốc lại câu. */
    if (!attempt_id) {
        if (question_count <= 0) { error = "EXAM_HAS_NO_QUESTIONS"; goto fail; }
        sql = "INSERT INTO attempts(session_id,student_id) VALUES(?,?)";
        if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) goto fail;
        sqlite3_bind_int64(stmt, 1, session_id);
        sqlite3_bind_int(stmt, 2, student_id);
        if (sqlite3_step(stmt) != SQLITE_DONE) goto fail;
        sqlite3_finalize(stmt); stmt = NULL;
        attempt_id = sqlite3_last_insert_rowid(db);

        /* Bốc câu hỏi theo phạm vi chương & cấu hình độ khó của đề (lưu vào attempt_questions) */
        if (pick_questions_for_attempt(db, attempt_id, course_id, chapter_ids, question_count,
                                       easy, medium, hard, very_hard, balance_chapters) != 0) {
            error = "NOT_ENOUGH_QUESTIONS";
            goto fail;
        }
    }

    /* 5. JSON escape tiếng Việt/dấu phân cách. Chỉ SELECT nội dung và lựa chọn;
     * tuyệt đối không lấy is_correct hoặc question_short_answers xuống sinh viên. */
    sql = "SELECT json_object('attempt_id',a.attempt_id,'session_id',s.session_id,"
          "'session_name',s.session_name,'exam_title',e.title,'server_time',datetime('now','localtime'),"
          "'deadline',CASE WHEN r.type='practice' THEN '' ELSE min(s.end_time,datetime(a.start_at,'+'||e.duration_minute||' minutes')) END,"
          "'questions',json((SELECT json_group_array(json(item)) FROM ("
          "SELECT json_object('attempt_question_id',aq.attempt_question_id,'question_id',q.question_id,"
          "'content',q.content,'question_type',q.question_type,"
          "'image_name',coalesce(q.image_name,''),"
          "'saved_answer',json_object('option_ids',json((SELECT json_group_array(selected_option_id) "
          "FROM answers WHERE attempt_question_id=aq.attempt_question_id AND selected_option_id IS NOT NULL)),"
          "'text',coalesce((SELECT answer_text FROM answers WHERE attempt_question_id=aq.attempt_question_id LIMIT 1),'')),"
          "'options',json(("
          "SELECT json_group_array(json(opt)) FROM (SELECT json_object('option_id',o.option_id,"
          "'content',o.content) AS opt FROM question_options o WHERE o.question_id=q.question_id "
          "ORDER BY o.option_id)))) AS item FROM attempt_questions aq "
          "JOIN questions q ON q.question_id=aq.question_id WHERE aq.attempt_id=a.attempt_id "
          "ORDER BY aq.attempt_question_id)))) FROM attempts a JOIN sessions s ON s.session_id=a.session_id "
          "JOIN exam_rooms r ON r.room_id=s.room_id "
          "JOIN exams e ON e.exam_id=s.exam_id WHERE a.attempt_id=?";
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) goto fail;
    sqlite3_bind_int64(stmt, 1, attempt_id);
    if (sqlite3_step(stmt) != SQLITE_ROW) goto fail;
    const char *json = (const char *)sqlite3_column_text(stmt, 0);
    if (!json) goto fail;
    /* Sao chép JSON trước finalize vì con trỏ json thuộc bộ nhớ của SQLite.
     * LF kết thúc bản tin TCP; NUL chỉ kết thúc chuỗi C trong bộ đệm phía server. */
    int length = snprintf(reply, capacity, "OK|START_ATTEMPT|%s\n", json);
    if (length < 0 || (size_t)length >= capacity) { error = "RESPONSE_TOO_LARGE"; goto fail; }
    sqlite3_finalize(stmt); stmt = NULL;
    if (sqlite3_exec(db, "COMMIT", NULL, NULL, NULL) != SQLITE_OK) goto fail;
    return 0;

/* Các nhánh goto fail cùng dọn câu lệnh SQL và hủy thay đổi chưa hoàn tất.
 * Tránh để lại lượt làm bài thiếu câu hỏi khi một bước giữa chừng thất bại. */
fail:
    if (stmt) sqlite3_finalize(stmt);
    sqlite3_exec(db, "ROLLBACK", NULL, NULL, NULL);
    return attempt_error(reply, capacity, error);
}

/* Chụp bài luyện tập ngay khi chấm xong, trong transaction nộp bài.
 * Các lần xem sau đọc bản chụp, không đổi theo ngân hàng câu hỏi. */
int exam_session_capture_review(sqlite3 *db, int attempt_id) {
    const char *sql =
        "INSERT OR IGNORE INTO practice_reviews(attempt_id,payload) "
        "SELECT a.attempt_id,json((SELECT json_group_array(json(item)) FROM ("
        "SELECT json_object('content',q.content,'question_type',q.question_type,"
        "'answer_text',coalesce((SELECT answer_text FROM answers WHERE attempt_question_id=aq.attempt_question_id LIMIT 1),''),"
        "'is_correct',coalesce((SELECT max(is_correct) FROM answers WHERE attempt_question_id=aq.attempt_question_id),0),"
        "'options',json((SELECT json_group_array(json(opt)) FROM (SELECT json_object('content',o.content,"
        "'is_correct',o.is_correct,'selected',EXISTS(SELECT 1 FROM answers ans WHERE ans.attempt_question_id=aq.attempt_question_id AND ans.selected_option_id=o.option_id)) AS opt "
        "FROM question_options o WHERE o.question_id=q.question_id ORDER BY o.option_id))),"
        "'correct_texts',json((SELECT json_group_array(answer_text) FROM question_short_answers WHERE question_id=q.question_id))) AS item "
        "FROM attempt_questions aq JOIN questions q ON q.question_id=aq.question_id WHERE aq.attempt_id=a.attempt_id ORDER BY aq.attempt_question_id))) "
        "FROM attempts a JOIN sessions s ON s.session_id=a.session_id JOIN exam_rooms r ON r.room_id=s.room_id "
        "WHERE a.attempt_id=? AND a.status='submitted' AND r.type='practice'";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK) return -1;
    sqlite3_bind_int(stmt, 1, attempt_id);
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    return rc == SQLITE_DONE ? 0 : -1;
}

/** GET_ATTEMPT_RESULT|id: chỉ xem lượt đã nộp của chính tài khoản approved.
 * Kết quả không phụ thuộc kíp còn mở hay đã đóng; membership vẫn phải active.
 * Trả 0/ -1 và ghi OK|GET_ATTEMPT_RESULT|JSON hoặc ERR, không gửi socket tại đây. */
int exam_session_result(sqlite3 *db, int student_id, const char *command,
                        char *reply, size_t capacity) {
    if (!db || !command || !reply || capacity < 128)
        return attempt_error(reply, capacity, "INVALID_REQUEST");
    if (student_id <= 0) return attempt_error(reply, capacity, "UNAUTHENTICATED");
    const char prefix[] = "GET_ATTEMPT_RESULT|";
    if (strncmp(command, prefix, sizeof(prefix)-1))
        return attempt_error(reply, capacity, "INVALID_REQUEST");
    const char *text = command + sizeof(prefix)-1;
    if (!*text) return attempt_error(reply, capacity, "INVALID_REQUEST");
    for (const char *p = text; *p; p++)
        if (*p < '0' || *p > '9') return attempt_error(reply, capacity, "INVALID_REQUEST");
    errno = 0;
    char *end;
    sqlite3_int64 id = strtoll(text, &end, 10);
    if (errno || *end || id <= 0) return attempt_error(reply, capacity, "INVALID_REQUEST");
    const char *sql = "SELECT json_object('attempt_id',a.attempt_id,'session_name',s.session_name,"
        "'exam_title',e.title,'room_type',r.type,'score',a.score,'submit_at',a.submit_at,"
        "'review',json(CASE WHEN r.type='practice' THEN (SELECT payload FROM practice_reviews WHERE attempt_id=a.attempt_id) ELSE NULL END)) "
        "FROM attempts a JOIN sessions s ON s.session_id=a.session_id "
        "JOIN exam_rooms r ON r.room_id=s.room_id JOIN exams e ON e.exam_id=s.exam_id JOIN users u ON u.user_id=a.student_id "
        "JOIN students st ON st.student_id=u.user_id "
        "JOIN room_students rs ON rs.room_id=s.room_id AND rs.student_id=a.student_id "
        "WHERE a.attempt_id=? AND a.student_id=? AND a.status='submitted' "
        "AND u.role='student' AND u.status='approved' AND rs.status='active'";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return attempt_error(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int64(stmt, 1, id);
    sqlite3_bind_int(stmt, 2, student_id);
    int rc = sqlite3_step(stmt);
    if (rc != SQLITE_ROW) {
        sqlite3_finalize(stmt);
        return attempt_error(reply, capacity, rc == SQLITE_DONE ? "RESULT_NOT_AVAILABLE" : "DATABASE_ERROR");
    }
    const char *json = (const char *)sqlite3_column_text(stmt, 0);
    int length = json ? snprintf(reply, capacity, "OK|GET_ATTEMPT_RESULT|%s\n", json) : -1;
    sqlite3_finalize(stmt);
    if (length < 0 || (size_t)length >= capacity)
        return attempt_error(reply, capacity, "RESPONSE_TOO_LARGE");
    return 0;
}

/* Lịch sử phân trang bằng attempt_id: không tải toàn bộ bài làm trong phòng chờ. */
int exam_session_history(sqlite3 *db, int student_id, const char *command, char *reply, size_t capacity) {
    long long session_id = 0, before = 0;
    int consumed = 0;
    if (!db || student_id <= 0 || !command ||
        sscanf(command, "LIST_PRACTICE_ATTEMPTS|%lld|%lld%n", &session_id, &before, &consumed) != 2 ||
        command[consumed] || session_id <= 0 || before < 0)
        return attempt_error(reply, capacity, "INVALID_REQUEST");
    const char *sql =
        "SELECT json_object('session_id',s.session_id,'attempts',json((SELECT json_group_array(json(item)) FROM ("
        "SELECT json_object('attempt_id',a.attempt_id,'score',a.score,'submit_at',a.submit_at) AS item "
        "FROM attempts a WHERE a.session_id=s.session_id AND a.student_id=?2 AND a.status='submitted' "
        "AND (?3=0 OR a.attempt_id<?3) ORDER BY a.attempt_id DESC LIMIT 20)))) "
        "FROM sessions s JOIN exam_rooms r ON r.room_id=s.room_id "
        "JOIN room_students rs ON rs.room_id=r.room_id AND rs.student_id=?2 "
        "JOIN users u ON u.user_id=rs.student_id JOIN students st ON st.student_id=u.user_id "
        "WHERE s.session_id=?1 AND r.type='practice' AND rs.status='active' AND u.role='student' AND u.status='approved'";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return attempt_error(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int64(stmt, 1, session_id);
    sqlite3_bind_int(stmt, 2, student_id);
    sqlite3_bind_int64(stmt, 3, before);
    int rc = sqlite3_step(stmt);
    if (rc != SQLITE_ROW) {
        sqlite3_finalize(stmt);
        return attempt_error(reply, capacity, rc == SQLITE_DONE ? "FORBIDDEN" : "DATABASE_ERROR");
    }
    const char *json = (const char *)sqlite3_column_text(stmt, 0);
    int length = json ? snprintf(reply, capacity, "OK|LIST_PRACTICE_ATTEMPTS|%s\n", json) : -1;
    sqlite3_finalize(stmt);
    if (length < 0 || (size_t)length >= capacity)
        return attempt_error(reply, capacity, "RESPONSE_TOO_LARGE");
    return 0;
}

/**
 * @brief Xử lý lệnh GET_ATTEMPT_REVIEW|<attempt_id>: trả chi tiết từng câu, đáp án đã chọn
 *        và đáp án đúng cho giao diện PracticeReviewDialog của sinh viên.
 *        Ngữ cảnh thiết kế:
 *        - Chỉ cho sinh viên chính chủ xem bài đã nộp ('submitted') thuộc phòng 'practice'
 *          (chặn phòng 'official' bằng ERR|FORBIDDEN để không lộ đáp án đề thi thật).
 *        - CHỈ đọc từ bảng bản chụp practice_reviews (do exam_session_capture_review lưu lúc nộp bài)
 *          chứ KHÔNG đọc ngược bảng questions, đảm bảo nội dung lịch sử không bị thay đổi nếu
 *          giảng viên chỉnh sửa ngân hàng câu hỏi về sau.
 *        - Lượt cũ chưa có bản chụp sẽ trả has_snapshot=0 và review=null để UI chỉ hiện điểm.
 * @param db          Kết nối SQLite đang mở.
 * @param student_id  ID sinh viên lấy từ phiên đăng nhập trên Server (không tin ID từ client gửi).
 * @param command     Bản tin thô "GET_ATTEMPT_REVIEW|<attempt_id>".
 * @param reply       Bộ đệm nhận "OK|GET_ATTEMPT_REVIEW|{json}\n" hoặc "ERR|<MÃ>\n".
 * @param capacity    Dung lượng tối đa của bộ đệm reply.
 * @return int        0 nếu thành công, -1 nếu lỗi.
 */
int exam_session_review(sqlite3 *db, int student_id, const char *command, char *reply, size_t capacity) {
    if (!db || !command || !reply || capacity < 256) return attempt_error(reply, capacity, "INVALID_REQUEST");
    if (student_id <= 0) return attempt_error(reply, capacity, "UNAUTHENTICATED");

    /* Bước 1: Tách và kiểm tra attempt_id chỉ gồm chữ số dương (dùng strtoll + errno để bắt tràn số) */
    const char prefix[] = "GET_ATTEMPT_REVIEW|";
    if (strncmp(command, prefix, sizeof(prefix) - 1)) return attempt_error(reply, capacity, "INVALID_REQUEST");
    const char *id_text = command + sizeof(prefix) - 1;
    if (!*id_text) return attempt_error(reply, capacity, "INVALID_REQUEST");
    for (const char *p = id_text; *p; p++)
        if (*p < '0' || *p > '9') return attempt_error(reply, capacity, "INVALID_REQUEST");
    errno = 0;        /* Reset errno trước khi gọi strtoll() để phát hiện lỗi tràn kiểu */
    char *end = NULL; /* strtoll() ghi địa chỉ ký tự đầu tiên không phải số vào end */
    sqlite3_int64 id = strtoll(id_text, &end, 10);
    if (errno || *end || id <= 0) return attempt_error(reply, capacity, "INVALID_REQUEST");

    /* Bước 2: Xác nhận đúng sinh viên chính chủ, lượt đã nộp, còn active trong phòng và là 'practice' */
    const char *chk_sql =
        "SELECT r.type FROM attempts a JOIN sessions s ON s.session_id=a.session_id "
        "JOIN exam_rooms r ON r.room_id=s.room_id JOIN users u ON u.user_id=a.student_id "
        "JOIN room_students rs ON rs.room_id=s.room_id AND rs.student_id=a.student_id "
        "WHERE a.attempt_id=? AND a.student_id=? AND a.status='submitted' "
        "  AND u.role='student' AND u.status='approved' AND rs.status='active' LIMIT 1;";
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, chk_sql, -1, &stmt, NULL) != SQLITE_OK)
        return attempt_error(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int64(stmt, 1, id);
    sqlite3_bind_int(stmt, 2, student_id);
    int rc = sqlite3_step(stmt);
    if (rc != SQLITE_ROW) {
        sqlite3_finalize(stmt);
        return attempt_error(reply, capacity, rc == SQLITE_DONE ? "RESULT_NOT_AVAILABLE" : "DATABASE_ERROR");
    }
    const char *room_type = (const char *)sqlite3_column_text(stmt, 0);
    int is_practice = room_type && !strcmp(room_type, "practice");
    sqlite3_finalize(stmt);
    if (!is_practice) return attempt_error(reply, capacity, "FORBIDDEN");

    /* Bước 3: Đóng gói JSON trực tiếp bằng json_object() của SQLite (tự escape dấu ngoặc & tiếng Việt) */
    const char *sql =
        "SELECT json_object('attempt_id',a.attempt_id,'session_name',s.session_name,"
        "  'exam_title',e.title,'room_type',r.type,'score',a.score,'submit_at',a.submit_at,"
        "  'has_snapshot',EXISTS(SELECT 1 FROM practice_reviews pr WHERE pr.attempt_id=a.attempt_id),"
        "  'review',json((SELECT pr.payload FROM practice_reviews pr WHERE pr.attempt_id=a.attempt_id))) "
        "FROM attempts a JOIN sessions s ON s.session_id=a.session_id "
        "JOIN exam_rooms r ON r.room_id=s.room_id JOIN exams e ON e.exam_id=s.exam_id "
        "WHERE a.attempt_id=?;";
    if (sqlite3_prepare_v2(db, sql, -1, &stmt, NULL) != SQLITE_OK)
        return attempt_error(reply, capacity, "DATABASE_ERROR");
    sqlite3_bind_int64(stmt, 1, id);
    rc = sqlite3_step(stmt);
    if (rc != SQLITE_ROW) { sqlite3_finalize(stmt); return attempt_error(reply, capacity, "DATABASE_ERROR"); }
    /* Phải snprintf sao chép JSON ra reply TRƯỚC khi sqlite3_finalize() thu hồi bộ nhớ của json */
    const char *json = (const char *)sqlite3_column_text(stmt, 0);
    int length = json ? snprintf(reply, capacity, "OK|GET_ATTEMPT_REVIEW|%s\n", json) : -1;
    sqlite3_finalize(stmt);
    if (length < 0 || (size_t)length >= capacity) return attempt_error(reply, capacity, "RESPONSE_TOO_LARGE");
    return 0;
}
