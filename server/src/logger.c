#include "logger.h"
#include <stdio.h>
#include <stdarg.h>
#include <time.h>
#include <string.h>

static FILE *log_file = NULL;

int loggerInit(const char *filePath){
    log_file = fopen(filePath, "a");
    if (!log_file) {
        perror("Failed to open log file");
        return -1;
    }
    return 0;
}

void loggerWrite(LogLevel level, const char *req_id, int fd, int uid, const char *event, const char *result, const char *fmt, ...){
    if(!log_file) return; 
    // Lấy mốc thời gian hiện tại và định dạng nó thành chuỗi
    time_t now = time(NULL);
    struct tm *t = localtime(&now);
    char time_str[20] = {0};
    strftime(time_str, sizeof(time_str), "%Y-%m-%d %H:%M:%S", t);

    const char *level_str[] = {"INFO", "WARN", "ERROR", "DEBUG"};
    // Ghi log phần Header vào file log
    fprintf(log_file, "[%s] [%s] [req_id: %s] [fd: %d] [uid: %d] [event: %s] ", 
        time_str, 
        level_str[level], 
        req_id ? req_id : "N/A", // Thuộc yêu cầu 
        fd, // Kết nối socket liên quan
        uid, // Người dùng liên quan 
        event ? event : "N/A");
    // Có thể nhận nhiều hơn 1 dòng log cố định 
    char logMessage[1024] = {0};
    va_list args;
    va_start(args, fmt);
    vsnprintf(logMessage, sizeof(logMessage), fmt, args);
    va_end(args);
    // Tự động che mật khẩu ở các nhiệm vụ liên quan đến đăng nhập 
    if(strncmp(logMessage, "LOGIN|", 6) == 0 || strncmp(logMessage, "REGISTER|", 9) == 0){
        char *p1 = strchr(logMessage, '|'); // tìm khoảng trống đầu tiên 
        if(p1) {
            char *p2 = strchr(p1 + 1, '|'); // tìm khoảng trống thứ hai
            if(p2) {
                char *p3 = strchr(p2 + 1, '|'); // tìm khoảng trống thứ ba
                if(p3) {
                    size_t tailLen = strlen(p3);
                    p2[1] = '*'; p2[2] = '*'; p2[3] = '*';
                    memmove(p2 + 4, p3, tailLen + 1); // +1 để copy cả '\0' 
                }
                else{
                    snprintf(p2 + 1, sizeof(logMessage) - (p2 + 1 - logMessage), "***");
                }
            }
        }
    } 
    fprintf(log_file, "%s", logMessage);
    // Ghi log phần result vào file log
    if(result && strlen(result) > 0) {
        fprintf(log_file, " [result: %s]\n", result);
    }
    else{
        fprintf(log_file, "\n");
    }
    fflush(log_file);
}

void loggerClose(void){
    if(log_file) {
        fclose(log_file);
        log_file = NULL;
    }
}