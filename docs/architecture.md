# Kiến trúc SOICTest

## 1. Các thành phần

- **React:** hiển thị giao diện; gọi REST API cho chức năng quản lý; dùng WebSocket trong phiên thi.
- **Spring Boot:** xử lý nghiệp vụ, xác thực/phân quyền, REST API và truy cập PostgreSQL. Cùng ứng dụng này có WebSocket Gateway.
- **WebSocket Gateway:** nhận kết nối từ trình duyệt, mở một TCP connection tới C cho mỗi WebSocket session, chuyển thông điệp hai chiều. Gateway là cầu nối, không phải nơi quyết định điểm hoặc quyền thi.
- **C TCP Server:** dùng socket API để accept nhiều kết nối từ gateway, đọc/ghi theo giao thức riêng, parse thông điệp và gọi API nội bộ Java khi cần nghiệp vụ.
- **PostgreSQL:** lưu dữ liệu lâu dài. Spring Boot là thành phần truy cập database.

## 2. Luồng chức năng quản lý

`React → REST Controller → Service → Repository/JPA → PostgreSQL`

Ví dụ tạo câu hỏi: backend kiểm tra dữ liệu và quyền, lưu câu hỏi, rồi trả kết quả cho frontend.

## 3. Luồng trong phiên thi

`React → WebSocket → Gateway trong Spring Boot → TCP → C Server`

Phản hồi đi ngược lại. C kiểm tra cấu trúc thông điệp và điều phối giao thức. Nếu thông điệp cần kiểm tra giờ thi, quyền tham gia, lưu đáp án hoặc chấm điểm, C gọi API nội bộ Spring Boot. Spring Boot áp dụng quy tắc và cập nhật database.

## 4. Vì sao chia như vậy?

- Trình duyệt không thể mở TCP socket tùy ý; WebSocket là cách trình duyệt kết nối đến Gateway.
- TCP socket API trong C vẫn được sử dụng trực tiếp ở kết nối Gateway–C, đúng trọng tâm bài tập mạng.
- Giao thức, xử lý kết nối và phân tích thông điệp nằm trong C; nghiệp vụ và dữ liệu có một nơi sở hữu rõ ràng là Spring Boot.
- Không để C và Java cùng tự quyết định điểm hoặc cùng ghi database, tránh hai cách xử lý mâu thuẫn.

## 5. Giới hạn của bộ khung

Đây chưa phải hệ thống hoàn chỉnh. Cần triển khai xác thực, kiểm tra quyền, xử lý lỗi/reconnect, idempotency khi lưu đáp án/nộp bài, bảo vệ API nội bộ và kiểm thử tải. Không tin điểm số, user ID hay thời gian do client tự khai.
