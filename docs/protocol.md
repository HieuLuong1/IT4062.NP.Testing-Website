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

## 4. Danh sách và tham gia phòng dành cho sinh viên

Các lệnh sau dùng socket đã đăng nhập. Server lấy user_id từ ClientSession,
kiểm tra lại role=student, status=approved và hồ sơ students trong DB. Không
nhận ID sinh viên từ client. Không cần sửa schema hiện tại.

### Danh sách (một dòng UTF-8 kết thúc LF)

- `LIST_ROOMS|OFFICIAL|cursor`: phòng thi đã active (công khai/riêng tư) và
  phòng thi công khai chưa tham gia. Phòng thi riêng tư chưa tham gia không được liệt kê.
- `LIST_ROOMS|PRACTICE|cursor`: phòng luyện tập công khai và riêng tư.
  Cả hai danh sách đều loại phòng mà sinh viên đang bị banned; joined=1 nếu active.
- Cursor đầu tiên là 0. Tối đa 20 phòng/trang, mới nhất trước (room_id giảm dần).
- Phản hồi: `OK|LIST_ROOMS|next_cursor|JSON_ARRAY` kèm LF.
- next_cursor=0 nghĩa là hết; nếu khác 0, dùng làm cursor cho trang tiếp theo.
- JSON được SQLite json_object() escape (cần SQLite có chức năng JSON), vì tên
  phòng/tên giáo viên có thể chứa dấu nháy, dấu | hoặc xuống dòng. Phần client
  chỉ split 3 dấu | đầu tiên, sau đó dùng json.loads cho toàn bộ phần còn lại.
- Mỗi phòng có: room_id, room_name, type, visibility, teacher_name, joined (0/1).
  Không trả room_code. Không gán trạng thái thi cho phòng; lịch/ca thuộc sessions.

Ví dụ:

```text
LIST_ROOMS|OFFICIAL|0
OK|LIST_ROOMS|0|[{"room_id":1,"room_name":"Phòng LTM","type":"official","visibility":"private","teacher_name":"Giảng viên","joined":1}]
```

### Tham gia

- `JOIN_ROOM_BY_CODE|code`: mã đúng 6 ký tự ASCII chữ/số, phân biệt hoa/thường.
  Tham gia được thi thật và luyện tập riêng tư nếu không bị banned.
- `JOIN_ROOM_BY_CODE|code|expected_room_id`: dùng khi nhập mã từ một dòng đã chọn;
  nếu mã thuộc phòng khác trả ROOM_CODE_MISMATCH.
- `JOIN_ROOM|room_id`: chỉ cho tự tham gia phòng luyện tập công khai từ danh sách.
- Thành công: `OK|JOIN_ROOM|JSON_OBJECT` kèm LF. JSON gồm room_id, room_name, type.
  Nếu đã active thì cũng trả thành công, không thêm trùng và không ghi đè banned.
- Chỉ lưu room_students; không tạo attempts hoặc bắt đầu làm bài.
- Client hiện thông báo và tải trang đầu của tab OFFICIAL/PRACTICE theo loại phòng.
  Sinh viên bấm Vào phòng trên dòng đã tham gia để mở phòng chờ.
- Lỗi: `ERR|CODE` kèm LF; gồm UNAUTHENTICATED, FORBIDDEN, INVALID_REQUEST,
  INVALID_ROOM_CODE, ROOM_NOT_FOUND, ROOM_CODE_MISMATCH, ROOM_BANNED,
  ROOM_NOT_PUBLIC, DATABASE_ERROR, RESPONSE_TOO_LARGE.
  Không tự retry khi timeout; tải lại danh sách để kiểm tra kết quả trước khi gửi lại.

### Phân chia code

- student_rooms.c/.h: quyền student, lọc danh sách, lưu thành viên.
- protocol.c: chuyển ba lệnh tới handler bằng DB chung và ID đăng nhập.
- network.py: khóa cặp gửi/nhận trên cùng socket, validation, parser JSON/phản hồi.
- StudentView: điều phối yêu cầu, trạng thái chờ, chuyển danh mục và phân trang.
- JoinRoomForm/RoomList: component hiển thị và phát signal, không truy cập DB.
- StudentRoomWorker: gọi network ở luồng phụ; không sửa widget từ luồng phụ.

Kiểm tra với server chính và DB tạm theo schema/seed dự án:

```bash
make build-server
.venv/bin/python server/tests/test_room_server.py
.venv/bin/python server/tests/test_student_rooms.py
QT_QPA_PLATFORM=offscreen .venv/bin/python server/tests/test_student_rooms_ui.py
PYTHONPATH=client .venv/bin/python -m unittest discover -s client/tests
```

Chạy sử dụng: khởi động lại server bằng `make run-server`, sau đó mở
`.venv/bin/python client/main.py`. DB mới nạp seed có sinh viên
`sv.an20230001@sis.hust.edu.vn`, mật khẩu mẫu `password123`.

