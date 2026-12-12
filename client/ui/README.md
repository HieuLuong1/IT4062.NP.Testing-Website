# Cách ghép các thành phần giao diện

`AppWindow` là cửa sổ chính. Các trang được đặt trong `QStackedWidget`, còn
`NavigationBar` nằm bên trên và được dùng chung giữa các vai trò.

```text
AppWindow
├── NavigationBar
│   ├── TopBar                 logo, hồ sơ, thông báo, đăng xuất
│   │   └── icon_buttons.py    các icon vẽ bằng QPainter
│   └── RoomNavigation         thanh danh mục và nhãn vai trò
│       └── RoomMenuButton     menu ba gạch chọn danh mục phòng
└── TeacherView                ghép form và điều phối yêu cầu
    ├── RoomForm               ô nhập, lựa chọn, nút, thông báo và mã phòng
    │   └── custom_inputs.py   input/nút dùng chung với đăng nhập, đăng ký
    └── CreateRoomWorker       tác vụ mạng ở luồng phụ (client/workers/)
```

- File trong `components/` chỉ quản lý hiển thị và phát signal; không mở socket
  hay truy vấn database. Có thể import riêng TopBar hoặc RoomForm ở trang khác.
- `NavigationBar` ghép hai thanh và giữ nguyên các signal đang được AppWindow
  sử dụng. Xác nhận đăng xuất và hộp thoại hồ sơ vẫn được xử lý ở đây.
- `TeacherView` nhận `RoomForm.create_requested`, lấy dữ liệu và chạy worker.
  Worker trả dictionary qua signal, view cập nhật kết quả trên form.
- Menu hiện tại là menu thả xuống ở nút ba gạch, chưa phải sidebar dọc.
- Các chương trình test tạo phòng vẫn dùng TeacherView như trước; việc tách file
  không thay đổi giao thức TCP hoặc handler C.

## Màn hình sinh viên

StudentView được ghép trong AppWindow và dùng chung NavigationBar. Menu MY_EXAMS
chuyển về danh mục MY, PRACTICE chuyển về PUBLIC_PRACTICE.

- components/join_room_form.py: ô mã và nút tham gia, phát signal join_requested.
- components/room_list.py: bảng phòng, hai tab, tải lại, trang trước/sau, nút tham gia.
- student_view.py: chỉ một worker mỗi lúc; ghi nhớ cursor và cập nhật MY sau khi join.
- workers/student_room_worker.py: gọi list_rooms/join_room_by_code/join_public_room.
- network.py: giữ request lock trong cả send và recv để không lẫn phản hồi.

MY chỉ hiển thị thành viên active. Danh sách chung chỉ luyện tập công khai và
không có phòng bị banned. Không trả mã phòng từ API danh sách. Sau tham gia chỉ
hiển thị danh sách đã cập nhật; phần ca thi/làm bài thuộc chức năng tiếp theo.

## Danh sách phòng teacher và phòng chờ chỉ đọc

- TeacherView gồm Phòng của tôi và Tạo phòng.
- components/teacher_rooms.py: danh sách phòng của teacher, mã chia sẻ, phân trang, xem phòng.
- components/room_lobby.py: xem thông tin phòng, lịch kíp và trạng thái có sẵn.
- workers/room_lobby_worker.py: chỉ gửi yêu cầu danh sách/chi tiết phòng.
- StudentView mở phòng chờ từ phòng đã tham gia; quay lại không xóa membership.
- Polling mỗi 3 giây khi hiển thị, dừng khi rời trang/đóng cửa sổ/mất quyền hoặc lỗi mạng.
- Không có form tạo đề, ngân hàng câu hỏi, tạo lịch hay nút bắt đầu kíp.
- Lịch/trạng thái kíp được đọc từ DB do module phụ trách kíp thi cập nhật.

## Giao diện dùng chung

`ui/theme.py` là nguồn màu sắc, palette và stylesheet chung, lấy đăng nhập làm chuẩn:
xanh #1e3c72, nền #f7f9fa, thẻ trắng bo góc 12px, ô nhập/nút bo góc 6px.
AuthView, AppWindow và các trang/component dùng apply_theme để có cùng màu chữ,
trạng thái disabled, bảng, tab, combobox và scrollbar trên cả light/dark mode.
StyledLineEdit và PrimaryButton dùng các stylesheet chung từ theme.
Khi thêm trang mới, gọi apply_theme cho trang; tránh tự sao chép stylesheet bảng/nút.
Chỉ giữ style riêng cho trạng thái nghiệp vụ (thành công/cảnh báo/lỗi), tiêu đề và thanh thương hiệu.

## Sinh viên vào ca, xem câu hỏi

- Phòng chờ có nút Vào thi ca đã chọn phía trên bảng, hỗ trợ nhấp đúp vào ca.
- Chỉ sinh viên active được vào ca running trong khung giờ thi; server kiểm tra lại.
- RoomLobbyWorker gọi NetworkClient.start_attempt() để tạo/khôi phục lượt thi.
- components/session_questions.py hiển thị câu và lựa chọn, không lộ đáp án đúng.
- Tự lưu đáp án sau 500 ms, khôi phục khi vào lại; bảng số câu trắng/xanh theo nội dung đã trả lời.
- Nộp bài chờ lưu hết rồi gọi SUBMIT_EXAM của module chấm bài hiện có; nộp xong khóa chỉnh sửa.
- Tạm dừng polling khi xem câu hỏi và tiếp tục khi quay lại.
- Hiện chọn câu theo môn của đề và question_count, chưa có bộ câu riêng theo exam_id.
