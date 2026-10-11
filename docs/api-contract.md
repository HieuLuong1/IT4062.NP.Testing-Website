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
