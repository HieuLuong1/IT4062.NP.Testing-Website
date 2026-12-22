/**
 * =============================================================================
 * File: server/src/db.c
 * Dự án: Hệ thống thi trắc nghiệm trực tuyến (SOICTest) - Môn Lập trình mạng IT4062
 * =============================================================================
 *
 * MỤC ĐÍCH:
 * Module quản lý kết nối và thao tác với Cơ sở dữ liệu SQLite3 (file soictest.db).
 * Toàn bộ câu truy vấn đều sử dụng Prepared Statements để đảm bảo:
 *   1. An toàn tuyệt đối, chống lỗi SQL Injection.
 *   2. Xử lý chuẩn xác các ký tự tiếng Việt UTF-8 (Họ và tên, Tiêu đề câu hỏi).
 *
 * KHI KHỞI ĐỘNG:
 * Tự động kiểm tra file CSDL; nếu chưa tồn tại sẽ nạp schema.sql (18 bảng)
 * và seed_sample.sql (dữ liệu mẫu: Admin, Giảng viên, Sinh viên) để sẵn sàng test.
 * =============================================================================
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sqlite3.h>
#include "../include/server.h"
#include "exam_answers.h"

static sqlite3 *g_db = NULL;

/**
 * @brief Cho handler tạo phòng mượn kết nối SQLite do db_init() mở.
 * @return Kết nối dùng chung hoặc NULL nếu chưa khởi tạo. Không đóng ở caller.
 */
sqlite3 *db_get_connection(void) {
    /* static giới hạn truy cập biến trong file này; getter trả cùng con trỏ,
     * không tạo DB mới và không chuyển quyền sở hữu cho handler tạo phòng. */
    return g_db;
}

/**
 * @brief Đọc toàn bộ nội dung một file văn bản vào bộ nhớ động.
 *
 * @param path Đường dẫn file cần đọc.
 * @return char* Con trỏ vùng nhớ chứa chuỗi (caller phải free), hoặc NULL nếu lỗi.
 */
static char *read_file_to_string(const char *path) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;

    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    fseek(f, 0, SEEK_SET);

    if (sz <= 0) {
        fclose(f);
        return NULL;
    }

    char *buf = (char *)malloc(sz + 1);
    if (!buf) {
        fclose(f);
        return NULL;
    }

    size_t read_bytes = fread(buf, 1, sz, f);
    buf[read_bytes] = '\0';
    fclose(f);
    return buf;
}

/* Bỏ ràng buộc một lượt/kíp của DB cũ, giữ nguyên ID và các bảng tham chiếu.
 * Chỉ đổi schema khi khởi động; transaction lỗi sẽ rollback toàn bộ. */