## 5. Danh sách phòng giảng viên và phòng chờ

```text
LIST_TEACHER_ROOMS|cursor
OK|LIST_TEACHER_ROOMS|next_cursor|[...]
GET_ROOM_DETAILS|room_id
OK|GET_ROOM_DETAILS|{...}
```

Danh sách chỉ trả phòng do giảng viên đăng nhập quản lý, gồm mã chia sẻ và số kíp;
20 phòng/trang, cursor=0 để bắt đầu hoặc kết thúc phân trang.
Chi tiết phòng chỉ dành cho chủ phòng hoặc sinh viên có membership active.
LIST_TEACHER_ROOMS dùng cùng phân trang như sinh viên: 20 phòng/trang, room_id giảm dần,
cursor=0 bắt đầu, next_cursor=0 kết thúc; mã phòng chỉ trả cho chủ phòng.

Phản hồi gồm room_id, room_name, type, visibility, teacher_name, can_manage
(cờ chủ phòng), member_count, server_time và sessions. Mỗi session chứa tên kíp,
ID/tên đề, môn, thời lượng, số câu, giờ mở/đóng và trạng thái đã lưu trong DB.
Không trả mã phòng qua chi tiết, ngân hàng đề, câu hỏi hay đáp án.

Phòng chờ polling mỗi 3 giây khi hiển thị, dừng khi rời trang hoặc mất quyền/mạng.
Timestamp theo giờ địa phương server, định dạng YYYY-MM-DD HH:MM:SS.
API không tạo lịch hay mở kíp. Server tự cập nhật kíp thi thật scheduled/running quá end_time
sang completed qua vòng poll (khi rảnh tối đa khoảng 5 giây), và đồng bộ trước khi trả chi tiết phòng.
Không đổi kíp cancelled; không tự nộp/chấm các lượt đang làm.
Quản lý câu hỏi, ngân hàng đề và vòng đời kíp thuộc module của thành viên khác.
Mỗi session trả thêm attempt=null hoặc {attempt_id,status} của chính sinh viên.
Giảng viên không nhận lượt của sinh viên qua trường này. Nút Vào thi gọi START_ATTEMPT riêng.

Lỗi thêm: ROOM_NOT_JOINED; phản hồi lỗi dùng ERR|CODE và kết thúc LF.

## 6. Sinh viên vào ca và xem câu hỏi

```text
START_ATTEMPT|session_id
OK|START_ATTEMPT|JSON_OBJECT
```

Server lấy student_id từ phiên TCP, kiểm tra sinh viên approved, membership active,
đề published, ca running và giờ mở <= giờ server < giờ đóng. Không nhận student_id
hoặc exam_id do client chọn thay ca. Lượt đã nộp/hủy/hết thời lượng bị từ chối.

Lần đầu tạo attempts và chọn exams.question_count câu cùng môn của đề vào
attempt_questions trong một transaction; thiếu câu hoặc phản hồi quá lớn thì rollback.
Schema hiện chưa có exam_questions nên đây là chọn từ ngân hàng môn học, không phải
bộ câu cố định riêng từng đề. Vào lại trả cùng ID câu và giờ bắt đầu, không bốc lại.
Các bảng hiện giữ ID câu, chưa snapshot nội dung/lựa chọn bất biến.

JSON gồm attempt_id, session_id, session_name, exam_title, server_time, deadline,
questions. Mỗi câu có attempt_question_id, question_id, content, question_type,
options (option_id, content) và saved_answer (option_ids, text) của chính sinh viên.
Không trả is_correct hoặc đáp án đúng short_answer.
Deadline là thời điểm sớm hơn giữa giờ đóng ca và giờ bắt đầu lượt + thời lượng đề.

Client cho sinh viên chọn ca, bấm Vào thi hoặc nhấp đúp. Nút chỉ bật khi ca running
và đang trong khung giờ server trả. Khi xem câu hỏi tạm dừng polling; quay lại phòng
chờ thì tải lại trạng thái. Đáp án được lưu qua SAVE_ANSWER trước khi nộp bài.

## 7. Lưu đáp án và nộp bài

```text
SAVE_ANSWER|attempt_question_id|{"option_ids":[1,2]}
SAVE_ANSWER|attempt_question_id|{"text":"nội dung trả lời"}
OK|SAVE_ANSWER|attempt_question_id
SUBMIT_EXAM|attempt_id
OK|SUBMIT_RESULT|score|correct_count|question_count
```

