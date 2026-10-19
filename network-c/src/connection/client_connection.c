/**
 * @file client_connection.c
 * @brief Xử lý cơ chế Vào/Ra (I/O) socket cho từng Client theo mô hình I/O Multiplexing (select).
 * @author Luong Quy Hieu (MSSV: 20235711)
 * @details 
 * - Hiện thực cơ chế gửi dòng dữ liệu TCP an toàn (send_all) chống nghẽn / partial send.
 * - Hiện thực hàm xử lý sự kiện I/O đơn lẻ (handle_client_io) khi vòng lặp select() 
 *   ở server phát hiện socket có dữ liệu sẵn sàng để đọc.
 */

#include "soictest/connection.h"

#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <sys/socket.h>

#define BUFFER_SIZE 4096

/**
 * @brief Gửi dữ liệu ra socket TCP (Output I/O), đảm bảo truyền tải đủ 100% số byte mong muốn.
 * @details TCP là giao thức hướng luồng (byte-stream), một lần gọi send() có thể chỉ gửi được 
 *          một phần dữ liệu (partial send) do bộ đệm mạng bị đầy. Hàm này sử dụng vòng lặp
 *          để gửi liên tục cho đến khi hết độ dài yêu cầu.
 * 
 * @param[in] socketFd File descriptor của socket TCP đích.
 * @param[in] data Bộ đệm chứa chuỗi dữ liệu nhị phân/ký tự cần gửi.
 * @param[in] length Tổng số byte bắt buộc phải gửi thành công.
 * @return ssize_t Tổng số byte thực tế đã gửi thành công, hoặc -1 nếu gặp lỗi socket/ngắt kết nối.
 */
ssize_t send_all(int socketFd, const char *data, size_t length) {
    /* Bước 1: Khởi tạo biến đếm số byte đã gửi thành công */
    size_t totalSent = 0;

    /* Bước 2: Vòng lặp truyền dữ liệu đến khi đủ số lượng yêu cầu */
    while (totalSent < length) {
        /* Bước 2.1: Gọi hàm send dịch chuyển con trỏ theo số byte đã gửi */
        ssize_t bytesSent = send(socketFd, data + totalSent, length - totalSent, 0);

        /* Bước 2.2: Kiểm tra và xử lý lỗi mạng */
        if (bytesSent < 0) {
            if (errno == EINTR) {
                continue; /* Bị ngắt bởi tín hiệu hệ thống, thử gửi lại */
            }
            return -1; /* Lỗi socket nghiêm trọng */
        }
        if (bytesSent == 0) {
            return -1; /* Phía đối tác đã chủ động đóng kết nối */
        }

        /* Bước 2.3: Tích lũy số byte vừa gửi thành công */
        totalSent += (size_t)bytesSent;
    }

    /* Bước 3: Hoàn tất truyền và trả về tổng số byte đã gửi */
    return (ssize_t)totalSent;
}

/**
 * @brief Xử lý một lượt sự kiện Vào/Ra (I/O) khi vòng lặp select() thông báo socket có dữ liệu.
 * @details Không sử dụng vòng lặp vô tận (non-blocking event-driven):
 *          Hàm chỉ thực hiện đúng một lần đọc (recv) dữ liệu vào và phản hồi kết quả ra mạng.
 * 
 * @param[in] clientSocket File descriptor của Client phát sinh sự kiện đọc.
 * @return int 0 nếu thành công, -1 nếu ngắt kết nối hoặc gặp lỗi.
 */
int handle_client_io(int clientSocket) {
    char buffer[BUFFER_SIZE];
    memset(buffer, 0, sizeof(buffer));

    /* Bước 1: Tiếp nhận dữ liệu từ Client (Input I/O) */
    ssize_t bytesReceived = recv(clientSocket, buffer, sizeof(buffer) - 1, 0);

    /* Bước 2: Phân loại trạng thái và xử lý dữ liệu */
    if (bytesReceived > 0) {
        /* Bước 2.1: Chuẩn hóa chuỗi ký tự nhận được */
        buffer[bytesReceived] = '\0';
        printf("[RECV FD %d]: %s\n", clientSocket, buffer);
        fflush(stdout);

        /* Bước 2.2: Phản hồi dữ liệu ra mạng cho Client (Output I/O) */
        const char *response = "SUCCESS\n";
        if (send_all(clientSocket, response, strlen(response)) < 0) {
            perror("[ERR] send_all failed");
            return -1;
        }
        return 0;
    } else if (bytesReceived == 0) {
        /* Bước 2.3: Client chủ động ngắt kết nối an toàn (Graceful shutdown) */
        printf("[INFO] Client (FD: %d) đã ngắt kết nối.\n", clientSocket);
        fflush(stdout);
        return -1;
    } else {
        /* Bước 2.4: Xử lý lỗi đọc socket */
        if (errno != EINTR) {
            perror("[ERR] recv failed");
            return -1;
        }
        return 0;
    }
}