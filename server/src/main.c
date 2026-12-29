#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h> // Cung cấp close() để đóng socket tránh rò rỉ dữ liệu 
#include <fcntl.h> // Cấu hình non blocking với cờ O_NONBLOCK để không bị treo khi accept 
#include <errno.h> 
#include <time.h>
#include <sys/types.h> // Cung cấp các kiểu dữ liệu hệ thống
#include <sys/socket.h> 
#include <netinet/in.h>
#include <arpa/inet.h>
#include <poll.h> // Sử dụng cơ chế poll thay vì select 
#include <signal.h> // Xử lí sigpipe

#include "server.h"
#include "net_io.h"
#include "logger.h"
#include "room_lobby.h"

#define IDLE_LONGEST_TIMEOUT 60 // Ngưỡng lâu nhất để giữ gói tin 

static ClientSession g_clients[MAX_CLIENTS]; 
static time_t g_last_active[MAX_CLIENTS]; // Mảng lưu mốc thời gian cuối cùng của người dùng 
static struct pollfd g_pfds[MAX_CLIENTS + 1];

static int setNonBlocking(int fd){
    // Đọc toàn bộ cờ hiện tại trong hệ thống
    int flags = fcntl(fd, F_GETFL, 0);
    if(flags < 0) return -1; 
    return fcntl(fd, F_SETFL, flags | O_NONBLOCK); 
}

// pfds: Mảng theo dõi sự kiện của poll 
static void closeClientSlot(struct pollfd *g_pfds, int slotIdx, const char *reason){
    int fd = g_pfds[slotIdx + 1].fd; 
    if(fd >= 0){
        printf("DISCONNECT fd = %d reason = %s\n", fd, reason); 
        close(fd);
        g_pfds[slotIdx + 1].fd = -1;
        g_pfds[slotIdx + 1].revents = 0; 
    }
    int uid = g_clients[slotIdx].is_authenticated ? g_clients[slotIdx].user_id : -1;
    loggerWrite(LOG_INFO, "NET", fd, uid, "CLIENT_DISCONNECT", "OK", "DISCONNECT fd = %d reason = %s", fd, reason);
    sessionReset(&g_clients[slotIdx]); // Xóa trạng thái đăng nhập, set fd = -1 đối với client ở vị trí đó 
    g_last_active[slotIdx] = 0; 
}

ClientSession* client_find_by_user_id(int user_id){
    if(user_id <= 0) return NULL;
    for(int i = 0; i < MAX_CLIENTS; i++){
        if(g_clients[i].fd >= 0 && g_clients[i].is_authenticated && g_clients[i].user_id == user_id){
            return &g_clients[i];
        }
    }
    return NULL;
}

void client_disconnect_by_user_id(int user_id, const char* reason){
    if(user_id <= 0) return;
    for(int i = 0; i < MAX_CLIENTS; i++){
        if(g_clients[i].fd >= 0 && g_clients[i].is_authenticated && g_clients[i].user_id == user_id){
            char msg[256] = {0};
            snprintf(msg, sizeof(msg), "ERR|KICKED|%s", reason ? reason : "DISCONNECTED BY ADMIN");
            sendLine(g_clients[i].fd, msg);
            closeClientSlot(g_pfds, i, "Kicked by admin");
        }
    }
}

