# Quy trình làm việc nhóm

1. Thống nhất cấu trúc dữ liệu, REST API và `docs/protocol.md` trước khi code song song.
2. Chia việc theo chức năng (tài khoản, câu hỏi, đề thi, phòng thi, bài làm, thống kê) và theo phần (React, Spring Boot, C).
3. Khi thêm loại thông điệp, cập nhật đồng thời tài liệu giao thức, C handler, API nội bộ Java và frontend.
4. Khi đổi database, tạo Flyway migration mới; không sửa migration đã được dùng chung.
5. Mỗi pull request cần nêu thay đổi và cách kiểm thử.
6. Không commit `.env`, token, mật khẩu thật hoặc dữ liệu cá nhân.
7. Dùng nhánh riêng cho từng tính năng và yêu cầu thành viên khác review trước khi merge.
8. Kiểm thử cả từng phần lẫn luồng đầu-cuối: React → WebSocket Gateway → TCP C → API nội bộ → database.

## Gợi ý chia việc

- Nhóm A: đăng nhập, tài khoản và phân quyền.
- Nhóm B: ngân hàng câu hỏi và đề thi.
- Nhóm C: phòng/kíp thi, lượt làm bài, chấm điểm và thống kê.
- Nhóm D: C TCP server, giao thức, xử lý đồng thời và kiểm thử tải.
- Nhóm E (nếu có): React UI và tích hợp.

Dù chia việc theo nhóm, mọi người phải dùng chung các hợp đồng API và giao thức; không tạo các chương trình rời rạc không giao tiếp được với nhau.
