#ifndef SOICTEST_CONNECTION_H
#define SOICTEST_CONNECTION_H

#include <sys/types.h>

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
 * @brief Xử lý một lượt sự kiện đọc/ghi khi select() thông báo socket có dữ liệu.
 * 
 * @param[in] clientSocket File descriptor của client phát sinh sự kiện đọc.
 * @return int 
 *         -  0: Xử lý đọc và phản hồi thành công.
 *         - -1: Client đã ngắt kết nối (EOF) hoặc gặp lỗi mạng (báo hiệu Server đóng socket).
 */
int handle_client_io(int clientSocket);

#endif /* SOICTEST_CONNECTION_H */