static int migrate_practice_attempts(sqlite3 *db) {
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, "SELECT count(*) FROM pragma_index_list('attempts') WHERE origin='u'", -1, &stmt, NULL) != SQLITE_OK) return -1;
    int rc = sqlite3_step(stmt);
    int rebuild = rc == SQLITE_ROW && sqlite3_column_int(stmt, 0) > 0;
    sqlite3_finalize(stmt);
    if (rc != SQLITE_ROW) return -1;
    if (rebuild) {
        if (sqlite3_exec(db, "PRAGMA foreign_keys=OFF", NULL, NULL, NULL) != SQLITE_OK) return -1;
        const char *sql =
            "BEGIN IMMEDIATE;"
            "CREATE TABLE attempts_new (attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,"
            "session_id INTEGER NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,"
            "student_id INTEGER NOT NULL REFERENCES students(student_id) ON DELETE RESTRICT,"
            "start_at TEXT DEFAULT (datetime('now','localtime')),submit_at TEXT,score REAL DEFAULT 0.0,"
            "violation_count INTEGER NOT NULL DEFAULT 0,status TEXT NOT NULL DEFAULT 'in_progress' "
            "CHECK(status IN ('in_progress','submitted','cancelled_cheat')));"
            "INSERT INTO attempts_new SELECT attempt_id,session_id,student_id,start_at,submit_at,score,violation_count,status FROM attempts;"
            "DROP TABLE attempts; ALTER TABLE attempts_new RENAME TO attempts;";
        if (sqlite3_exec(db, sql, NULL, NULL, NULL) != SQLITE_OK) goto rollback;
        if (sqlite3_prepare_v2(db, "PRAGMA foreign_key_check", -1, &stmt, NULL) != SQLITE_OK) goto rollback;
        rc = sqlite3_step(stmt);
        sqlite3_finalize(stmt);
        if (rc != SQLITE_DONE) goto rollback;
        if (sqlite3_exec(db, "COMMIT", NULL, NULL, NULL) != SQLITE_OK) goto rollback;
        sqlite3_exec(db, "PRAGMA foreign_keys=ON", NULL, NULL, NULL);
    }
    return sqlite3_exec(db,
        "CREATE UNIQUE INDEX IF NOT EXISTS one_active_attempt ON attempts(session_id,student_id) WHERE status='in_progress';"
        "CREATE TRIGGER IF NOT EXISTS official_single_attempt BEFORE INSERT ON attempts "
        "WHEN EXISTS(SELECT 1 FROM sessions s JOIN exam_rooms r ON r.room_id=s.room_id WHERE s.session_id=NEW.session_id AND r.type='official') "
        "AND EXISTS(SELECT 1 FROM attempts WHERE session_id=NEW.session_id AND student_id=NEW.student_id) "
        "BEGIN SELECT RAISE(ABORT,'OFFICIAL_SINGLE_ATTEMPT'); END;"
        "CREATE TABLE IF NOT EXISTS practice_reviews (attempt_id INTEGER PRIMARY KEY REFERENCES attempts(attempt_id) ON DELETE CASCADE, payload TEXT NOT NULL);",
        NULL, NULL, NULL) == SQLITE_OK ? 0 : -1;
rollback:
    sqlite3_exec(db, "ROLLBACK; PRAGMA foreign_keys=ON", NULL, NULL, NULL);
    return -1;
}

/**
 * @brief Tự động nâng cấp bảng exams cũ sang cấu trúc mới khi server khởi động (chạy an toàn nhiều lần).
 *        Ngữ cảnh thiết kế: đề luyện tập mới cần duration_minute = 0 và thêm các cột cấu hình
 *        (mode, chapter_ids, độ khó, chia đều chương). Do SQLite KHÔNG hỗ trợ ALTER TABLE để sửa
 *        ràng buộc CHECK(duration_minute > 0) thành >= 0, ta bắt buộc dùng mẫu chuẩn:
 *        tạo bảng tạm exams_v2 -> chép dữ liệu cũ -> xóa bảng cũ -> đổi tên lại trong 1 Transaction.
 * @param db  Kết nối SQLite đang mở.
 * @return int 0 nếu bảng đã mới hoặc nâng cấp thành công, -1 nếu lỗi.
 */
