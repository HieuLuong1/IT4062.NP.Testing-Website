/* Kiểm thử tạo phòng trên SQLite trong RAM, không thay đổi database thật.
 * Chạy từ thư mục gốc bằng make -C server test-room.
 */
#include "exam_room.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/** @brief Nạp schema thật để kiểm tra đúng ràng buộc của dự án. */
static void load_schema(sqlite3 *db) {
    FILE *file = fopen("server/data/schema.sql", "rb");
    assert(file);
    assert(fseek(file, 0, SEEK_END) == 0);
    long length = ftell(file);
    assert(length > 0);
    rewind(file);
    char *sql = malloc((size_t)length + 1);
    assert(sql);
    assert(fread(sql, 1, (size_t)length, file) == (size_t)length);
    sql[length] = '\0';
    fclose(file);
    assert(sqlite3_exec(db, sql, NULL, NULL, NULL) == SQLITE_OK);
    free(sql);
}

int main(void) {
    sqlite3 *db = NULL;
    assert(sqlite3_open(":memory:", &db) == SQLITE_OK); /* DB trong RAM, không ghi dữ liệu chính. */
    load_schema(db); /* Kiểm thử theo schema thật thay vì tự tạo bảng đơn giản hơn. */
    assert(sqlite3_exec(db,
        "INSERT INTO users(user_id,username,password_hash,fullname,role,status) VALUES"
        "(1,'teacher','hash','GV','teacher','approved'),"
        "(2,'student','hash','SV','student','approved'),"
        "(3,'pending','hash','GV','teacher','pending');"
        "INSERT INTO teachers(teacher_id) VALUES(1),(3);",
        NULL, NULL, NULL) == SQLITE_OK);
    char reply[ROOM_REPLY_SIZE];
    const char *valid = "CREATE_ROOM|  Phòng thi 'LTM'  |official|private";
    assert(room_handle_create(db, 0, valid, reply, sizeof(reply)) == -1);
    assert(strstr(reply, "UNAUTHENTICATED"));
    assert(room_handle_create(db, 2, valid, reply, sizeof(reply)) == -1);
    assert(strstr(reply, "FORBIDDEN"));
    assert(room_handle_create(db, 3, valid, reply, sizeof(reply)) == -1);
    assert(strstr(reply, "FORBIDDEN"));

    const char *invalid[] = {
        "CREATE_ROOM||official|private", "CREATE_ROOM|   |official|private",
        "CREATE_ROOM|Test|REAL|public", "CREATE_ROOM|Test|official|other",
        "CREATE_ROOM|Test|official", "CREATE_ROOM|Test|official|public|extra",
        "CREATE_ROOM|Test\nInjected|official|public",
    };
    for (size_t i = 0; i < sizeof(invalid) / sizeof(invalid[0]); i++)
        assert(room_handle_create(db, 1, invalid[i], reply, sizeof(reply)) == -1);
    char too_long[300];
    memset(too_long, 'a', sizeof(too_long));
    memcpy(too_long, "CREATE_ROOM|", 12);
    strcpy(too_long + 213, "|official|public");
    assert(room_handle_create(db, 1, too_long, reply, sizeof(reply)) == -1);

    /* Tạo nhiều phòng để kiểm tra hình dạng mã và ràng buộc duy nhất. */
    for (int i = 0; i < 100; i++) {
        assert(room_handle_create(db, 1, valid, reply, sizeof(reply)) == 0);
        long long id;
        char code[7];
        assert(sscanf(reply, "OK|CREATE_ROOM|%lld|%6[a-zA-Z0-9]", &id, code) == 2);
        assert(id > 0 && strlen(code) == 6);
    }
    assert(room_handle_create(db, 1, "CREATE_ROOM|Luyện tập|practice|public", reply, sizeof(reply)) == 0);
    sqlite3_stmt *stmt = NULL;
    assert(sqlite3_prepare_v2(db,
        "SELECT count(*), count(DISTINCT room_code) FROM exam_rooms WHERE managed_by=1",
        -1, &stmt, NULL) == SQLITE_OK);
    assert(sqlite3_step(stmt) == SQLITE_ROW);
    assert(sqlite3_column_int(stmt, 0) == 101 && sqlite3_column_int(stmt, 1) == 101);
    sqlite3_finalize(stmt);
    assert(sqlite3_prepare_v2(db, "SELECT room_name FROM exam_rooms WHERE room_id=1", -1, &stmt, NULL) == SQLITE_OK);
    assert(sqlite3_step(stmt) == SQLITE_ROW);
    assert(!strcmp((const char *)sqlite3_column_text(stmt, 0), "Phòng thi 'LTM'"));
    sqlite3_finalize(stmt);

    /* DB lỗi phải trả lỗi, không báo thành công. */
    assert(sqlite3_exec(db, "DROP TABLE exam_rooms", NULL, NULL, NULL) == SQLITE_OK);
    assert(room_handle_create(db, 1, valid, reply, sizeof(reply)) == -1);
    assert(strstr(reply, "DATABASE_ERROR"));
    sqlite3_close(db);
    puts("PASS: create room, permissions, validation, UTF-8, uniqueness, DB errors");
    return 0;
}
