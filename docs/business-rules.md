# Quy tắc nghiệp vụ cần enforce ở server

## Roles
- **ADMIN:** tạo/khóa tài khoản, gán role, xem log toàn hệ thống.
- **TEACHER:** quản lý câu hỏi do mình tạo; quản lý đề mà mình phụ trách; tạo phòng/phiên thi và xem kết quả theo quyền.
- **STUDENT:** tham gia phòng theo lời mời/mã và quyền; làm bài; xem kết quả của chính mình.

Role trên UI chỉ dùng để hiển thị. Mọi endpoint và thông điệp đều phải được kiểm tra quyền ở server.

## Questions and exams
- Giáo viên chỉ xóa câu hỏi do chính mình tạo, nếu câu hỏi chưa bị ràng buộc bởi dữ liệu lịch sử theo chính sách đã chọn.
- Chỉ giáo viên phụ trách được sửa cấu trúc đề.
- Khi phiên thi đang diễn ra, khóa chỉnh sửa đề liên quan đến phiên đó.
- Sao chép đề sang kíp mới tạo bản liên kết/bản sao theo quyết định ERD; không vô tình thay đổi đề của kíp gốc.
- Nếu ngân hàng có nhiều câu hơn số câu cần thi, backend chọn ngẫu nhiên tập câu hỏi khi tạo snapshot/attempt và phải giữ nguyên tập đó trong suốt lượt thi.

## Attempt / timing
- Giờ bắt đầu, deadline và điều kiện nộp sớm được xác minh bằng thời gian server.
- Nộp sớm chỉ được chấp nhận sau khi đã qua 2/3 thời lượng nếu đây là quy tắc được nhóm thống nhất.
- Sau deadline, backend tự coi attempt là hết giờ và chấm theo câu trả lời đã lưu.
- Mọi cập nhật đáp án và submit đều phải xác minh sinh viên sở hữu attempt.
- Chống submit trùng bằng idempotency key hoặc trạng thái chuyển đổi nguyên tử.

## Violations
- Trình duyệt có thể phát hiện một số sự kiện như `visibilitychange` hoặc mất fullscreen, nhưng không thể ngăn/nhận biết tuyệt đối việc chuyển ứng dụng hoặc dùng thiết bị khác.
- Mỗi sự kiện cần được ghi nhận với thời gian server và audit; ở ngưỡng 3 lần, backend thực thi quy tắc hủy nếu nhóm giữ quy tắc này.
- Không để C hoặc frontend tự tuyên bố điểm/hủy bài nếu backend chưa xác nhận.

## Grading and regrade
- Điểm do backend tính từ đáp án lưu trong snapshot đề.
- Học sinh mặc định chỉ thấy điểm và thời gian; không thấy chi tiết đúng/sai nếu chưa được công bố.
- Thay đáp án câu hỏi phải ghi audit và chạy regrade có kiểm soát cho các attempt liên quan.
- Không sửa trực tiếp điểm trong DB như một thao tác thủ công thông thường.

## Practice vs real exam
- Practice có thể cho phép làm lại; không dùng chế độ giám sát vi phạm như thi thật nếu yêu cầu không áp dụng.
- Real exam cần kiểm tra danh sách thành viên hoặc mã phòng + chính sách xác thực.