static int db_migrate_exams_table(sqlite3 *db) {
    /* Bước 1: Dùng pragma_table_info('exams') kiểm tra xem cột 'mode' đã tồn tại chưa */
    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(db, "SELECT 1 FROM pragma_table_info('exams') WHERE name='mode';", -1, &stmt, NULL) != SQLITE_OK)
        return -1;
    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);
    if (rc == SQLITE_ROW) return 0; /* Đã nâng cấp trước đó -> bỏ qua */
    if (rc != SQLITE_DONE) return -1;

    /* Bước 2: Tạm tắt kiểm tra khóa ngoại để khi DROP/RENAME bảng exams
     *         không bị bảng sessions (đang tham chiếu exam_id) chặn lỗi. */
    if (sqlite3_exec(db, "PRAGMA foreign_keys = OFF;", NULL, NULL, NULL) != SQLITE_OK) return -1;

    /* Bước 3: Dựng lại bảng exams và chép toàn bộ đề thi cũ sang trong 1 Transaction */
    const char *sql =
        "BEGIN IMMEDIATE;"
        "CREATE TABLE exams_v2 ("
        "exam_id INTEGER PRIMARY KEY AUTOINCREMENT,"
        "course_id INTEGER NOT NULL,"
        "created_by INTEGER NOT NULL,"
        "title TEXT NOT NULL,"
        "duration_minute INTEGER NOT NULL CHECK(duration_minute >= 0),"
        "question_count INTEGER NOT NULL DEFAULT 0,"
        "status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft', 'published', 'archived')),"
        "mode TEXT NOT NULL DEFAULT 'official' CHECK(mode IN ('official', 'practice')),"
        "chapter_ids TEXT NOT NULL DEFAULT '',"
        "easy_count INTEGER NOT NULL DEFAULT 0 CHECK(easy_count >= 0),"
        "medium_count INTEGER NOT NULL DEFAULT 0 CHECK(medium_count >= 0),"
        "hard_count INTEGER NOT NULL DEFAULT 0 CHECK(hard_count >= 0),"
        "very_hard_count INTEGER NOT NULL DEFAULT 0 CHECK(very_hard_count >= 0),"
        "balance_chapters INTEGER NOT NULL DEFAULT 0 CHECK(balance_chapters IN (0, 1)),"
        "FOREIGN KEY (course_id) REFERENCES courses(course_id) ON DELETE RESTRICT,"
        "FOREIGN KEY (created_by) REFERENCES teachers(teacher_id) ON DELETE RESTRICT);"
        "INSERT INTO exams_v2 (exam_id, course_id, created_by, title, duration_minute, question_count, status) "
        "SELECT exam_id, course_id, created_by, title, duration_minute, question_count, status FROM exams;"
        "DROP TABLE exams; ALTER TABLE exams_v2 RENAME TO exams; COMMIT;";
    rc = sqlite3_exec(db, sql, NULL, NULL, NULL);
    if (rc != SQLITE_OK) sqlite3_exec(db, "ROLLBACK;", NULL, NULL, NULL);

    /* Bước 4: Luôn bật lại kiểm tra khóa ngoại dù nâng cấp thành công hay thất bại */
    sqlite3_exec(db, "PRAGMA foreign_keys = ON;", NULL, NULL, NULL);
    return rc == SQLITE_OK ? 0 : -1;
}

/**
 * @brief Khởi tạo kết nối SQLite3 và nạp schema nếu là lần chạy đầu tiên.
 *
 * @param db_path Đường dẫn tới file CSDL SQLite (ví dụ: "data/soictest.db").
 * @return int 0 nếu thành công, -1 nếu mở CSDL thất bại.
 */
int db_init(const char *db_path) {
    struct stat st;
    int need_setup = (stat(db_path, &st) != 0);

    /* Đảm bảo thư mục cha "data/" tồn tại */
    mkdir("data", 0755);

    int rc = sqlite3_open(db_path, &g_db);
    if (rc != SQLITE_OK) {
        fprintf(stderr, "[DB Error] Không thể mở SQLite DB: %s\n", sqlite3_errmsg(g_db));
        return -1;
    }

    /* Bật ràng buộc khóa ngoại (Foreign Keys) và tối ưu truy cập đồng thời */
    sqlite3_exec(g_db, "PRAGMA foreign_keys = ON;", NULL, NULL, NULL);
    sqlite3_exec(g_db, "PRAGMA journal_mode = WAL;", NULL, NULL, NULL);
    sqlite3_exec(g_db, "PRAGMA synchronous = NORMAL;", NULL, NULL, NULL);
    sqlite3_busy_timeout(g_db, 5000);

    /* Nếu file CSDL mới tạo, tự động nạp cấu trúc bảng và dữ liệu mẫu */
    if (need_setup) {
        printf("[DB] Khởi tạo CSDL mới lần đầu từ schema.sql...\n");
        char *schema_sql = read_file_to_string(SCHEMA_FILE_PATH);
        if (schema_sql) {
            char *err_msg = NULL;
            rc = sqlite3_exec(g_db, schema_sql, NULL, NULL, &err_msg);
            if (rc != SQLITE_OK) {
                fprintf(stderr, "[DB Error] Nạp schema.sql lỗi: %s\n", err_msg);
                sqlite3_free(err_msg);
            } else {
                printf("[DB] Đã nạp thành công 18 bảng CSDL từ schema.sql.\n");
            }
            free(schema_sql);
        }

        /* Nạp dữ liệu mẫu ban đầu để có sẵn tài khoản Admin/GV/SV test */
        char *seed_sql = read_file_to_string(SEED_FILE_PATH);
        if (seed_sql) {
            char *err_msg = NULL;
            rc = sqlite3_exec(g_db, seed_sql, NULL, NULL, &err_msg);
            if (rc != SQLITE_OK) {
                fprintf(stderr, "[DB Warning] Nạp seed_sample.sql: %s\n", err_msg);
                sqlite3_free(err_msg);
            } else {
                printf("[DB] Đã nạp dữ liệu mẫu từ seed_sample.sql.\n");
            }
            free(seed_sql);
        }
    }

    if (migrate_practice_attempts(g_db) < 0) {
        fprintf(stderr, "[DB Error] Migration practice attempts: %s\n", sqlite3_errmsg(g_db));
        sqlite3_close(g_db); g_db = NULL;
        return -1;
    }

    /* Đồng bộ bảng đáp án cũ và bảng đề thi cũ trước khi nhận kết nối. */
    if (exam_answers_migrate(g_db) < 0 || db_migrate_exams_table(g_db) < 0) {
        fprintf(stderr, "[DB Error] Không thể cập nhật schema SQLite: %s\n", sqlite3_errmsg(g_db));
        sqlite3_close(g_db);
        g_db = NULL;
        return -1;
    }
    printf("[DB] Kết nối SQLite3 sẵn sàng: %s\n", db_path);
    return 0;
}

