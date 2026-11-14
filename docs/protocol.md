# Giao thức Tầng Ứng dụng trên TCP (Application Protocol)

## 1. Quy tắc đóng gói bản tin (Stream Framing)

- Mỗi bản tin trao đổi giữa `PyQt6 Client` và `C TCP Server` là một chuỗi UTF-8 trên một dòng, kết thúc bắt buộc bằng ký tự xuống dòng `\n`.
- Khuôn dạng tổng quát:
  - **Chiều Client $\rightarrow$ Server:** `COMMAND|param1|param2|...\n` (hoặc payload JSON trên 1 dòng).
  - **Chiều Server $\rightarrow$ Client (Phản hồi):** `OK|COMMAND|data...\n` hoặc `ERR|ERROR_CODE|message\n`.
  - **Chiều Server $\rightarrow$ Client (Server Push bất đồng bộ):** `PUSH_<EVENT>|data...\n`.

## 2. Danh mục Bản tin Giao thức

| Nhóm | Mã lệnh (`COMMAND`) | Người gửi | Ý nghĩa nghiệp vụ |
|---|---|---|---|
| **Auth & Admin** | `REGISTER` | Guest | Đăng ký bằng email trường HUST (`@sis.hust.edu.vn` / `@hust.edu.vn`), tạo TK ở trạng thái `PENDING`. |
| | `LOGIN` | Guest | Đăng nhập bằng Username / Email / MSSV. Áp dụng Single-Session (đá phiên cũ nếu đang online). |
| | `LOGOUT` | User | Đăng xuất và thu hồi phiên hiện tại. |
| | `UPDATE_TEACHER_PROFILE` | Teacher | Cập nhật CCCD, Khoa/Viện, Bộ môn trong lần đăng nhập đầu tiên. |
| | `ADMIN_LIST_PENDING` | Admin | Lấy danh sách tài khoản `PENDING` đang chờ phê duyệt. |
| | `ADMIN_APPROVE_USER` | Admin | Phê duyệt (`ACTIVE`) hoặc từ chối (`REJECTED`) tài khoản mới. |
| | `ADMIN_LOCK_USER` | Admin | Khóa / Mở khóa tài khoản (khi khóa sẽ thu hồi phiên và đẩy `PUSH_ACCOUNT_LOCKED` tức thì). |
| | `ADMIN_LIST_USERS` | Admin | Xem và lọc toàn bộ danh sách người dùng trong hệ thống. |
| **Câu hỏi & Đề thi** | `CREATE_QUESTION` | Teacher | Thêm câu hỏi mới (1 đáp án / Đúng-Sai / Trả lời ngắn / Câu hỏi tham số động). |
| | `LIST_QUESTIONS` | Teacher | Lọc câu hỏi theo môn học, dạng câu hỏi và 4 mức độ khó (Nhận biết $\rightarrow$ Vận dụng cao). |
| | `DELETE_QUESTION` | Teacher | Xóa câu hỏi (Server kiểm tra chỉ tác giả tạo câu hỏi mới được xóa). |
| | `CREATE_EXAM` | Teacher | Tạo đề thi mới; hỗ trợ kế thừa danh sách câu hỏi từ Kíp 1 sang Kíp 2. |
| | `UPDATE_EXAM` | Teacher | Sửa đề thi (khóa khi phòng đang thi; nếu sửa đáp án sau thi $\rightarrow$ tự động chấm lại `Auto-regrade`). |
| | `LIST_EXAMS` | Teacher | Xem danh sách các đề thi. |
| **Phòng thi** | `CREATE_ROOM` | Teacher | Tạo phòng thi mới, sinh mã phòng ngẫu nhiên 6 ký tự `[a-zA-Z0-9]`, chọn `REAL` / `PRACTICE`. |
| | `LIST_ROOMS` | User | Xem danh sách phòng thi (ẩn các phòng thi thật `REAL` mà sinh viên chưa tham gia). |
| | `ADD_STUDENT_TO_ROOM` | Teacher | Giáo viên thêm sinh viên vào phòng thi theo Mã số sinh viên (`student_code`). |
| | `JOIN_ROOM_BY_CODE` | Student | Sinh viên nhập mã phòng 6 ký tự để vào phòng chờ. |
| | `LEAVE_ROOM` | Student | Rời khỏi phòng chờ. |
| | `START_SHIFT` | Teacher | Giáo viên phát lệnh bắt đầu kíp thi $\rightarrow$ Server broadcast `PUSH_EXAM_STARTED`. |
| **Làm bài thi** | `START_ATTEMPT` | Student | Bắt đầu làm bài: Server bốc câu hỏi ngẫu nhiên (`rand`) / sinh tham số động và trả đề. |
| | `RESUME_ATTEMPT` | Student | Khôi phục bài làm đang dở và các đáp án đã lưu khi rớt mạng kết nối lại. |
| | `UPDATE_ANSWER` | Student | Lưu tạm tức thì (Autosave) phương án trả lời mới nhất của thí sinh. |
| | `REPORT_VIOLATION` | Student | Báo sự kiện chuyển cửa sổ / mất focus (đủ 3 lần $\rightarrow$ hủy bài 0 điểm). |
| | `SUBMIT_ATTEMPT` | Student | Nộp bài (kiểm tra đã qua tối thiểu 2/3 thời gian với thi thật) và nhận điểm tổng. |
| **Thống kê & Log** | `GET_MY_RESULTS` | Student | Xem điểm số cá nhân và thời gian làm bài (ẩn chi tiết đúng/sai từng câu). |
| | `GET_ROOM_STATS` | Teacher | Xem phổ điểm kíp thi, thời gian nộp trung bình (phút), tỷ lệ đúng từng câu hỏi. |
| | `GET_ACTIVITY_LOGS` | Admin/GV | Xem lịch sử hoạt động hệ thống và nhật ký giám sát ca thi. |
| **Server Push** | `PUSH_EXAM_STARTED` | Server | Thông báo ca thi bắt đầu, mở đề thi đồng loạt trên màn hình thí sinh. |
| | `PUSH_TIME_WARNING` | Server | Cảnh báo thời gian làm bài còn lại (5 phút, 1 phút). |
| | `PUSH_FORCE_SUBMIT` | Server | Cưỡng chế thu bài tự động khi đồng hồ trên Server hết giờ. |
| | `PUSH_VIOLATION_CANCELLED` | Server | Thông báo đình chỉ và hủy bài thi (0 điểm) khi vi phạm lần thứ 3. |
| | `PUSH_PROCTOR_ALERT` | Server | Cập nhật trực tiếp cho Giáo viên khi có thí sinh vào phòng / nộp bài / vi phạm. |
| | `PUSH_ACCOUNT_LOCKED` | Server | Cưỡng chế đăng xuất ngay lập tức khi tài khoản bị Admin khóa hoặc đăng nhập nơi khác. |

