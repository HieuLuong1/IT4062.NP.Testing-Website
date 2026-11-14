#include "net_io.h"
#include "logger.h"
#include <sys/socket.h>
#include <errno.h>

void sessionReset(ClientSession *client){
    // Nếu không tồn tại client hoặc *client = NULL
    if(!client) return; 
    memset(client, 0, sizeof(ClientSession));
    client->fd = -1;
}

ssize_t sendAll(int fd, const void *buf, size_t len){
    if(fd < 0 || !buf) return -1;

    size_t totalSent = 0;
    const char *ptr = (const char *) buf;

    while(totalSent < len){
        // Cờ MSG_NOSIGNAL chặn SIGPIPE 
        ssize_t sent = send(fd, ptr + totalSent, len - totalSent, MSG_NOSIGNAL); 
        if(sent < 0){
            // Dữ liệu chưa gửi được qua mạng có thể là lỗi do HDH nên continue để gửi lại 
            if(errno == EINTR){
                continue;
            }
            return -1;
        }
        if(sent == 0) return -1; 
        totalSent += (size_t)sent; 
    }
    return (ssize_t) totalSent; 
}
// Gửi chuỗi sendAll đi và tự động gắn \n để kết thúc 1 lệnh gửi 
int sendLine(int fd, const char* line){
    if(fd < 0 || !line) return -1; 

    size_t len = strlen(line); 
    if(len > 0 && sendAll(fd, line, len) < 0) return -1; 
    if(len == 0 || line[len - 1] != '\n'){
        if(sendAll(fd, "\n", 1) < 0){
            return -1;
        }
    }
    return 0;
}

int sessionHandleStream(ClientSession *client){
    if(!client || client->fd < 0) return -1; 
    char temp[4096] = {0};
    ssize_t n = recv(client->fd, temp, sizeof(temp), 0);
    if(n == 0) return 0;
    if(n < 0){
        if(errno == EINTR || errno == EAGAIN || errno == EWOULDBLOCK) return 1; 
        return -1;
    }
    if(client->recv_len + (int)n >= BUFFER_SIZE){
        sendLine(client->fd, "ERR|LINE_TOO_LONG");
        return -1;
    }
    // Ghép n bytes mới đọc được hợp lệ vào đuôi của buffer 
    memcpy(client->recv_buf + client->recv_len, temp, (size_t)n);
    client->recv_len += n;
    client->recv_buf[client->recv_len] = '\0';

    char *newLinePtr = NULL;
    while((newLinePtr = memchr(client->recv_buf, '\n', (size_t)client->recv_len)) != NULL){
        int lineBytes = (int)(newLinePtr - client->recv_buf) + 1; 
        char line[MAX_LINE_LEN] = {0};
        if(lineBytes >= MAX_LINE_LEN){
            sendLine(client->fd, "ERR|COMMAND_TOO_LONG");
            return -1; 
        }
        memcpy(line, client->recv_buf, (size_t)lineBytes);
        line[lineBytes] = '\0';
        line[strcspn(line, "\r\n")] = '\0';

        if(strlen(line) > 0){
            char resp[BUFFER_SIZE] = {0};
            // Gọi đến hàm Dispatch để xử lí ý nghĩa câu lệnh, kết quả trả vào xâu resp 
            protocolDispatch(client, line, resp, sizeof(resp));
            int uid = client->is_authenticated ? client->user_id : -1; 
            if(strncmp(resp, "OK", 2) == 0 || strncmp(resp, "PONG", 4) == 0){
                loggerWrite(LOG_INFO, "NET", client->fd, uid, "RESP", "OK", "%s", resp);
            }
            else loggerWrite(LOG_WARN, "NET", client->fd, uid, "RESP", "FAIL", "%s", resp); 
            if(strlen(resp) > 0 && sendLine(client->fd, resp) < 0) return -1; 
        }
        int remaining = client->recv_len - lineBytes; 
        if(remaining > 0){
            memmove(client->recv_buf, newLinePtr + 1, (size_t)remaining); 
        }
        client->recv_len = remaining; 
        client->recv_buf[client->recv_len] = '\0';
    }
    return 1; 
}
