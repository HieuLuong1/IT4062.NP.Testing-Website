/**
 * =============================================================================
 * File: server/src/auth.c
 * Dự án: Hệ thống thi trắc nghiệm trực tuyến (SOICTest) - Môn Lập trình mạng IT4062
 * =============================================================================
 *
 * MỤC ĐÍCH:
 * Module xử lý toàn bộ nghiệp vụ Xác thực, Phân quyền & Quản lý người dùng:
 *   1. Đăng ký tài khoản:
 *      - Kiểm tra định dạng email ĐHBK Hà Nội (@sis.hust.edu.vn / @hust.edu.vn).
 *      - Lưu tài khoản mới vào SQLite với trạng thái mặc định 'pending'.
 *   2. Đăng nhập & Quản lý phiên:
 *      - So khớp mật khẩu băm SHA-256.
 *      - Kiểm tra trạng thái: từ chối nếu 'pending' hoặc 'blocked'.
 *      - Chống đăng nhập đồng thời trên nhiều thiết bị (Multi-login check).
 *      - Gán thông tin phiên vào ClientSession.
 *   3. Phân quyền Quản trị viên (Admin):
 *      - Kiểm tra role == 'admin' trước khi cho phép gọi các lệnh ADMIN_*.
 *      - Xem danh sách tài khoản chờ duyệt / toàn bộ tài khoản.
 *      - Phê duyệt ('approved'), Từ chối ('rejected'), Khóa ('blocked') hoặc Mở khóa.
 *      - Cưỡng chế ngắt kết nối (kick) nếu tài khoản bị khóa đang online.
 * =============================================================================
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <ctype.h>
#include "../include/server.h"

/**
 * @brief Kiểm tra định dạng email trường ĐHBK Hà Nội theo vai trò.
 *
 * Quy định theo đặc tả dự án:
 * - Sinh viên (student) : Bắt buộc có đuôi "@sis.hust.edu.vn".
 * - Giảng viên (teacher) : Bắt buộc có đuôi "@hust.edu.vn" hoặc "@soict.hust.edu.vn".
 * - Quản trị viên (admin): Email @hust.edu.vn hoặc tài khoản admin mặc định.
 *
 * @param email Chuỗi email cần kiểm tra.
 * @param role Vai trò người dùng ("student", "teacher", "admin").
 * @return int 1 nếu hợp lệ, 0 nếu sai định dạng.
 */
int auth_validate_email(const char *email, const char *role) {
    if (!email || strlen(email) < 5) return 0;

    const char *at = strchr(email, '@');
    if (!at || at == email) return 0; // Phải có ký tự trước '@'

    if (strcasecmp(role, "student") == 0) {
        const char *domain = "@sis.hust.edu.vn";
        size_t dlen = strlen(domain);
        size_t elen = strlen(email);
        if (elen <= dlen) return 0;
        return (strcasecmp(email + elen - dlen, domain) == 0);
    } else if (strcasecmp(role, "teacher") == 0) {
        const char *domain1 = "@hust.edu.vn";
        const char *domain2 = "@soict.hust.edu.vn";
        size_t elen = strlen(email);
        size_t dlen1 = strlen(domain1);
        size_t dlen2 = strlen(domain2);

        if (elen > dlen1 && strcasecmp(email + elen - dlen1, domain1) == 0) return 1;
        if (elen > dlen2 && strcasecmp(email + elen - dlen2, domain2) == 0) return 1;
        return 0;
    } else if (strcasecmp(role, "admin") == 0) {
        return (strchr(email, '@') != NULL);
    }

    return 0;
}

/**
 * @brief Xử lý lệnh REGISTER đăng ký tài khoản từ client.
 *
 * Cú pháp bản tin: REGISTER <email> <pwd_hash> <fullname...> <role>
 *
 * @param client Con trỏ phiên kết nối của client.
 * @param params Chuỗi tham số phía sau lệnh REGISTER.
 * @param resp Buffer để ghi chuỗi phản hồi gửi về client.
 * @param resp_cap Dung lượng tối đa của buffer phản hồi.
 */
