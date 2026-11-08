#ifndef LOGGER_H
#define LOGGER_H

typedef enum {
    LOG_INFO,
    LOG_WARN,
    LOG_ERROR,
    LOG_DEBUG
} LogLevel; 

/**
 * @brief Khởi tạo file log hệ thống.
 * 
 * @param filePath Đường dẫn tới file log (ví dụ: "server.log").
 * @return int 0 nếu mở file thành công, -1 nếu mở file thất bại.
 */
int loggerInit(const char *filePath);
/**
 * @brief Ghi một bản ghi log chuẩn hóa ra file với định dạng an toàn.
 * 
 * @param level Mức độ nghiêm trọng của sự kiện (@see LogLevel).
 * @param req_id Mã định danh yêu cầu để truy vết vòng đời bản tin (truyền NULL nếu không có).
 * @param fd File Descriptor của socket gửi/nhận (truyền -1 nếu là sự kiện nội bộ server).
 * @param uid ID người dùng trong CSDL nếu đã đăng nhập (truyền -1 nếu chưa đăng nhập).
 * @param event Tên sự kiện (ví dụ: "NET_RECV", "AUTH", "EXAM_SAVE", "CHEAT").
 * @param result Kết quả thực thi (ví dụ: "SUCCESS", "FAILED", "WARNED", NULL nếu không cần).
 * @param fmt Chuỗi định dạng nội dung tương tự printf.
 * @param ... Các tham số biến đổi tương ứng với chuỗi định dạng fmt.
 */
void loggerWrite(LogLevel level, const char *req_id, int fd, int uid, const char *event, const char *result, const char *fmt, ...);
/**
 * @brief Đóng file log và giải phóng tài nguyên trước khi tắt server.
 */
void loggerClose(void);
#endif 