Một lựa chọn nhận tối đa một option_id; nhiều lựa chọn nhận một mảng ID không trùng.
Mảng rỗng hoặc text rỗng xóa câu trả lời trước. Text tối đa 500 byte UTF-8.
JSON được escape trước khi gửi để LF trong nội dung không phá khung bản tin TCP.
Server xác minh chủ lượt thi, tài khoản approved, thành viên active, ca running và
còn thời gian; sai quyền/thời gian trả ERR|ANSWER_NOT_ALLOWED. Option phải thuộc câu.
Mỗi lần lưu thay thế nguyên câu trong transaction; lưu lại cùng payload không tạo trùng.
Bảng answers cho phép nhiều dòng mỗi attempt_question_id để bộ chấm nhiều lựa chọn
hiện có đọc được. Server tự chuyển bảng cũ khi khởi động, giữ dữ liệu đã lưu.
Client gộp chỉnh sửa trong 500 ms, gửi tuần tự, giữ bản mới nếu sửa trong lúc gửi.
Nộp bài phải chờ lưu hết; lỗi lưu thì chưa gửi SUBMIT_EXAM. Sau nộp khóa chỉnh sửa và quay lại phòng chờ; không tự hiển thị điểm.

## 8. Xem kết quả đã nộp tại phòng chờ

```text
GET_ATTEMPT_RESULT|attempt_id
OK|GET_ATTEMPT_RESULT|JSON_OBJECT
```

Chỉ tài khoản sinh viên approved, membership active và là chủ lượt submitted mới xem được.
Lượt chưa nộp/không có quyền trả ERR|RESULT_NOT_AVAILABLE; không cần kíp còn running.
JSON gồm attempt_id, session_name, exam_title, score, submit_at; không trả câu hỏi,
đáp án đúng hoặc số câu đúng. UI hiện Xem kết quả theo ca được chọn có lượt submitted,
đồng thời khóa Vào thi. Khi đang làm dở và còn trong giờ, nút là Tiếp tục làm bài.
Đề đã bốc giữ ID câu trong attempt_questions và lựa chọn trong answers theo lượt;
chưa có snapshot bất biến nội dung câu hỏi/đáp án của ngân hàng.

## 9. Theo dõi sinh viên đang làm bài trong kíp

```text
GET_SESSION_PROGRESS|session_id|cursor
OK|GET_SESSION_PROGRESS|JSON_OBJECT
```

Chỉ giảng viên approved là chủ phòng chứa kíp được đọc. Cursor đầu là 0; tối đa
20 lượt/trang theo attempt_id tăng dần, next_cursor=0 khi hết. Không tạo thí sinh
hoặc đổi trạng thái lượt. Chỉ liệt kê attempts.in_progress của đúng session_id;
không liệt kê thành viên chưa bắt đầu hoặc người làm kíp khác. Lượt đã nộp xem tại thống kê.
JSON gồm session_id, room_id, session_name, exam_title, status, server_time,
next_cursor và participants. Mỗi dòng gồm attempt_id, student_id, fullname, email,
start_at, total (số câu thực tế trong lượt), answered (số câu có đáp án đã lưu),
remaining_seconds, last_saved (có thể null).
Câu nhiều lựa chọn dùng EXISTS để không đếm một câu nhiều lần. Không trả điểm,
nội dung đáp án, đáp án đúng hay thông tin online. Hết giờ nhưng chưa nộp vẫn
là in_progress trong DB, màn hình ghi Hết giờ; chưa triển khai tự nộp/chấm bài.
Giao diện hỏi lại mỗi 3 giây khi đang xem, dừng khi chuyển tab hoặc quay lại.
Đồng hồ giữa hai lần nhận dùng thời gian đơn điệu; mốc thời gian do server tính.

### Lượt luyện tập và lịch sử

- `START_ATTEMPT|session_id`: thi thật vẫn chỉ một lượt. Phòng luyện tập tiếp tục lượt đang làm; nếu lượt gần nhất đã nộp thì tạo `attempt_id` mới và bốc câu mới. Thời gian mở/đóng kíp và thời lượng đề vẫn áp dụng như trước.
- `LIST_PRACTICE_ATTEMPTS|session_id|before_id`: lịch sử của chính sinh viên đã tham gia phòng, tối đa 20 lượt đã nộp, ID giảm dần. `before_id=0` lấy trang đầu; dùng ID cuối làm cursor để xem trang cũ hơn. Phản hồi `OK|LIST_PRACTICE_ATTEMPTS|{"session_id":...,"attempts":[{"attempt_id":...,"score":...,"submit_at":...}]}`.
- `GET_ATTEMPT_RESULT|attempt_id`: vẫn kiểm tra chủ sở hữu và trạng thái đã nộp. Thi thật trả `review: null`; luyện tập trả bản chụp câu hỏi, lựa chọn đã chọn, đáp án đúng và kết quả từng câu trong `review`.
- Bản chụp được lưu trong transaction nộp bài vào `practice_reviews`. Lượt nộp trước phiên bản này chỉ có điểm vì chưa có bản chụp lịch sử; không tái dựng nội dung cũ từ ngân hàng hiện tại.
- Khởi động server tự migration bảng `attempts`, giữ nguyên ID/dữ liệu. Index chỉ cho một lượt đang làm mỗi sinh viên/kíp; trigger tiếp tục chặn lượt thứ hai của thi thật.
