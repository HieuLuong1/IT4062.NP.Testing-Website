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

- Các form/bảng chỉ quản lý hiển thị và phát signal; không mở socket hay truy vấn DB.
  TeacherRooms và RoomLobby là các trang điều phối, gọi network qua worker.
- `NavigationBar` ghép hai thanh và giữ nguyên các signal đang được AppWindow
  sử dụng. Xác nhận đăng xuất và hộp thoại hồ sơ vẫn được xử lý ở đây.
- `TeacherView` nhận `RoomForm.create_requested`, lấy dữ liệu và chạy worker.
  Worker trả dictionary qua signal, view chuyển về RoomForm.show_result().
- Menu hiện tại là menu thả xuống ở nút ba gạch, chưa phải sidebar dọc.
- Các chương trình test tạo phòng vẫn dùng TeacherView như trước; việc tách file
  không thay đổi giao thức TCP hoặc handler C.

## Màn hình sinh viên

StudentView được ghép trong AppWindow và dùng chung NavigationBar. Menu MY_EXAMS
chuyển về danh mục OFFICIAL, PRACTICE chuyển về PRACTICE.

- components/join_room_form.py: ô mã và nút tham gia, phát signal join_requested.
- components/room_list.py: bảng phòng, hai tab, trang trước/sau, nút theo từng dòng.
- student_view.py: giữ nút tải lại và một worker mỗi lúc; cập nhật đúng tab OFFICIAL/PRACTICE sau khi tham gia.
- workers/student_room_worker.py: gọi list_rooms/join_room_by_code/join_public_room.
- network.py: giữ request lock trong cả send và recv để không lẫn phản hồi.

MY chỉ hiển thị thành viên active. Danh sách chung chỉ luyện tập công khai và
không có phòng bị banned. Không trả mã phòng từ API danh sách. Sau tham gia chỉ
hiển thị danh sách đã cập nhật; phần ca thi/làm bài thuộc chức năng tiếp theo.

## Danh sách phòng teacher và phòng chờ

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

- Phòng chờ có nút Vào thi/Tiếp tục/Xem kết quả trên từng dòng kíp; không cần chọn dòng trước.
- Chỉ sinh viên active được vào ca running trong khung giờ thi; server kiểm tra lại.
- RoomLobbyWorker gọi NetworkClient.start_attempt() để tạo/khôi phục lượt thi.
- components/session_questions.py hiển thị câu và lựa chọn, không lộ đáp án đúng.
- Tự lưu đáp án sau 500 ms, khôi phục khi vào lại; bảng số câu trắng/xanh theo nội dung đã trả lời.
- Nộp bài chờ lưu hết rồi gọi SUBMIT_EXAM của module chấm bài hiện có; nộp xong khóa chỉnh sửa và quay về phòng chờ.
- Tạm dừng polling khi xem câu hỏi và tiếp tục khi quay lại.
- Hiện chọn câu theo môn của đề và question_count, chưa có bộ câu riêng theo exam_id.

## Luồng phòng dùng chung

- RoomForm giữ widget và cung cấp get_values(), set_busy(), show_result(). TeacherView
  chỉ chụp cấu hình, gọi CreateRoomWorker rồi chuyển kết quả về form.
- StudentView và TeacherRooms điều phối network/worker, phân trang bằng cursor_history,
  next_cursor và _load_page(). Hai danh sách đều lấy phòng mới nhất trước, 20 phòng/trang.
- RoomList và TeacherRoomList chỉ hiển thị bảng, khóa/mở nút và phát sự kiện theo dòng.
  Nút tải lại thuộc view chứa bảng. TeacherRoomList xử lý sao chép mã tại giao diện.
- NetworkClient kiểm tra JSON, ID, cursor và trường phòng/kíp trước khi chuyển dữ liệu lên UI.
- Sinh viên tham gia theo mã hoặc luyện tập công khai; sau thành công tải lại đúng tab.
  Mở phòng dùng RoomLobby chung; server kiểm tra chủ phòng hoặc membership active.

- Phòng chờ có trạng thái bài của sinh viên và nút Xem kết quả cho lượt đã nộp;
  lượt submitted/cancelled_cheat không được vào thi lại. Điểm chỉ hiện khi bấm xem.
- Server tự kết thúc kíp thi thật quá giờ; chưa tự nộp/chấm bài đang làm.

## Điều hướng từ phòng chờ giảng viên

- Tạo kíp thi mở tab Đề thi & Ca thi và chọn sẵn phòng bằng room_id sau khi dropdown tải xong.
- Nút Thống kê cạnh Tạo kíp thi mở tab Thống kê & Xuất kết quả theo room_code của phòng.
  Từng dòng kíp của giảng viên chỉ giữ nút Theo dõi; thống kê hiển thị các kíp của cả phòng.
- Các signal đi từ RoomLobby qua TeacherRooms tới TeacherView; không tạo thêm API,
  không sửa ExamSessionPanel hoặc các hàm thống kê/xuất kết quả hiện có.

## Theo dõi kíp thi

Giảng viên bấm Theo dõi ở dòng kíp trong phòng chờ để mở SessionMonitor.
Trang chỉ hiển thị lượt đang làm của kíp đó, tự tải lại mỗi 3 giây, có phân trang.
Đếm số câu đã trả lời từ dữ liệu đã lưu, không đếm số lựa chọn. Lượt hết hạn
hiện Hết giờ; lượt đã nộp rời danh sách theo dõi và vẫn có ở thống kê.
Không phân công sinh viên vào kíp, không theo dõi online và không sửa module chấm/tạo kíp.

## Đồng bộ giao diện phòng theo panel giảng viên

Các màn hình phòng, phòng chờ, làm bài và theo dõi dùng room_appearance.py:
card trắng bo góc 12px, nhãn trường 12px, tiêu đề 22px, bảng không kẻ ô dọc,
hàng xen kẽ và badge trạng thái màu. Form tạo phòng dùng CleanComboBox của Hiển.
TableActionButton dùng nút xanh nhạt, chữ xanh đậm như thao tác trong ngân hàng câu hỏi.
Style được giới hạn ở các màn hình phòng, không ghi đè panel tạo đề/ngân hàng câu hỏi
hay giao diện thống kê. Các worker, giao thức và nghiệp vụ giữ nguyên.
