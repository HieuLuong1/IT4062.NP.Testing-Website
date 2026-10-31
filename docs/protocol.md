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
