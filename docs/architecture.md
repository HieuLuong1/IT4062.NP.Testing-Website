# Kiến trúc Hệ thống SOICTest (C TCP Server + SQLite3 + PyQt6 Client)

## 1. Các thành phần chính

- **PyQt6 Desktop Client (`client/`):** Hiển thị giao diện đồ họa hiện đại cho 3 vai trò (`ADMIN`, `TEACHER`, `STUDENT`). Mở kết nối **Raw TCP Socket** trực tiếp tới C Server. Sử dụng `QThread` chạy ngầm để lắng nghe các thông báo đẩy (Server Push) theo thời gian thực và bắt sự kiện mất focus cửa sổ (`WindowDeactivate`) để phát hiện gian lận chuyển màn hình.
- **C TCP Server (`server/`):** Trọng tâm môn học Lập trình mạng (IT4062). Sử dụng POSIX Socket API và kỹ thuật **I/O Multiplexing `select()` đơn luồng kết hợp bộ đếm thời gian 1 giây (`timeout = 1s`)** để quản lý đồng thời nhiều kết nối, ghép mảnh luồng byte TCP (`\n` framing), thực thi toàn bộ quy tắc nghiệp vụ, điều phối phòng thi và tự động thu bài khi hết giờ.
- **SQLite3 Database (`server/data/soictest.db`):** Cơ sở dữ liệu quan hệ nhúng trực tiếp vào C Server qua thư viện chuẩn `<sqlite3.h>`, lưu trữ bền vững toàn bộ 15 bảng dữ liệu trong một file duy nhất mà không cần cài đặt Docker hay máy chủ DB rời.

## 2. Luồng giao tiếp mạng

$$\text{PyQt6 GUI (Python)} \overset{\text{Raw TCP Socket (Newline-delimited Protocol)}}{\longleftrightarrow} \text{C TCP Server (select + 1s Timer)} \longleftrightarrow \text{SQLite3 DB}$$

- **100% tính năng đi qua TCP Socket:** Từ Đăng ký, Đăng nhập, Admin duyệt tài khoản, Tạo câu hỏi/đề thi/phòng thi cho tới Làm bài, Lưu tạm đáp án, Báo lỗi vi phạm và Xem thống kê đều giao tiếp qua giao thức tầng ứng dụng trên TCP.
- **Xử lý truyền dòng (Stream Framing):** TCP là giao thức luồng byte (byte-stream), không tự bảo toàn ranh giới bản tin. Mọi gói tin đều kết thúc bằng ký tự `\n`. Cả Server và Client đều duy trì bộ đệm (`stream_buffer`) gom byte từ `recv()` và cắt từng dòng theo `\n`.
- **Cơ chế Server Push (Broadcast):** Khi Giáo viên phát lệnh bắt đầu thi, khi còn 5 phút/1 phút, khi hết giờ hoặc khi Admin khóa tài khoản, C Server chủ động duyệt mảng `g_clients[]` và bắn gói tin `PUSH_*` trực tiếp qua socket về các Client liên quan.
