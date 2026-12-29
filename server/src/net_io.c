#include "net_io.h"
#include "logger.h"
#include <sys/socket.h>
#include <errno.h>

static unsigned long gReqSeq = 0;

void sessionReset(ClientSession *client){
    // Nếu không tồn tại client hoặc *client = NULL
    if(!client) return; 
    if(client->bin_fp){
        fclose(client->bin_fp);
        client->bin_fp = NULL;
    }
    // Xóa file ảnh đang gửi dở 
    if(client->binaryMode && client->binaryRemaining > 0 && client->imageName[0] != '\0'){
        char path[512] = {0};
        snprintf(path, sizeof(path), "%s/%s", IMAGE_DIR_PATH, client->imageName);
        remove(path);
    }
    memset(client, 0, sizeof(ClientSession));
    client->fd = -1;
}

ssize_t sendAll(int fd, const void *buf, size_t len){
    if(fd < 0 || !buf) return -1;

    size_t totalSent = 0;
    const char *ptr = (const char *) buf;

    while(totalSent < len){
        // Cờ MSG_NOSIGNAL chặn SIGPIPE, tín hiệu tắt server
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

int flushOut(ClientSession *client){
    while(client->out_sent < client->out_len){
        ssize_t n = send(client->fd, client->out_buf + client->out_sent, (size_t)(client->out_len - client->out_sent), MSG_NOSIGNAL);
        if(n > 0) client->out_sent += (int)n;
        else if(n < 0){
            if(errno == EINTR) continue;
            if(errno == EAGAIN || errno == EWOULDBLOCK) return 0; // Bộ đệm của mạng client đã đầy 
            return -1;
        }
        else return -1;
    }
    // Gửi sạch rồi thì reset bộ đệm
    client->out_len = 0;
    client->out_buf[0] = '\0';
    client->out_sent = 0;
    return 1;
}

int queueLine(ClientSession *client, const char *line){
    if(!client || client->fd < 0 || !line) return -1;
    size_t len = strlen(line);
    // Bỏ dấu xuống dòng dư thừa
    while (len > 0 && (line[len - 1] == '\n' || line[len - 1] == '\r')) len--; 
    if (len == 0) return 0; // Không gửi dòng trống
    // Nếu vượt quá độ dài bộ đệm, + 1 cho kí tự \n cần phải gửi đi nhằm kết thúc xâu response
    if (client->out_len + len + 1 > BUFFER_SIZE) return -1; // Tràn kho gửi
    if (len > 0) {
        memcpy(client->out_buf + client->out_len, line, (size_t)len);
        client->out_len += len;
    }
    client->out_buf[client->out_len++] = '\n';
    return flushOut(client);
}

int sessionHandleStream(ClientSession *client){
    if(!client || client->fd < 0) return -1;
    //char buf[BUFFER_SIZE] = {0};
    while(1){
        int space = BUFFER_SIZE - 1 - client->recv_len;
        if(space <= 0){
            int uid = client->is_authenticated ? client->user_id : -1;
            loggerWrite(LOG_WARN, "NET", client->fd, uid, "FRAME_ERROR", "ERR", "ERR|LINE_TOO_LONG");
            queueLine(client, "ERR|LINE_TOO_LONG");
            return -1;
        }
        // Hứng vào cuối của mảng recv_buf
        ssize_t n = recv(client->fd, client->recv_buf + client->recv_len, (size_t)space, 0);
        if(n == 0) return 0;
        if(n < 0){
            if(errno == EINTR) continue; 
            if(errno == EAGAIN || errno == EWOULDBLOCK) break;
            return -1;
        }
        client->recv_len += (size_t)n;
        client->recv_buf[client->recv_len] = '\0';
        // Tìm kiếm kí tự xuống dòng trong xử lí truyền dòng. Nếu không thấy là bị tách gói, bỏ qua
        // Đối với trường hợp dính gói: sử dụng vòng lặp while để xử lí từng \n 
        /*char *nl;
        while((nl = strchr(client->recv_buf, '\n')) != NULL){
            // Tìm vị trí đó rồi gán '\0' để tách ra 1 câu 
            int drop = (int)(nl - client->recv_buf) + 1;
            *nl = '\0';
            client->recv_buf[strcspn(client->recv_buf, "\r")] = '\0';
            if(client->recv_buf[0] != '\0'){
                char resp[BUFFER_SIZE] = {0};
                protocolDispatch(client, client->recv_buf, resp, sizeof(resp));
                if(resp[0] != '\0' && queueLine(client, resp) < 0) return -1;
            }
            client->recv_len -= drop;
            if(client->recv_len > 0) memmove(client->recv_buf, nl + 1, (size_t)client->recv_len);
            // Đặt kí tự kết thúc ở cuối xâu
            client->recv_buf[client->recv_len] = '\0';
        } */
        // Xử lí khi thêm chức năng gửi hình ảnh là file nhị phân 
        while(client->recv_len > 0){
            if(client->binaryMode){
                size_t take = (size_t)client->recv_len;
                if(take > client->binaryRemaining){
                    take = client->binaryRemaining;
                }
                if(client->bin_fp && fwrite(client->recv_buf, 1, take, client->bin_fp) != take){
                    fclose(client->bin_fp);
                    client->bin_fp = NULL;
                    client->binaryMode = 0;
                    client->binaryRemaining = 0;
                    int uid = client->is_authenticated ? client->user_id : -1;
                    loggerWrite(LOG_ERROR, "NET", client->fd, uid, "UPLOAD_IMAGE", "ERR", "ERR|IMAGE_WRITE_FAILED");
                    if(queueLine(client, "ERR|IMAGE_WRITE_FAILED") < 0) return -1;
                    return -1;
                }
                client->binaryRemaining -= take;
                client->recv_len -= (int)take;
                if(client->recv_len > 0){
                    memmove(client->recv_buf, client->recv_buf + take, (size_t)client->recv_len);
                }
                client->recv_buf[client->recv_len] = '\0';
                // Đã nhận đủ toàn bộ byte ảnh
                if(client->binaryRemaining == 0){
                    if(client->bin_fp){
                        fclose(client->bin_fp);
                        client->bin_fp = NULL;
                    }
                    client->binaryMode = 0;
                    char ok_msg[320];
                    snprintf(ok_msg, sizeof(ok_msg), "OK|UPLOAD_IMAGE|%s", client->imageName);
                    int uid = client->is_authenticated ? client->user_id : -1;
                    loggerWrite(LOG_INFO, "NET", client->fd, uid, "UPLOAD_IMAGE", "OK", "%s", ok_msg);
                    client->imageName[0] = '\0';
                    if(queueLine(client, ok_msg) < 0) return -1;
                }
            }
            else{
                // Giao thức được quy ước bằng mỗi câu client gửi kết thúc bởi kí tự \n
                char* nl = strchr(client->recv_buf, '\n');
                if(!nl) break;
                int drop = (int)(nl - client->recv_buf) + 1;
                *nl = '\0';
                client->recv_buf[strcspn(client->recv_buf, "\r")] = '\0';
                // Bỏ qua nếu là dòng rỗng. Nếu không thì bắt đầu xử lí giao thức
                if(client->recv_buf[0] != '\0'){
                    char req_id[24] = {0};
                    snprintf(req_id, sizeof(req_id), "R%lu", ++gReqSeq);
                    int uid_before = client->is_authenticated ? client->user_id : -1;
                    loggerWrite(LOG_DEBUG, req_id, client->fd, uid_before, "CMD_RECV", "RECEIVED", "%s", client->recv_buf);

                    char resp[BUFFER_SIZE] = {0};
                    protocolDispatch(client, client->recv_buf, resp, sizeof(resp));

                    if(resp[0] != '\0'){
                        int uid_after = client->is_authenticated ? client->user_id : -1;
                        int qret = queueLine(client, resp);
                        if(qret < 0){
                            // Đẩy vào buffer lỗi hoặc socket gửi lỗi -> đóng slot luôn
                            loggerWrite(LOG_ERROR, req_id, client->fd, uid_after, "CMD_RESP", "SEND_FAIL", "%s", resp);
                            return -1;
                        }
                        LogLevel lvl = (strncmp(resp, "OK|", 3) == 0 || strncmp(resp, "PONG|", 5) == 0) ? LOG_INFO : LOG_WARN;
                        const char *res_tag = (qret == 1) ? (lvl == LOG_INFO ? "OK" : "ERR") : "QUEUED";
                        loggerWrite(lvl, req_id, client->fd, uid_after, "CMD_RESP", res_tag, "%s", resp);
                    }
                }
                client->recv_len -= drop;
                if(client->recv_len > 0){
                    memmove(client->recv_buf, nl + 1, (size_t)client->recv_len);
                }
                client->recv_buf[client->recv_len] = '\0';
                // Nếu lệnh vừa chạy bật binaryMode = 1, vòng while ngoài sẽ tự nhảy vào nhánh binary ở lượt kế tiếp
            }
        }
    }
    return 1;
}