void auth_handle_register(ClientSession *client, const char *params, char *resp, int resp_cap) {
    if (client->is_authenticated) {
        snprintf(resp, resp_cap, "ERR|ALREADY_AUTHENTICATED|Ban da dang nhap roi\n");
        return;
    }

    if (!params || strlen(params) == 0) {
        snprintf(resp, resp_cap, "ERR|MISSING_PARAMETERS|Thieu tham so dang ky\n");
        return;
    }

    char buf[1024];
    strncpy(buf, params, sizeof(buf) - 1);
    buf[sizeof(buf) - 1] = '\0';

    /* 1. Tách email (token đầu tiên) */
    char *p = buf;
    while (*p == ' ') p++;
    char *email = p;
    char *space1 = strchr(p, ' ');
    if (!space1) {
        snprintf(resp, resp_cap, "ERR|BAD_FORMAT|Cu phap: REGISTER|<email>|<pwd_hash>|<fullname>|<role>\n");
        return;
    }
    *space1 = '\0';

    /* 2. Tách pwd_hash (token thứ hai) */
    p = space1 + 1;
    while (*p == ' ') p++;
    char *pwd_hash = p;
    char *space2 = strchr(p, ' ');
    if (!space2) {
        snprintf(resp, resp_cap, "ERR|BAD_FORMAT|Thieu mat khau hoac ho ten\n");
        return;
    }
    *space2 = '\0';

    /* 3. Tách fullname và role:
     * Vì fullname có thể chứa nhiều dấu cách (ví dụ: "Trần Văn An"), ta tìm dấu cách cuối cùng:
     * từ sau dấu cách cuối cùng là role, phần ở giữa space2 và last_space là fullname.
     */
    p = space2 + 1;
    while (*p == ' ') p++;
    char *fullname = p;
    char *last_space = strrchr(p, ' ');
    if (!last_space || last_space == p) {
        snprintf(resp, resp_cap, "ERR|BAD_FORMAT|Thieu vai tro (student/teacher)\n");
        return;
    }
    *last_space = '\0';
    char *role = last_space + 1;
    while (*role == ' ') role++;

    /* Chuẩn hóa role về chữ thường */
    for (char *c = role; *c; c++) *c = tolower((unsigned char)*c);

    /* 4. Kiểm tra tính hợp lệ */
    if (strcmp(role, "student") != 0 && strcmp(role, "teacher") != 0) {
        snprintf(resp, resp_cap, "ERR|INVALID_ROLE|Vai tro chi duoc la student hoac teacher\n");
        return;
    }

    if (!auth_validate_email(email, role)) {
        if (strcmp(role, "student") == 0) {
            snprintf(resp, resp_cap, "ERR|INVALID_EMAIL_DOMAIN|Sinh vien phai dung email @sis.hust.edu.vn\n");
        } else {
            snprintf(resp, resp_cap, "ERR|INVALID_EMAIL_DOMAIN|Giang vien phai dung email @hust.edu.vn\n");
        }
        return;
    }

    if (strlen(fullname) < 2 || strchr(fullname, '|') != NULL || strchr(fullname, ';') != NULL) {
        snprintf(resp, resp_cap, "ERR|INVALID_NAME|Ho va ten khong hop le\n");
        return;
    }

    /* 5. Kiểm tra email đã đăng ký chưa */
    UserRecord existing;
    if (db_user_find_by_email(email, &existing) == 1) {
        snprintf(resp, resp_cap, "ERR|EMAIL_ALREADY_EXISTS|Email nay da duoc su dung\n");
        return;
    }

    /* 6. Ghi tài khoản vào CSDL SQLite */
    int new_id = 0;
    if (db_user_create(email, pwd_hash, fullname, role, &new_id) != 0) {
        snprintf(resp, resp_cap, "ERR|DATABASE_ERROR|Loi khi luu tai khoan vao co so du lieu\n");
        return;
    }

    printf("[Auth] Đăng ký thành công: ID=%d, Email=%s, Role=%s, Trạng thái=PENDING\n", new_id, email, role);
    snprintf(resp, resp_cap, "OK|REGISTER_SUCCESS|Dang ky thanh cong, vui long cho Admin phe duyet\n");
}

/**
 * @brief Xử lý lệnh LOGIN đăng nhập từ client.
 *
 * Cú pháp bản tin: LOGIN <email> <pwd_hash>
 *
 * @param client Con trỏ phiên kết nối của client.
 * @param params Chuỗi tham số "<email> <pwd_hash>".
 * @param resp Buffer ghi chuỗi phản hồi.
 * @param resp_cap Dung lượng buffer phản hồi.
 */
