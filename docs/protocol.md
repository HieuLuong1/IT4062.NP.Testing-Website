# Giao thức giữa Java Gateway và C

## 1. Cách đóng gói thông điệp

Mỗi thông điệp là một JSON UTF-8 trên một dòng, kết thúc bằng ký tự newline (`\n`). Ví dụ:

```json
{"version":1,"requestId":"req-001","type":"HEARTBEAT","payload":{}}
```

TCP chỉ cung cấp luồng byte, không tự đánh dấu điểm bắt đầu/kết thúc của từng JSON. Vì vậy phía gửi thêm newline; phía nhận phải đệm byte và tách theo newline. Giới hạn kích thước một message, ví dụ 64 KiB.

## 2. Các trường chung

- `version`: phiên bản giao thức.
- `requestId`: mã để ghép phản hồi với yêu cầu.
- `type`: loại thông điệp đã thống nhất.
- `payload`: dữ liệu của loại thông điệp đó.

Không đưa token, mật khẩu hoặc dữ liệu nhạy cảm vào log.

## 3. Các loại thông điệp dự kiến

Ở đây, “Gateway” là WebSocket Gateway trong Spring Boot; nó chuyển message từ trình duyệt sang kết nối TCP với C.

| Gateway → C | Ý nghĩa |
|---|---|
| `HEARTBEAT` | Kiểm tra kết nối |
| `AUTH` | Yêu cầu xác minh phiên/người dùng |
| `START_ATTEMPT` | Bắt đầu hoặc tiếp tục lượt thi |
| `ANSWER_UPDATE` | Gửi đáp án mới |
| `SUBMIT_ATTEMPT` | Nộp bài |
| `VIOLATION` | Báo sự kiện như mất focus; server phải kiểm tra và ghi nhận phù hợp |
| `RESUME_ATTEMPT` | Đồng bộ trạng thái sau khi kết nối lại |

| C → Gateway | Ý nghĩa |
|---|---|
| `HEARTBEAT_ACK` | Phản hồi heartbeat |
| `ACK` | Đã tiếp nhận/xử lý yêu cầu |
| `ERROR` | Lỗi có mã rõ ràng |
| `ATTEMPT_STARTED` | Lượt thi đã bắt đầu và dữ liệu được phép gửi |
| `ANSWER_SAVED` | Đáp án đã lưu thành công |
| `ATTEMPT_SUBMITTED` | Bài đã nộp |

Các loại trên là hợp đồng dự kiến; cần cập nhật đồng thời code C, Java, frontend và tài liệu khi thay đổi.

## 4. Quy tắc quan trọng

- Không xử lý yêu cầu thi trước khi xác minh danh tính và quyền.
- Không tin user ID, điểm, đáp án đúng hoặc thời gian do trình duyệt tự gửi.
- Các yêu cầu có thể được gửi lại phải có cách chống xử lý trùng.
- Khi reconnect, lấy trạng thái hiện tại từ backend/database.
- C không gửi đáp án đúng trước thời điểm được phép công bố.