/**
 * @brief Đóng kết nối SQLite3 khi tắt server.
 */
void db_close(void) {
    if (g_db) {
        sqlite3_close(g_db);
        g_db = NULL;
        printf("[DB] Đã đóng kết nối SQLite3.\n");
    }
}

/**
 * @brief Tìm kiếm người dùng theo email (username).
 *
 * @param email Email HUST cần tìm.
 * @param out_user Con trỏ nhận dữ liệu bản ghi người dùng nếu tìm thấy.
 * @return int 1 nếu tìm thấy, 0 nếu không tìm thấy, -1 nếu có lỗi truy vấn.
 */
int db_user_find_by_email(const char *email, UserRecord *out_user) {
    if (!g_db || !email) return -1;
    if (out_user) memset(out_user, 0, sizeof(*out_user)); /* Bảo đảm chuỗi đọc bằng strncpy có NUL. */

    const char *sql = "SELECT user_id, username, password_hash, fullname, role, status, created_at "
                      "FROM users WHERE username = ? LIMIT 1;";
    sqlite3_stmt *stmt = NULL;

    if (sqlite3_prepare_v2(g_db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        fprintf(stderr, "[DB Error] Prepare find_by_email: %s\n", sqlite3_errmsg(g_db));
        return -1;
    }

    sqlite3_bind_text(stmt, 1, email, -1, SQLITE_STATIC);

    int found = 0;
    if (sqlite3_step(stmt) == SQLITE_ROW) {
        found = 1;
        if (out_user) {
            out_user->user_id = sqlite3_column_int(stmt, 0);
            strncpy(out_user->username, (const char *)sqlite3_column_text(stmt, 1), sizeof(out_user->username) - 1);
            strncpy(out_user->password_hash, (const char *)sqlite3_column_text(stmt, 2), sizeof(out_user->password_hash) - 1);
            strncpy(out_user->fullname, (const char *)sqlite3_column_text(stmt, 3), sizeof(out_user->fullname) - 1);
            strncpy(out_user->role, (const char *)sqlite3_column_text(stmt, 4), sizeof(out_user->role) - 1);
            strncpy(out_user->status, (const char *)sqlite3_column_text(stmt, 5), sizeof(out_user->status) - 1);
            const char *created = (const char *)sqlite3_column_text(stmt, 6);
            if (created) {
                strncpy(out_user->created_at, created, sizeof(out_user->created_at) - 1);
            }
        }
    }

    sqlite3_finalize(stmt);
    return found;
}

/**
 * @brief Tìm kiếm người dùng theo ID (user_id).
 *
 * @param user_id ID cần tìm.
 * @param out_user Con trỏ nhận dữ liệu người dùng.
 * @return int 1 nếu tìm thấy, 0 nếu không tìm thấy, -1 nếu có lỗi.
 */
int db_user_find_by_id(int user_id, UserRecord *out_user) {
    if (!g_db || user_id <= 0) return -1;
    if (out_user) memset(out_user, 0, sizeof(*out_user)); /* Tránh ký tự rác khi đọc tài khoản cho phiên đăng nhập. */

    const char *sql = "SELECT user_id, username, password_hash, fullname, role, status, created_at "
                      "FROM users WHERE user_id = ? LIMIT 1;";
    sqlite3_stmt *stmt = NULL;

    if (sqlite3_prepare_v2(g_db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        return -1;
    }

    sqlite3_bind_int(stmt, 1, user_id);

    int found = 0;
    if (sqlite3_step(stmt) == SQLITE_ROW) {
        found = 1;
        if (out_user) {
            out_user->user_id = sqlite3_column_int(stmt, 0);
            strncpy(out_user->username, (const char *)sqlite3_column_text(stmt, 1), sizeof(out_user->username) - 1);
            strncpy(out_user->password_hash, (const char *)sqlite3_column_text(stmt, 2), sizeof(out_user->password_hash) - 1);
            strncpy(out_user->fullname, (const char *)sqlite3_column_text(stmt, 3), sizeof(out_user->fullname) - 1);
            strncpy(out_user->role, (const char *)sqlite3_column_text(stmt, 4), sizeof(out_user->role) - 1);
            strncpy(out_user->status, (const char *)sqlite3_column_text(stmt, 5), sizeof(out_user->status) - 1);
            const char *created = (const char *)sqlite3_column_text(stmt, 6);
            if (created) {
                strncpy(out_user->created_at, created, sizeof(out_user->created_at) - 1);
            }
        }
    }

    sqlite3_finalize(stmt);
    return found;
}

/**
 * @brief Tạo mới tài khoản vào bảng users và bảng phụ (students/teachers).
 *
 * Mặc định tài khoản mới tạo luôn có status = 'pending'.
 *
 * @param email Email trường (username).
 * @param pwd_hash Chuỗi băm SHA-256 của mật khẩu.
 * @param fullname Họ và tên người dùng.
 * @param role Vai trò: "student" hoặc "teacher".
 * @param out_user_id Con trỏ nhận ID vừa sinh tự động (AUTOINCREMENT).
 * @return int 0 nếu thành công, -1 nếu thất bại (trùng email hoặc lỗi cú pháp).
 */
int db_user_create(const char *email, const char *pwd_hash, const char *fullname, const char *role, int *out_user_id) {
    if (!g_db || !email || !pwd_hash || !fullname || !role) return -1;

    /* 1. Chèn vào bảng users */
    const char *sql_user = "INSERT INTO users (username, password_hash, fullname, role, status) "
                           "VALUES (?, ?, ?, ?, 'pending');";
    sqlite3_stmt *stmt = NULL;

    if (sqlite3_prepare_v2(g_db, sql_user, -1, &stmt, NULL) != SQLITE_OK) {
        fprintf(stderr, "[DB Error] Prepare insert user: %s\n", sqlite3_errmsg(g_db));
        return -1;
    }

    sqlite3_bind_text(stmt, 1, email, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 2, pwd_hash, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 3, fullname, -1, SQLITE_STATIC);
    sqlite3_bind_text(stmt, 4, role, -1, SQLITE_STATIC);

    if (sqlite3_step(stmt) != SQLITE_DONE) {
        fprintf(stderr, "[DB Error] Insert user failed: %s\n", sqlite3_errmsg(g_db));
        sqlite3_finalize(stmt);
        return -1;
    }
    sqlite3_finalize(stmt);

    int new_id = (int)sqlite3_last_insert_rowid(g_db);
    if (out_user_id) *out_user_id = new_id;

    /* 2. Chèn bản ghi tương ứng vào bảng students hoặc teachers */
    if (strcmp(role, "student") == 0) {
        const char *sql_stu = "INSERT INTO students (student_id, school, major) VALUES (?, 'SOICT', '');";
        if (sqlite3_prepare_v2(g_db, sql_stu, -1, &stmt, NULL) == SQLITE_OK) {
            sqlite3_bind_int(stmt, 1, new_id);
            sqlite3_step(stmt);
            sqlite3_finalize(stmt);
        }
    } else if (strcmp(role, "teacher") == 0) {
        const char *sql_tea = "INSERT INTO teachers (teacher_id, school, major) VALUES (?, 'SOICT', '');";
        if (sqlite3_prepare_v2(g_db, sql_tea, -1, &stmt, NULL) == SQLITE_OK) {
            sqlite3_bind_int(stmt, 1, new_id);
            sqlite3_step(stmt);
            sqlite3_finalize(stmt);
        }
    }

    return 0;
}

/**
 * @brief Cập nhật trạng thái người dùng (phê duyệt, khóa, từ chối).
 *
 * @param user_id ID người dùng cần cập nhật.
 * @param new_status Trạng thái mới: "approved", "rejected", "blocked".
 * @return int 0 nếu thành công, -1 nếu lỗi hoặc không tìm thấy user.
 */
int db_user_update_status(int user_id, const char *new_status) {
    if (!g_db || user_id <= 0 || !new_status) return -1;

    const char *sql = "UPDATE users SET status = ? WHERE user_id = ?;";
    sqlite3_stmt *stmt = NULL;

    if (sqlite3_prepare_v2(g_db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        return -1;
    }

    sqlite3_bind_text(stmt, 1, new_status, -1, SQLITE_STATIC);
    sqlite3_bind_int(stmt, 2, user_id);

    int rc = sqlite3_step(stmt);
    sqlite3_finalize(stmt);

    if (rc != SQLITE_DONE || sqlite3_changes(g_db) == 0) {
        return -1;
    }

    return 0;
}

/**
 * @brief Lấy danh sách người dùng theo bộ lọc trạng thái.
 *
 * @param status_filter Bộ lọc: "pending", "approved", "blocked", hoặc "all"/NULL để lấy tất cả.
 * @param users Mảng UserRecord để chứa kết quả.
 * @param max_users Kích thước tối đa của mảng users.
 * @param out_count Con trỏ nhận số lượng bản ghi thực tế lấy được.
 * @return int 0 nếu thành công, -1 nếu có lỗi.
 */
int db_user_get_list(const char *status_filter, UserRecord *users, int max_users, int *out_count) {
    if (!g_db || !users || max_users <= 0) return -1;

    int filter_all = (status_filter == NULL || strlen(status_filter) == 0 || strcmp(status_filter, "all") == 0);
    const char *sql;
    if (filter_all) {
        sql = "SELECT user_id, username, password_hash, fullname, role, status, created_at "
              "FROM users ORDER BY user_id DESC;";
    } else {
        sql = "SELECT user_id, username, password_hash, fullname, role, status, created_at "
              "FROM users WHERE status = ? ORDER BY user_id DESC;";
    }

    sqlite3_stmt *stmt = NULL;
    if (sqlite3_prepare_v2(g_db, sql, -1, &stmt, NULL) != SQLITE_OK) {
        return -1;
    }

    if (!filter_all) {
        sqlite3_bind_text(stmt, 1, status_filter, -1, SQLITE_STATIC);
    }

    int count = 0;
    while (sqlite3_step(stmt) == SQLITE_ROW && count < max_users) {
        users[count].user_id = sqlite3_column_int(stmt, 0);
        strncpy(users[count].username, (const char *)sqlite3_column_text(stmt, 1), sizeof(users[count].username) - 1);
        strncpy(users[count].password_hash, (const char *)sqlite3_column_text(stmt, 2), sizeof(users[count].password_hash) - 1);
        strncpy(users[count].fullname, (const char *)sqlite3_column_text(stmt, 3), sizeof(users[count].fullname) - 1);
        strncpy(users[count].role, (const char *)sqlite3_column_text(stmt, 4), sizeof(users[count].role) - 1);
        strncpy(users[count].status, (const char *)sqlite3_column_text(stmt, 5), sizeof(users[count].status) - 1);
        const char *created = (const char *)sqlite3_column_text(stmt, 6);
        if (created) {
            strncpy(users[count].created_at, created, sizeof(users[count].created_at) - 1);
        }
        count++;
    }

    sqlite3_finalize(stmt);
    if (out_count) *out_count = count;
    return 0;
}
