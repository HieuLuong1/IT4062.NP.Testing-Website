# ==============================================================================
# File: client/network.py
# Mục đích: Xử lý giao tiếp mạng TCP Socket trực tiếp với C Server.
# ==============================================================================
# Gợi ý triển khai:
# 1. Sử dụng thư viện chuẩn `socket` (AF_INET, SOCK_STREAM) để mở kết nối TCP tới C Server.
# 2. Đóng gói và gửi bản tin:
#    - Ghép chuỗi theo giao thức thống nhất của nhóm (JSON hoặc cách nhau bởi '|')
#      và kết thúc bằng ký tự xuống dòng '\n' trước khi gọi `sendall()`.
# 3. Luồng lắng nghe nền (Background Receiver Thread / QThread):
#    - Chạy vòng lặp `recv()` trên một luồng riêng để không làm đơ giao diện (UI).
#    - Ghép buffer và tách bản tin theo ký tự '\n'.
#    - Phân loại bản tin nhận được:
#      + Phản hồi cho request vừa gửi (Response)
#      + Thông báo do Server chủ động đẩy về (Server Push: đếm ngược thời gian,
#        hết giờ tự thu bài, thông báo phòng thi mở, cảnh báo vi phạm...).
# ==============================================================================

