/**
 * @file network_server.c
 * @brief Module khởi tạo socket TCP và điều phối sự kiện I/O theo mô hình đơn luồng (select).
 * @details 
 * - Lắng nghe kết nối TCP trên một socket duy nhất (listenSocket).
 * - Sử dụng I/O Multiplexing với hàm select() để giám sát đồng thời kết nối mới và dữ liệu đến.
 * - Quản lý tập hợp Client Socket thông qua mảng và cấu trúc fd_set trên một luồng duy nhất (Single-thread).
 */

#include "soictest/connection.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <signal.h>
#include <errno.h>
#include <arpa/inet.h>
#include <sys/socket.h>
#include <sys/select.h>

#define MAX_CLIENTS 64
#define LISTEN_BACKLOG 128

/**
 * @brief Khởi động TCP Server đơn luồng dùng select() để điều phối vào/ra (I/O).
 * 
 * @param[in] port Số hiệu cổng mạng Server mở để lắng nghe.
 * @return int Trả về 0 khi kết thúc bình thường, hoặc -1 nếu xảy ra lỗi khởi tạo socket.
 */
int start_network_server(int port) {
    /* Bước 1: Xử lý tín hiệu hệ thống */
    /* Bỏ qua SIGPIPE để tránh tiến trình server bị dừng đột ngột khi client ngắt kết nối */
    signal(SIGPIPE, SIG_IGN);

    /* Bước 2: Khởi tạo socket lắng nghe TCP */
    int listenSocket = socket(AF_INET, SOCK_STREAM, 0);
    if (listenSocket < 0) {
        perror("[ERR] socket creation failed");
        return -1;
    }

    /* Bật cấu hình tái sử dụng cổng mạng (SO_REUSEADDR) */
    int opt = 1;
    if (setsockopt(listenSocket, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt)) < 0) {
        perror("[ERR] setsockopt failed");
        close(listenSocket);
        return -1;
    }

    /* Bước 3: Ràng buộc địa chỉ IP và số hiệu cổng (bind) */
    struct sockaddr_in serverAddr;
    memset(&serverAddr, 0, sizeof(serverAddr));
    serverAddr.sin_family = AF_INET;
    serverAddr.sin_addr.s_addr = htonl(INADDR_ANY);
    serverAddr.sin_port = htons((uint16_t)port);

    if (bind(listenSocket, (struct sockaddr *)&serverAddr, sizeof(serverAddr)) < 0) {
        perror("[ERR] bind failed");
        close(listenSocket);
        return -1;
    }

    /* Bước 4: Chuyển socket sang trạng thái lắng nghe kết nối (listen) */
    if (listen(listenSocket, LISTEN_BACKLOG) < 0) {
        perror("[ERR] listen failed");
        close(listenSocket);
        return -1;
    }

    printf("[INFO] Server (select đơn luồng) listening on port %d...\n", port);
    fflush(stdout);

    /* Bước 5: Khởi tạo mảng quản lý các phiên làm việc của client (kèm bộ đệm truyền dòng) */
    ClientSession clients[MAX_CLIENTS];
    for (int i = 0; i < MAX_CLIENTS; i++) {
        clients[i].socketFd = 0;
        clients[i].bufferLen = 0;
    }
    fd_set readfds;

    /* Bước 6: Vòng lặp sự kiện I/O Multiplexing (select loop) */
    while (1) {
        /* Xóa sạch các bit trước mỗi chu kỳ do select() làm biến đổi readfds */
        FD_ZERO(&readfds);

        /* Bước 6.1: Đưa listening socket vào tập cần theo dõi */
        FD_SET(listenSocket, &readfds);
        int maxFd = listenSocket;

        /* Bước 6.2: Đưa các socket client đang kết nối vào tập theo dõi */
        for (int i = 0; i < MAX_CLIENTS; i++) {
            int sd = clients[i].socketFd;
            if (sd > 0) {
                FD_SET(sd, &readfds);
            }
            if (sd > maxFd) {
                maxFd = sd;
            }
        }

        /* Bước 6.3: Chờ sự kiện đọc sẵn sàng trên ít nhất một file descriptor */
        int activity = select(maxFd + 1, &readfds, NULL, NULL, NULL);

        if (activity < 0 && errno != EINTR) {
            perror("[ERR] select error");
            continue;
        }

        /* Bước 6.4: Xử lý sự kiện có kết nối mới gửi tới listening socket */
        if (FD_ISSET(listenSocket, &readfds)) {
            struct sockaddr_in clientAddr;
            socklen_t clientLen = sizeof(clientAddr);
            int newSocket = accept(listenSocket, (struct sockaddr *)&clientAddr, &clientLen);

            if (newSocket >= 0) {
                char clientIp[INET_ADDRSTRLEN];
                inet_ntop(AF_INET, &clientAddr.sin_addr, clientIp, sizeof(clientIp));
                int clientPort = ntohs(clientAddr.sin_port);

                printf("[CONNECT] Client %s:%d connected (Socket FD: %d)\n",
                       clientIp, clientPort, newSocket);
                fflush(stdout);

                /* Thêm descriptor mới vào mảng clientSockets */
                int added = 0;
                for (int i = 0; i < MAX_CLIENTS; i++) {
                    if (clients[i].socketFd == 0) {
                        clients[i].socketFd = newSocket;
                        clients[i].bufferLen = 0; /* Reset kích thước bộ đệm dòng */
                        added = 1;
                        break;
                    }
                }

                if (!added) {
                    printf("[WARN] Server đạt giới hạn kết nối (%d), từ chối FD: %d\n",
                           MAX_CLIENTS, newSocket);
                    close(newSocket);
                }
            }
        }

        /* Bước 6.5: Xử lý sự kiện có dữ liệu gửi đến từ một trong các client socket */
        for (int i = 0; i < MAX_CLIENTS; i++) {
            int sd = clients[i].socketFd;
            if (sd > 0 && FD_ISSET(sd, &readfds)) {
                /* Gọi hàm I/O xử lý đọc và phản hồi dữ liệu.
                 * Nếu trả về < 0 tức là client đã ngắt kết nối hoặc gặp lỗi:
                 * Server tiến hành đóng descriptor và xóa vị trí khỏi mảng. */
                if (handle_client_io(&clients[i]) < 0) {
                    close(sd);
                    clients[i].socketFd = 0;
                    clients[i].bufferLen = 0;
                }
            }
        }
    }

    /* Bước 7: Đóng socket lắng nghe khi kết thúc vòng đời server */
    close(listenSocket);
    return 0;
}