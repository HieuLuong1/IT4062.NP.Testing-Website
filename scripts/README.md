# Scripts

Đặt các script hỗ trợ lặp lại công việc phát triển ở đây, ví dụ khởi động local, kiểm tra định dạng hoặc chạy test. Script phải ghi rõ yêu cầu và không chứa mật khẩu/token thật.

## Kiểm tra auth Spring Boot và tích hợp C

Chạy `./scripts/test-auth-java-local.sh` từ root. Script tự tìm Maven/JDK 21,
chạy H2 test, tạo PostgreSQL tạm và chạy Java/C thật. Kiểm tra concurrency,
approval, WebSocket/TCP/internal auth, migration V5, restart và expiry rồi dọn.
Cần CMake/json-c/libcurl, PostgreSQL initdb/pg_ctl/psql, rg. Không dùng DB hiện tại.
Xem [auth-java-guide.md](../docs/auth-java-guide.md).
