# Hướng dẫn cấu trúc thư mục

## Thư mục gốc

- `frontend/`: giao diện chạy trên trình duyệt.
- `backend/spring-app/`: backend Java, gồm REST API, nghiệp vụ, WebSocket Gateway và truy cập database.
- `network-c/`: TCP server viết bằng C — phần chính của môn lập trình mạng.
- `database/`: SQL tham khảo, dữ liệu demo và truy vấn mẫu.
- `docs/`: hợp đồng chung về kiến trúc, giao thức, API và quy tắc.
- `tests/`: kiểm thử; `tests/load/` dành cho mô phỏng nhiều client.
- `scripts/`: lệnh hỗ trợ phát triển.

## Frontend

`src/app/` lắp ráp ứng dụng; `src/pages/` chứa các trang lớn; `src/features/` nhóm component và logic theo chức năng; `src/shared/api/` gọi REST; `src/shared/realtime/` kết nối WebSocket đến Gateway. Tách như vậy giúp mỗi trang dùng lại logic chung và không tự tạo cách kết nối mạng riêng.

## Spring Boot

Các package như `question/`, `exam/`, `room/`, `attempt/` chia code theo nghiệp vụ. Trong một nghiệp vụ, Controller nhận yêu cầu, Service áp dụng quy tắc, Repository truy cập dữ liệu, Entity mô tả dữ liệu lưu và DTO mô tả dữ liệu trao đổi.

`networkgateway/` chuyển dữ liệu WebSocket thành dữ liệu TCP và ngược lại. `networkinternal/` cung cấp API nội bộ để C yêu cầu xử lý nghiệp vụ. Hai package có liên quan đến mạng nhưng không làm cùng một việc: Gateway nhận kết nối từ trình duyệt; internal API nhận yêu cầu từ C.

## C TCP Server

`src/server/` tạo socket, bind cổng, listen và accept kết nối. `src/connection/` xử lý dữ liệu theo từng kết nối. `src/protocol/` phân tích và tạo thông điệp. `src/handlers/` chọn cách xử lý theo `type`. `src/backend_client/` gọi API nội bộ Java. `src/utils/` chứa cấu hình và tiện ích. `include/soictest/` khai báo hàm/kiểu dữ liệu dùng chung giữa các file C.

Tách các phần này để mã quản lý socket, phân tích dữ liệu và xử lý từng yêu cầu không dồn vào một file lớn.

## Database và tài liệu

Migration chính nằm trong `backend/spring-app/src/main/resources/db/migration/` để Flyway áp dụng theo thứ tự. Khi thay đổi cấu trúc bảng, tạo migration mới thay vì sửa migration đã chạy. `docs/protocol.md` là hợp đồng Java–C; `docs/api-contract.md` mô tả REST API; `docs/business-rules.md` mô tả quy tắc backend cần bảo đảm.