## 3. Hợp đồng CREATE_ROOM đã triển khai

- Request: `CREATE_ROOM|room_name|type|visibility\n`.
- `room_name`: bỏ khoảng trắng ở hai đầu, dài 1–200 byte UTF-8; không chứa `|`, ký tự điều khiển ASCII hoặc DEL.
- `type`: `official` hoặc `practice` (theo schema SQLite).
- `visibility`: `public` hoặc `private`.
- Thành công: `OK|CREATE_ROOM|room_id|room_code\n`; mã gồm 6 ký tự `[a-zA-Z0-9]`.
- Thất bại: `ERR|ERROR_CODE\n`.
- Mã lỗi: `UNAUTHENTICATED`, `FORBIDDEN`, `INVALID_REQUEST`, `INVALID_ROOM_NAME`, `INVALID_ROOM_TYPE`, `INVALID_VISIBILITY`, `DATABASE_ERROR`, `ROOM_CODE_UNAVAILABLE`, `INTERNAL_ERROR`.
- Chỉ giáo viên có `users.status = approved` và hồ sơ `teachers` mới được tạo phòng.
- Không gửi ID giáo viên trong request. Dispatcher lấy ID từ phiên đăng nhập trên server.
- Handler `room_handle_create()` trong `server/include/exam_room.h` nhận một dòng đã bỏ LF/CRLF và trả phản hồi có LF. Dispatcher phải gửi đủ phản hồi bằng send-all.
- Handler cần kết nối SQLite đã nạp schema, bật `PRAGMA foreign_keys = ON`; không tự mở/đóng kết nối DB.
- Phòng chỉ chứa thông tin `exam_rooms`. Đề thi và giờ tổ chức thuộc `sessions`, chưa nằm trong lệnh này. Môn học/học kỳ chưa có cột tương ứng trong schema hiện tại.
- Server chính đã nối CREATE_ROOM với ClientSession và db_get_connection(); không dùng ID giả hoặc ID do client gửi.
- Nếu mất mạng/timeout sau khi gửi, kết quả có thể đã được lưu. Chưa có request ID chống tạo trùng khi gửi lại; không tự động retry CREATE_ROOM.

Kiểm thử handler độc lập: `make -C server test-room` từ thư mục gốc.

### Test giao diện tạo phòng độc lập

Chạy `.venv/bin/python client/tests/room_demo.py` từ thư mục gốc.
Launcher tự build `server/tests/room_demo.c`, tạo SQLite tạm theo schema thật và
thêm giáo viên mẫu ID 1. Form sử dụng `NetworkClient.create_room()` thật; riêng
transport được thay bằng cầu nối tiến trình C trong file test, không đi qua TCP.
Handler C vẫn kiểm tra quyền và ghi SQLite thật. Bảng bên dưới form đọc lại các
phòng đã lưu. Đóng cửa sổ sẽ xóa database tạm, không thay đổi DB chính.
Đây là chương trình test riêng, không phải cơ chế bỏ qua đăng nhập của ứng dụng.

Kiểm thử tự động cùng luồng giao diện:
`QT_QPA_PLATFORM=offscreen .venv/bin/python client/tests/room_demo.py --smoke-test`.

### Chạy tạo phòng bằng server và DB chính

1. Từ thư mục gốc, chạy `make run-server`. Makefile chuyển vào server/ để
   db_init() mở đúng `server/data/soictest.db` và đọc schema/seed trong data/.
2. Terminal khác: `.venv/bin/python client/main.py`.
3. Đăng nhập bằng tài khoản giáo viên đã duyệt. Nếu DB mới khởi tạo bằng seed:
   `gv.nam@hust.edu.vn`, mật khẩu `password123` (tài khoản mẫu trong seed).
4. Form tạo phòng gửi CREATE_ROOM trên chính socket đã đăng nhập.
   Dispatcher lấy client->user_id và kết nối dùng chung qua db_get_connection().
   room_handle_create() kiểm tra quyền rồi lưu exam_rooms trong DB chính.

Protocol chuyển tiếp LOGIN/REGISTER tới auth_handle_* hiện có, hỗ trợ cả client
đang dùng dấu cách và bản tin phân cách bằng |. Nghiệp vụ auth.c không thay đổi.
Kiểm tra tích hợp với binary server chính và DB tạm theo schema/seed dự án:
`.venv/bin/python server/tests/test_room_server.py` (cần build server trước).
Các launcher trong .local/ và room_demo.py là công cụ test cũ, không dùng để
khởi chạy ứng dụng chính.
