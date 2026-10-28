# Hợp đồng API dự kiến

## REST API công khai

React gọi REST API của Spring Boot cho đăng nhập, tài khoản, câu hỏi, đề thi, phòng thi, kết quả và thống kê. Các endpoint chi tiết sẽ được bổ sung khi triển khai từng chức năng. Backend phải xác minh quyền và dữ liệu; ẩn nút trên giao diện không thay thế kiểm tra quyền ở server.

## WebSocket Gateway

- Endpoint local: `ws://localhost:8080/ws/exam`.
- Nhận kết nối từ trình duyệt.
- Mở một TCP connection đến C server cho mỗi WebSocket session.
- Chuyển mỗi WebSocket text message thành một dòng JSON qua TCP; chuyển mỗi dòng JSON từ TCP thành một WebSocket text message.

## API nội bộ từ C đến Spring Boot

- Prefix dự kiến: `/internal/network/**`.
- Chỉ C server được phép gọi; cần service token hoặc cơ chế xác thực tương đương trước khi sử dụng thực tế.
- Dùng để kiểm tra phiên, lưu đáp án, nộp bài và các thao tác nghiệp vụ liên quan đến phiên thi.
- Không công khai API nội bộ cho người dùng cuối.

Các endpoint trong bộ khung chỉ là điểm bắt đầu; cần cập nhật tài liệu cùng lúc với code.

## Hoàn thiện login/session và quyền

Giữ các URL AuthController mới: register/login/logout/me/first-login và admin
registrations/pending, approve/reject, users, users/{id}/lock. Login nhận
usernameOrEmail, response token/user thêm expiresAt. Logout giữ HTTP 200.
Phiên mặc định 24 giờ, một phiên hoạt động kể cả login đồng thời, chỉ hash token
lưu user_sessions qua V5. Token cũ sinh bởi hệ thống còn hạn được bảo toàn khi nâng cấp.

Thêm GET /api/v1/attempts/{id}/result: kết quả bài hoàn thành, student chủ bài,
teacher quản lý phòng hoặc admin. Không có đáp án đúng/sai.
Spring Security bảo vệ route và service; route ngoài hợp đồng mặc định deny.
API nội bộ cần service token và token user; START_ATTEMPT dùng payload.sessionId,
ANSWER_UPDATE/SUBMIT_ATTEMPT/VIOLATION/RESUME_ATTEMPT dùng payload.attemptId.
Đúng quyền nhưng handler thi chưa có trả NOT_IMPLEMENTED.

Chi tiết JSON, HTTP status, setup và curl: [auth-java-guide.md](auth-java-guide.md).