int main(int argc, char *argv[]){
    signal(SIGPIPE, SIG_IGN);
    int port = (argc > 1) ? atoi(argv[1]) : DEFAULT_PORT; 
    for(int i = 0; i < MAX_CLIENTS; i++){
        sessionReset(&g_clients[i]);
        g_last_active[i] = 0; 
    }
    if(db_init(DB_FILE_PATH) < 0){
        fprintf(stderr, "Cannot open DB\n"); /* Đúng chữ ký fprintf để server build được. */
        return 1;
    }
    if(loggerInit("server.log") != 0){
        fprintf(stderr, "Cannot open log file\n");
        return 1;
    }
    int listener_fd = socket(AF_INET, SOCK_STREAM, 0);
    if(listener_fd < 0){
        perror("socket");
        return 1; 
    }
    // Cho phép sử dụng lại địa chỉ server cũ nếu bị dừng đột ngột tránh TIME WAIT 
    int opt = 1; 
    setsockopt(listener_fd, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt)); 
    
    if(setNonBlocking(listener_fd) < 0){
        perror("O_NONBLOCK listener_fd"); 
        close(listener_fd); 
        return 1; 
    }
    struct sockaddr_in server_addr; 
    memset(&server_addr, 0, sizeof(server_addr)); 
    server_addr.sin_family = AF_INET; // IPv4 
    server_addr.sin_addr.s_addr = INADDR_ANY; 
    server_addr.sin_port = htons(port); 

    if(bind(listener_fd, (struct sockaddr *)&server_addr, sizeof(server_addr)) < 0){
        perror("bind");
        close(listener_fd);
        return 1; 
    }
    if(listen(listener_fd, 501) < 0){
        perror("listen");
        close(listener_fd);
        return 1; 
    }
    printf("Server is running on port %d\n", port);
    loggerWrite(LOG_INFO, "SYS", listener_fd, -1, "SERVER_START", "OK", "Server is running on port %d", port);
    // Cơ chế poll 
    //struct pollfd pfds[MAX_CLIENTS + 1]; 
    g_pfds[0].fd = listener_fd; 
    g_pfds[0].events = POLLIN; // Quan tâm sự kiện có kết nối tới 
    for(int i = 1; i <= MAX_CLIENTS; i++){
        g_pfds[i].fd = -1;
        g_pfds[i].events = POLLIN;  
    } 
    // Kiểm tra thời gian hết giờ làm bài của bài thi
    time_t last_expiry_check = 0;
    while(1){
        for(int i = 0; i < MAX_CLIENTS; i++){
            if(g_pfds[i + 1].fd >= 0){
                // Khai báo POLLIN cho các socket đang kết nối
                g_pfds[i + 1].events = POLLIN;
                // Đối với các client chưa gửi hết dữ liệu, khai báo thêm cờ POLLOUT bắt sự kiện đã tiêu hóa xong bộ đệm
                if(g_clients[i].out_len > g_clients[i].out_sent){
                    g_pfds[i + 1].events |= POLLOUT;
                }
            }
        }
        // ready để lưu số lượng socket đang có sự kiện xảy ra
        // Tự động sau 5000ms sẽ tự động gọi server dậy 
        int ready = poll(g_pfds, MAX_CLIENTS + 1, 5000); 
        if(ready < 0){
            if(errno == EINTR) continue; 
            perror("poll");
            loggerWrite(LOG_ERROR, "SYS", listener_fd, -1, "SERVER_POLL", "FAIL", strerror(errno));
            break;
        }
        time_t now = time(NULL);
        // Phần của Hưng tự động xử lý phòng đã hết giờ
        if (now != last_expiry_check) {
            if (room_lobby_expire_sessions(db_get_connection()) < 0)
                loggerWrite(LOG_WARN, "SESSION", -1, -1, "EXPIRE", "FAIL", "Cannot expire sessions");
            last_expiry_check = now;
        }
        // Xử lí client mới kết nối đến
        // ready chỉ đếm số tín hiệu được báo qua socket, không phải số lượng client kết nối tới
        if(ready > 0 && (g_pfds[0].revents & POLLIN)){
            while(1){
                struct sockaddr_in cli_addr; 
                socklen_t cli_len = sizeof(cli_addr); 
                int new_fd = accept(listener_fd, (struct sockaddr *)&cli_addr, &cli_len); 
                if(new_fd < 0){
                    if(errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR) break; 
                    perror("accept");
                    loggerWrite(LOG_ERROR, "SYS", listener_fd, -1, "SERVER_ACCEPT", "FAIL", strerror(errno)); 
                    break; 
                } 
                if(setNonBlocking(new_fd) < 0){
                    close(new_fd);
                    continue; 
                }
                int added = 0; 
                for(int i = 0; i < MAX_CLIENTS; i++){
                    if(g_clients[i].fd < 0){
                        sessionReset(&g_clients[i]);
                        g_clients[i].fd = new_fd;
                        g_last_active[i] = now; 
                        g_pfds[i + 1].fd = new_fd; 
                        g_pfds[i + 1].events = POLLIN; 
                        added = 1; 
                        printf("CONNECTED %s:%d (fd=%d) to slot %d\n", inet_ntoa(cli_addr.sin_addr), ntohs(cli_addr.sin_port), new_fd, i);
                        loggerWrite(LOG_INFO, "NET", new_fd, -1, "CLIENT_CONNECT", "OK", "CONNECTED %s:%d (fd=%d) to slot %d", inet_ntoa(cli_addr.sin_addr), ntohs(cli_addr.sin_port), new_fd, i);
                        break;
                    }
                }
                if(!added){
                    sendLine(new_fd, "ERR|SERVER_FULL");
                    loggerWrite(LOG_WARN, "NET", new_fd, -1, "CLIENT_CONNECT", "FAIL", "Server Is Full");
                    close(new_fd);
                }
            }
            ready--;
        }
        // Xử lí các tín hiệu gửi đến từ các clients đã có sẵn
        for(int i = 0; i < MAX_CLIENTS && ready > 0; i++){
            if(g_pfds[i + 1].fd < 0 || g_pfds[i + 1].revents == 0) continue; 
            ready--; // Ngoài pfds[0] mọi pfds chỉ quản lí 1 socket nên mỗi lần thực thi đều giảm ready đi 1 đơn vị 
            // Nếu client gửi tín hiệu POLLIN 
            if(g_pfds[i + 1].revents & (POLLIN | POLLHUP | POLLERR)){
                int status = sessionHandleStream(&g_clients[i]);
                if(status > 0) g_last_active[i] = now; 
                else if(status == 0) closeClientSlot(g_pfds, i, "Client stop connecting"); 
                else { closeClientSlot(g_pfds, i, "Error from client"); continue; }
            }
            // Nếu client gửi tín hiệu POLLOUT
            if(g_pfds[i + 1].fd >= 0 && (g_pfds[i + 1].revents & POLLOUT)){
                int fret = flushOut(&g_clients[i]);
                int uid = g_clients[i].is_authenticated ? g_clients[i].user_id : -1;
                if(fret < 0){
                    loggerWrite(LOG_WARN, "NET", g_clients[i].fd, uid, "SEND_FLUSH", "FAIL", "Error flushing output");
                    closeClientSlot(g_pfds, i, "Error flushing output");
                } else if(fret == 1) {
                    loggerWrite(LOG_INFO, "NET", g_clients[i].fd, uid, "SEND_FLUSH", "OK", "Flushed remaining output buffer");
                    g_last_active[i] = now;
                } else {
                    g_last_active[i] = now; // Vẫn còn đang gửi dở (EAGAIN), chờ POLLOUT lượt sau
                }
            }
        }
        // Kiểm tra kết nối có bị ngắt không. Nếu client đã bị lỗi (tồn tại dữ liệu đọc nhưng mãi không hoàn tất xâu nhận đủ để gửi)
        // thì server chủ động gửi timeout rồi đóng kết nối. 
        for(int i = 0; i < MAX_CLIENTS; i++){
            if(g_clients[i].fd >= 0 && g_clients[i].recv_len > 0){
                if(now - g_last_active[i] > IDLE_LONGEST_TIMEOUT){
                    sendLine(g_clients[i].fd, "ERR|TIMEOUT"); 
                    closeClientSlot(g_pfds, i, "Timeout incompleted packet");
                }
            }
        }
    }
    close(listener_fd);
    loggerWrite(LOG_INFO, "SYS", listener_fd, -1, "SERVER_STOP", "OK", "Server Is Stopped");
    loggerClose();
    db_close();
    return 0;
}


