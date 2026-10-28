# Backend Java

Spring Boot là backend của SOICTest. Nó cung cấp REST API cho các màn quản lý, xử lý quy tắc nghiệp vụ và là phần duy nhất truy cập PostgreSQL.

## Các nhóm code

- `auth/`: đăng nhập và danh tính người dùng.
- `admin/`: quản lý tài khoản và vai trò.
- `question/`: ngân hàng câu hỏi.
- `exam/`: đề thi và danh sách câu hỏi của đề.
- `room/`: phòng thi, kíp thi và thành viên.
- `attempt/`: lượt làm bài, đáp án, nộp bài và chấm điểm.
- `statistics/`: tổng hợp số liệu.
- `audit/`: lịch sử thao tác.
- `networkgateway/`: WebSocket từ trình duyệt và cầu nối TCP tới C.
- `networkinternal/`: API nội bộ mà C gọi khi cần nghiệp vụ.
- `common/`: thành phần dùng chung.

Trong một chức năng, khi cần hãy tách:

`Controller → Service → Repository → Database`

- Controller nhận yêu cầu và trả kết quả.
- Service áp dụng quy tắc nghiệp vụ.
- Repository đọc/ghi dữ liệu.
- Entity mô tả dữ liệu lưu; DTO mô tả dữ liệu trao đổi qua API.

Gateway chỉ chuyển thông điệp giữa WebSocket và TCP; không thay thế service nghiệp vụ. Đây là khung ban đầu, nhiều chức năng vẫn cần triển khai.

## Login/session và quyền hiện tại

Dùng lại AuthService/DTO/entity JPA của module đăng ký. Repository được tách top-level;
V5 chuyển token gốc sang hash. Quyền gồm Spring Security và helper theo sở hữu.
Xem [hướng dẫn](../docs/auth-java-guide.md) và [đối chiếu thay đổi](../docs/auth-change-report.md).
