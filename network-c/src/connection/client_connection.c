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
#include "soictest/message.h"
#include "soictest/message_dispatcher.h"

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
 * @details select báo lượt đọc sẵn sàng; hàm nhận một khối rồi trả về vòng sự kiện.
 *          Socket/send và lời gọi HTTP Java vẫn blocking, không gọi đây là async hoàn toàn.
 * 
 * @param[in,out] client Trạng thái socket/buffer riêng của Client phát sinh sự kiện đọc.
 * @return int 0 nếu thành công, -1 nếu ngắt kết nối hoặc gặp lỗi.
 */
int handle_client_io(ClientSession *client) {
    char tempBuf[BUFFER_SIZE];
    memset(tempBuf, 0, sizeof(tempBuf));

    /* Bước 1: Tiếp nhận dữ liệu từ Client (Input I/O) */
    ssize_t bytesReceived = recv(client->socketFd, tempBuf, sizeof(tempBuf) - 1, 0);

    /* Bước 2: Phân loại trạng thái và xử lý dữ liệu */
    if (bytesReceived == 0) {
        /* Bước 2.3: Client chủ động ngắt kết nối an toàn (Graceful shutdown) */
        printf("[INFO] Client (FD: %d) đã ngắt kết nối.\n", client->socketFd);
        fflush(stdout);
        return -1;
    } else if(bytesReceived < 0) {
        /* Bước 2.4: Xử lý lỗi đọc socket */
        if (errno == EINTR) {
            return 0; // Bị ngắt bởi signal -> bỏ qua, chờ lượt select sau
        }
        perror("[ERR] recv failed");
        return -1;
    }
    /* Bước 3: Kiểm tra an toàn chống tràn bộ đệm dòng (Buffer Overflow) */
    if (client->bufferLen + (size_t)bytesReceived >= sizeof(client->buffer)) {
        fprintf(stderr, "[ERR] Tràn stream buffer trên FD %d!\n", client->socketFd);
        return -1;
    }
    /* Bước 4: Tích lũy byte vừa nhận vào cuối stream buffer của client */
    memcpy(client->buffer + client->bufferLen, tempBuf, (size_t)bytesReceived);
    client->bufferLen += (size_t)bytesReceived;
    
    /* Bước 5: Bóc tách từng thông điệp hoàn chỉnh kết thúc bằng '\n' */
    char *lineEnd = NULL;
    while ((lineEnd = memchr(client->buffer, '\n', client->bufferLen)) != NULL) {
        /* Tính toán độ dài chính xác của một thông điệp (từ đầu buffer đến trước '\n') */
        size_t lineLength = (size_t)(lineEnd - client->buffer);

        /* Trích xuất chuỗi bản tin hoàn chỉnh */
        char message[STREAM_BUFFER_SIZE];
        if (lineLength < sizeof(message)) {
            memcpy(message, client->buffer, lineLength);
            message[lineLength] = '\0';

            /* Loại bỏ ký tự '\r' nếu client dùng định dạng dòng Windows (\r\n) */
            if (lineLength > 0 && message[lineLength - 1] == '\r') {
                message[lineLength - 1] = '\0';
            }

            /* Không log JSON: AUTH/thông điệp thi có token bí mật.
             * Dùng parser và dispatcher sẵn có để chuyển nghiệp vụ sang Java. */
            struct json_object *request = parse_client_message(message, strlen(message));
            struct json_object *response;
            if (request == NULL) {
                response = json_tokener_parse("{\"version\":1,\"type\":\"ERROR\",\"code\":\"INVALID_JSON\"}");
            } else {
                response = dispatch_client_message(request);
                json_object_put(request); /* Dispatcher đã dùng xong request. */
            }
            if (response == NULL) return -1;
            /* Chuỗi thuộc object response, gửi xong mới json_object_put. */
            const char *json = json_object_to_json_string_ext(response, JSON_C_TO_STRING_PLAIN);
            int failed = json == NULL || send_all(client->socketFd, json, strlen(json)) < 0 ||
                         send_all(client->socketFd, "\n", 1) < 0;
            json_object_put(response);
            if (failed) return -1;
        }

        /* Bước 5.2: Dồn phần byte còn lại chưa xử lý lên đầu buffer */
        size_t processedBytes = lineLength + 1; /* Tính cả ký tự '\n' */
        client->bufferLen -= processedBytes;
        memmove(client->buffer, client->buffer + processedBytes, client->bufferLen);
    }

    /* Hoàn tất lượt xử lý sự kiện I/O, nhường quyền điều khiển lại cho select() */
    return 0;
}