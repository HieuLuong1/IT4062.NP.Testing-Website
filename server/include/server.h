/**
 * =============================================================================
 * File: server/include/server.h
 * Dự án: Hệ thống thi trắc nghiệm trực tuyến (SOICTest) - Môn Lập trình mạng IT4062
 * =============================================================================
 *
 * MỤC ĐÍCH:
 * Header dùng chung cho toàn bộ Server C. Định nghĩa các hằng số cấu hình,
 * cấu trúc phiên kết nối của Client (ClientSession), cấu trúc dữ liệu người dùng
 * và khai báo nguyên mẫu hàm (API) giữa các module:
 *   - main.c     : Vòng lặp TCP Socket (select I/O Multiplexing)
 *   - db.c       : Giao tiếp CSDL SQLite3
 *   - auth.c     : Nghiệp vụ Xác thực & Quản lý tài khoản
 *   - protocol.c : Bộ phân tích và điều phối bản tin mạng
 * =============================================================================
 */

#ifndef SOICTEST_SERVER_H
#define SOICTEST_SERVER_H

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sqlite3.h>

/* ---- Cấu hình hệ thống & mạng ---- */
#define DEFAULT_PORT       9090
#define MAX_CLIENTS        600
#define BUFFER_SIZE        65536 // 64KB 
#define MAX_LINE_LEN       65536
#define DB_FILE_PATH       "data/soictest.db"
#define SCHEMA_FILE_PATH   "data/schema.sql"
#define SEED_FILE_PATH     "data/seed_sample.sql"
#define IMAGE_DIR_PATH     "data/images"
#define MAX_IMAGE_SIZE     (2 * 1024 * 1024) // 2MB

/* ---- Cấu trúc quản lý Phiên kết nối của Client (Client Session) ---- */
typedef struct {
    int fd;                         /* Socket File Descriptor (-1 nếu ô trống) */
    int user_id;                    /* ID người dùng trong CSDL (0 nếu chưa login) */
    char username[64];              /* Email HUST của người dùng */
    char fullname[128];             /* Họ và tên đầy đủ */
    char role[16];                  /* Vai trò: "admin", "teacher", "student" */
    char status[16];                /* Trạng thái: "approved", "pending", "blocked" */
    int is_authenticated;           /* Cờ xác nhận: 1 nếu đã đăng nhập thành công */
    char recv_buf[BUFFER_SIZE];     /* Bộ đệm nhận dữ liệu phân mảnh từ TCP stream */
    int recv_len;                   /* Số byte hiện có trong bộ đệm nhận */
    char out_buf[BUFFER_SIZE];      // Bộ đệm lưu trữ nếu client bị nặng không nhận nhanh
    size_t out_len;                   // Kích thước của bộ đệm lưu trữ
    size_t out_sent;                  // Kích thước đã gửi
    // Xử lí với tính năng truyền gửi ảnh 
    int binaryMode;                   // 0 = Gửi chữ, 1 = Gửi ảnh nhị phân
    FILE* bin_fp;                     // Con trỏ chỉ đến vùng đang ghi ảnh 
    size_t binaryRemaining;           // Số byte ảnh còn phải đọc
    char imageName[256];              // Tên file ảnh trả về sau khi ghi đủ 
} ClientSession;

/* ---- Cấu trúc bản ghi User để đọc/ghi với SQLite3 ---- */
typedef struct {
    int user_id;
    char username[64];
    char password_hash[65];
    char fullname[128];
    char role[16];
    char status[16];
    char created_at[32];
} UserRecord;

/* =============================================================================
 * KHAI BÁO NGUYÊN MẪU HÀM (FUNCTION PROTOTYPES)
 * =============================================================================
 */

/* ---- Module CSDL (db.c) ---- */
int  db_init(const char *db_path);
void db_close(void);
/* Dùng khi tích hợp room_handle_create: lấy DB của db_init(), trả NULL nếu
 * chưa khởi tạo/đã đóng. Caller không được tự sqlite3_close() kết nối này. */
sqlite3 *db_get_connection(void);
int  db_user_find_by_email(const char *email, UserRecord *out_user);
int  db_user_find_by_id(int user_id, UserRecord *out_user);
int  db_user_create(const char *email, const char *pwd_hash, const char *fullname, const char *role, int *out_user_id);
int  db_user_update_status(int user_id, const char *new_status);
int  db_user_get_list(const char *status_filter, UserRecord *users, int max_users, int *out_count);

/* ---- Module Xác thực & Phân quyền (auth.c) ---- */
int  auth_validate_email(const char *email, const char *role);
void auth_handle_register(ClientSession *client, const char *params, char *resp, int resp_cap);
void auth_handle_login(ClientSession *client, const char *params, char *resp, int resp_cap);
void auth_handle_logout(ClientSession *client, char *resp, int resp_cap);
void auth_handle_admin_list(ClientSession *client, const char *params, char *resp, int resp_cap);
void auth_handle_admin_action(ClientSession *client, const char *cmd, const char *params, char *resp, int resp_cap);

/* ---- Module Giao thức mạng (protocol.c) ---- */
void protocolDispatch(ClientSession *client, const char *line, char *resp, size_t resp_size);

/* ---- Module Quản lý kết nối Client (main.c) ---- */
ClientSession *client_find_by_user_id(int user_id);
void client_disconnect_by_user_id(int user_id, const char *reason);

#endif 
