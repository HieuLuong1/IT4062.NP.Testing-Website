#ifndef SOICTEST_CONNECTION_H
#define SOICTEST_CONNECTION_H

#include <sys/types.h>

#define STREAM_BUFFER_SIZE 65536

/**
 * @brief Cấu trúc phiên làm việc của từng Client, lưu trữ bộ đệm truyền dòng độc lập.
 */
typedef struct {
    int socketFd;
    char buffer[STREAM_BUFFER_SIZE]; // Vùng nhớ gom dữ liệu dở dang
    size_t bufferLen;                // Số byte hiện có trong buffer
} ClientSession;

/**
 * @brief Gửi toàn bộ dữ liệu ra socket TCP, đảm bảo truyền tải đủ 100% số byte mong muốn.
 * 
 * @param[in] socketFd File descriptor của socket TCP đích.
 * @param[in] data Bộ đệm chứa chuỗi dữ liệu cần gửi.
 * @param[in] length Tổng số byte bắt buộc phải gửi.
 * @return ssize_t Tổng số byte đã gửi thành công, hoặc -1 nếu gặp lỗi socket/ngắt kết nối.
 */
ssize_t send_all(int socketFd, const char *data, size_t length);
/**
 * @brief Đọc một khối khi select báo sẵn sàng, ghép các dòng hoàn chỉnh kết thúc bằng '\n'.
 * @return int 0 nếu thành công, -1 nếu ngắt kết nối hoặc gặp lỗi.
 */
int handle_client_io(ClientSession *client);

#endif /* SOICTEST_CONNECTION_H */