# C TCP Server

Đây là phần trọng tâm lập trình mạng của SOICTest. Server dùng socket API trên Linux để nhận nhiều kết nối TCP. Spring Boot Gateway tạo một kết nối TCP đến server C cho mỗi phiên WebSocket từ trình duyệt.

## Server C chịu trách nhiệm

- Tạo socket, gắn địa chỉ/cổng, lắng nghe và chấp nhận kết nối.
- Đọc dữ liệu TCP theo luồng byte và tách thành từng thông điệp hoàn chỉnh.
- Phân tích JSON, kiểm tra loại thông điệp và trả phản hồi theo giao thức.
- Xử lý nhiều kết nối, đóng kết nối và lỗi truyền dữ liệu.
- Gọi API nội bộ Spring Boot khi cần xử lý nghiệp vụ hoặc lưu dữ liệu.

## Quy tắc truyền dữ liệu Java ↔ C

Mỗi thông điệp là một JSON UTF-8 kết thúc bằng `\n` (newline-delimited JSON). TCP không giữ ranh giới message: một `recv()` có thể nhận nửa thông điệp hoặc nhiều thông điệp cùng lúc. Code phải lưu dữ liệu đệm và tách từng dòng; không được giả định một lần `recv()` là một message.

## Cấu trúc mã

- `include/soictest/`: header khai báo giao diện giữa các file C.
- `src/main.c`: khởi động chương trình.
- `src/server/`: vòng đời TCP server và accept kết nối.
- `src/connection/`: xử lý dữ liệu của từng kết nối.
- `src/protocol/`: parse/validate JSON và tạo phản hồi.
- `src/handlers/`: xử lý theo loại thông điệp.
- `src/backend_client/`: gọi API nội bộ Spring Boot.
- `src/utils/`: cấu hình và tiện ích.
- `tests/`: kiểm thử parser, giao thức và kết nối đồng thời.

## Build

Cần compiler C, CMake, `libcurl` và `json-c` development packages.

```bash
cmake -S . -B build
cmake --build build
./build/soictest-network-server
```

Đây là scaffold. Handler nghiệp vụ, xác thực service-to-service, giới hạn tài nguyên, kiểm thử tải và xử lý lỗi cần hoàn thiện trước khi dùng thực tế.