void auth_handle_login(ClientSession *client, const char *params, char *resp, int resp_cap) {
    if (client->is_authenticated) {
        snprintf(resp, resp_cap, "ERR|ALREADY_AUTHENTICATED|Ket noi nay da dang nhap roi\n");
        return;
    }

    char email[64] = {0};
    char pwd_hash[65] = {0};

    if (sscanf(params, "%63[^|]|%64s", email, pwd_hash) != 2) {
        snprintf(resp, resp_cap, "ERR|BAD_FORMAT|Cu phap: LOGIN|<email>|<pwd_hash>\n");
        return;
    }

    /* 1. Tìm tài khoản trong CSDL */
    UserRecord user;
    int rc = db_user_find_by_email(email, &user);
    if (rc != 1) {
        snprintf(resp, resp_cap, "ERR|WRONG_CREDENTIALS|Email hoac mat khau khong chinh xac\n");
        return;
    }

    /* 2. So khớp mật khẩu băm SHA-256 */
    if (strcmp(user.password_hash, pwd_hash) != 0) {
        snprintf(resp, resp_cap, "ERR|WRONG_CREDENTIALS|Email hoac mat khau khong chinh xac\n");
        return;
    }

    /* 3. Kiểm tra trạng thái tài khoản */
    if (strcmp(user.status, "pending") == 0) {
        snprintf(resp, resp_cap, "ERR|ACCOUNT_PENDING|Tai khoan dang cho Admin phe duyet\n");
        return;
    }
    if (strcmp(user.status, "blocked") == 0 || strcmp(user.status, "rejected") == 0) {
        snprintf(resp, resp_cap, "ERR|ACCOUNT_BLOCKED|Tai khoan da bi khoa hoac bi tu choi\n");
        return;
    }

    /* 4. Chống đăng nhập trùng lặp (Multi-login check) */
    ClientSession *other = client_find_by_user_id(user.user_id);
    if (other != NULL && other->fd != client->fd) {
        snprintf(resp, resp_cap, "ERR|ALREADY_LOGGED_IN|Tai khoan nay dang duoc dang nhap o thiet bi khac\n");
        return;
    }

    /* 5. Gán trạng thái phiên đăng nhập vào ClientSession trong RAM Server */
    client->user_id = user.user_id;
    strncpy(client->username, user.username, sizeof(client->username) - 1);
    strncpy(client->fullname, user.fullname, sizeof(client->fullname) - 1);
    strncpy(client->role, user.role, sizeof(client->role) - 1);
    strncpy(client->status, user.status, sizeof(client->status) - 1);
    client->is_authenticated = 1;

    printf("[Auth] Đăng nhập thành công: UserID=%d, Email=%s, Role=%s\n", client->user_id, client->username, client->role);

    /* 6. Phản hồi chuẩn cho Client Python: OK|<ROLE>|<FULLNAME>|<USER_ID> */
    snprintf(resp, resp_cap, "OK|%s|%s|%d\n", client->role, client->fullname, client->user_id);
}

/**
 * @brief Xử lý lệnh LOGOUT đăng xuất.
 */
void auth_handle_logout(ClientSession *client, char *resp, int resp_cap) {
    if (!client->is_authenticated) {
        snprintf(resp, resp_cap, "ERR|NOT_AUTHENTICATED|Chua dang nhap\n");
        return;
    }

    printf("[Auth] Đăng xuất: UserID=%d, Email=%s\n", client->user_id, client->username);
    client->user_id = 0;
    client->is_authenticated = 0;
    client->username[0] = '\0';
    client->fullname[0] = '\0';
    client->role[0] = '\0';
    client->status[0] = '\0';

    snprintf(resp, resp_cap, "OK|LOGGED_OUT|Dang xuat thanh cong\n");
}

/**
 * @brief Xử lý lệnh ADMIN_LIST_USERS xem danh sách người dùng.
 *
 * Chỉ dành cho Admin. Hỗ trợ lọc theo: "pending", "approved", "blocked", hoặc "all".
 *
 * Phản hồi dạng:
 *   OK|USER_LIST|<count>|<id>;<email>;<name>;<role>;<status>;<created_at>|...
 */
void auth_handle_admin_list(ClientSession *client, const char *params, char *resp, int resp_cap) {
    /* 1. Kiểm tra quyền Quản trị viên (Admin) */
    if (!client->is_authenticated || strcasecmp(client->role, "admin") != 0) {
        snprintf(resp, resp_cap, "ERR|PERMISSION_DENIED|Chuc nang chi danh cho Quan tri vien (Admin)\n");
        return;
    }

    char filter[32] = "all";
    if (params && strlen(params) > 0) {
        sscanf(params, "%31s", filter);
    }
    if (strcmp(filter, "all") != 0 && strcmp(filter, "pending") != 0 &&
        strcmp(filter, "approved") != 0 && strcmp(filter, "blocked") != 0 &&
        strcmp(filter, "rejected") != 0) {
        snprintf(resp, resp_cap, "ERR|INVALID_FILTER|Bo loc trang thai khong hop le\n");
        return;
    }

    UserRecord users[128];
    int count = 0;
    if (db_user_get_list(filter, users, 128, &count) != 0) {
        snprintf(resp, resp_cap, "ERR|DB_QUERY_FAILED|Khong the truy van danh sach nguoi dung\n");
        return;
    }

    /* 2. Đóng gói danh sách thành chuỗi gửi về cho Client */
    int offset = snprintf(resp, resp_cap, "OK|USER_LIST|%d", count);
    for (int i = 0; i < count; i++) {
        int written = snprintf(resp + offset, resp_cap - offset,
                               "|%d;%s;%s;%s;%s;%s",
                               users[i].user_id,
                               users[i].username,
                               users[i].fullname,
                               users[i].role,
                               users[i].status,
                               users[i].created_at);
        if (written < 0 || written >= resp_cap - offset) {
            break; // Tránh tràn buffer
        }
        offset += written;
    }
    snprintf(resp + offset, resp_cap - offset, "\n");
}

