#include "soictest/config.h"
#include <curl/curl.h>
#include <stdio.h>
#include <stdlib.h>

/* Khai báo nguyên mẫu hàm khởi chạy server để tránh warning compiler */
int start_network_server(int port);

int main(int argc, char *argv[]) {
    const struct app_config config = load_config();
    int port = config.port;

    /* Ưu tiên lấy port từ tham số dòng lệnh nếu người dùng có truyền vào */
    if (argc >= 2) {
        port = atoi(argv[1]);
        if (port <= 0 || port > 65535) {
            fprintf(stderr, "[ERROR] Cổng mạng không hợp lệ: %s (Cần trong khoảng 1 - 65535)\n", argv[1]);
            return 1;
        }
    }

    if (curl_global_init(CURL_GLOBAL_DEFAULT) != CURLE_OK) {
        fprintf(stderr, "Could not initialize libcurl\n");
        return 1;
    }

    return start_network_server(port);
}