/**
 * @brief Xử lý các thao tác quản trị tài khoản của Admin (Duyệt / Từ chối / Khóa / Mở khóa).
 *
 * Cú pháp:
 *   - ADMIN_APPROVE <user_id>
 *   - ADMIN_REJECT  <user_id>
 *   - ADMIN_LOCK    <user_id>
 *   - ADMIN_UNLOCK  <user_id>
 */
void auth_handle_admin_action(ClientSession *client, const char *cmd, const char *params, char *resp, int resp_cap) {
    /* 1. Kiểm tra quyền Admin */
    if (!client->is_authenticated || strcasecmp(client->role, "admin") != 0) {
        snprintf(resp, resp_cap, "ERR|PERMISSION_DENIED|Chuc nang chi danh cho Quan tri vien (Admin)\n");
        return;
    }

    int target_id = 0;
    if (!params || sscanf(params, "%d", &target_id) != 1 || target_id <= 0) {
        snprintf(resp, resp_cap, "ERR|INVALID_USER_ID|Ma nguoi dung khong hop le\n");
        return;
    }

    /* 2. Không cho phép tự khóa tài khoản của chính Admin */
    if (target_id == client->user_id && (strcmp(cmd, "ADMIN_LOCK") == 0 || strcmp(cmd, "ADMIN_REJECT") == 0)) {
        snprintf(resp, resp_cap, "ERR|CANNOT_LOCK_SELF|Khong the tu khoa tai khoan cua chinh minh\n");
        return;
    }

    /* 3. Kiểm tra user có tồn tại không */
    UserRecord target_user;
    if (db_user_find_by_id(target_id, &target_user) != 1) {
        snprintf(resp, resp_cap, "ERR|USER_NOT_FOUND|Khong tim thay nguoi dung co ID=%d\n", target_id);
        return;
    }

    /* 4. Thực thi hành động tương ứng */
    if (strcmp(cmd, "ADMIN_APPROVE") == 0) {
        db_user_update_status(target_id, "approved");
        printf("[Admin Action] Duyệt tài khoản ID=%d (%s)\n", target_id, target_user.username);
        snprintf(resp, resp_cap, "OK|USER_APPROVED|%d|Da phe duyet tai khoan thanh cong", target_id);
    } else if (strcmp(cmd, "ADMIN_REJECT") == 0) {
        db_user_update_status(target_id, "rejected");
        client_disconnect_by_user_id(target_id, "Tai khoan da bi Admin tu choi");
        printf("[Admin Action] Từ chối tài khoản ID=%d (%s)\n", target_id, target_user.username);
        snprintf(resp, resp_cap, "OK|USER_REJECTED|%d|Da tu choi tai khoan", target_id);
    } else if (strcmp(cmd, "ADMIN_LOCK") == 0) {
        db_user_update_status(target_id, "blocked");
        /* Cưỡng chế đăng xuất nếu tài khoản bị khóa đang online */
        client_disconnect_by_user_id(target_id, "Tai khoan cua ban da bi Admin khoa");
        printf("[Admin Action] Khóa tài khoản ID=%d (%s)\n", target_id, target_user.username);
        snprintf(resp, resp_cap, "OK|USER_LOCKED|%d|Da khoa tai khoan nguoi dung", target_id);
    } else if (strcmp(cmd, "ADMIN_UNLOCK") == 0) {
        db_user_update_status(target_id, "approved");
        printf("[Admin Action] Mở khóa tài khoản ID=%d (%s)\n", target_id, target_user.username);
        snprintf(resp, resp_cap, "OK|USER_UNLOCKED|%d|Da mo khoa tai khoan thanh cong", target_id);
    } else {
        snprintf(resp, resp_cap, "ERR|UNKNOWN_COMMAND|Lenh admin khong xac dinh");
    }
}

/* =============================================================================
 * Fallback stubs: Cho phép auth.c biên dịch độc lập khi main.c chưa cài đặt
 * các hàm quản lý socket/phiên mạng (Weak linking).
 * Khi teammate cài đặt hàm thật ở main.c, hàm ở main.c sẽ tự động ghi đè lên đây.
 * =============================================================================
 */
__attribute__((weak)) ClientSession *client_find_by_user_id(int user_id) {
    (void)user_id;
    return NULL;
}

__attribute__((weak)) void client_disconnect_by_user_id(int user_id, const char *reason) {
    (void)user_id;
    (void)reason;
}

