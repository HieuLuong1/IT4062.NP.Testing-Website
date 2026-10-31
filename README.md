# SOICTest — Hệ Thống Thi Trắc Nghiệm Trực Tuyến (IT4062 - Lập Trình Mạng)

Tài liệu này giúp các thành viên trong nhóm nắm bắt nhanh **kiến trúc**, **tổng hợp các chức năng nghiệp vụ**, **luồng phối hợp giữa các file** và **cấu trúc khung thư mục** của dự án để thống nhất cách làm việc mà không cần đọc thêm tài liệu rời rạc bên ngoài.

---

## 1. Tổng Quan Kiến Trúc & Cách Hoạt Động

Dự án sử dụng mô hình **Client–Server kết nối trực tiếp qua mạng TCP** (không qua môi trường web hay cổng trung gian) để tập trung đúng trọng tâm môn Lập trình mạng bằng ngôn ngữ C:

```text
+------------------------------------+                  +------------------------------------+
|       DESKTOP CLIENT (PyQt6)       |                  |            C TCP SERVER            |
|                                    |  Kênh truyền TCP |                                    |
|  - Giao diện Admin, GV, Sinh viên  | <==============> |  - Phục vụ nhiều máy cùng lúc      |
|  - Giám sát thi (bắt Alt+Tab)      | (Mỗi câu lệnh kết|  - Xử lý nghiệp vụ & đếm giờ thi   |
|  - Luồng lắng nghe tin từ Server   |  thúc bằng '\n') |  - Lưu trữ trực tiếp vào file CSDL |
|    để cập nhật màn hình tức thì    |                  |    SQLite (không cần cài server DB)|
+------------------------------------+                  +------------------------------------+
```

### Giải thích các khái niệm cốt lõi:
- **Kênh truyền TCP & Dấu kết thúc `\n`**: Client và Server kết nối trực tiếp với nhau. Vì đường truyền TCP là một dòng byte liên tục (dữ liệu có thể bị dính vào nhau hoặc đứt đoạn), quy ước mỗi thông điệp gửi đi luôn kết thúc bằng ký tự xuống dòng `\n` để bên nhận biết chính xác khi nào hết một câu lệnh.
- **Phục vụ nhiều máy cùng lúc (select / poll)**: Server C chỉ cần một tiến trình duy nhất nhưng có thể đồng thời theo dõi và phục vụ hàng chục máy sinh viên đang làm bài mà không bị treo hay nghẽn.
- **Luồng lắng nghe ngầm phía Client**: Giao diện phần mềm chạy ở luồng chính, bên cạnh đó có một luồng chạy ngầm phía sau chuyên "ngồi canh" tin nhắn từ Server. Khi có tin mới, luồng này báo cho giao diện cập nhật ngay mà không làm đơ hay giật lag ứng dụng.
- **Giám sát thi (Bắt Alt+Tab)**: Ứng dụng Client có khả năng phát hiện khi thí sinh bấm chuyển sang cửa sổ khác hoặc click chuột ra ngoài vùng thi để gửi cảnh báo gian lận về Server.
- **CSDL nhúng SQLite**: Dữ liệu toàn bộ hệ thống được lưu gọn gàng vào một file duy nhất trên Server. Không cần cài đặt hay bật các dịch vụ CSDL nặng nề như MySQL/PostgreSQL, giúp cả nhóm dễ dàng chạy thử mà không lo lỗi môi trường.

---

### Luồng truyền nhận bản tin trong hệ thống:

Hệ thống hoạt động dựa trên 2 luồng giao tiếp cơ bản:

1. **Luồng Yêu cầu – Phản hồi (Client gửi yêu cầu $\rightarrow$ Server trả lời)**:
   - **Bước 1**: Người dùng bấm nút trên giao diện (ví dụ: Đăng nhập, Chọn đáp án, Bấm nộp bài...).
   - **Bước 2**: Phía Client đóng gói thao tác thành một câu lệnh dạng chuỗi văn bản (kết thúc bằng `\n`) và gửi qua đường truyền TCP.
   - **Bước 3**: Server đọc câu lệnh, nhận diện yêu cầu, kiểm tra tính hợp lệ và truy vấn/cập nhật dữ liệu trong CSDL.
   - **Bước 4**: Server gửi câu trả lời về cho Client để cập nhật giao diện (ví dụ: thông báo thành công, chuyển màn hình, nạp danh sách câu hỏi).

2. **Luồng Server chủ động thông báo (Server Push / Broadcast)**:
   - **Bước 1**: Khi có sự kiện chung xảy ra (ví dụ: Giảng viên bấm mở đề, đồng hồ thi hết giờ, hoặc Server phát hiện thí sinh vi phạm quá số lần quy định).
   - **Bước 2**: Server tự động gửi tin nhắn đồng loạt tới tất cả các máy Client đang có mặt trong phòng thi đó.
   - **Bước 3**: Luồng lắng nghe ngầm trên mỗi máy Client lập tức bắt được tin nhắn và ra lệnh cho giao diện tự động chuyển sang đề thi, cập nhật đồng hồ hoặc khóa bài thi ngay lập tức mà người dùng không cần thao tác gì thêm.

---

## 2. Tóm Tắt Các Chức Năng Của Hệ Thống

Để mọi người nhớ lại toàn bộ bức tranh dự án, dưới đây là các chức năng chính theo từng luồng:

1. **Tài khoản & Phân quyền (Admin, Giảng viên, Sinh viên)**:
   - Đăng ký tài khoản yêu cầu đúng định dạng email ĐHBK Hà Nội (`@sis.hust.edu.vn` cho SV, `@hust.edu.vn` cho GV/Admin).
   - Tài khoản đăng ký mới ở trạng thái **Chờ duyệt (Pending)**; Admin phê duyệt mới có thể đăng nhập.
   - Chặn đăng nhập trùng lặp trên 2 thiết bị cùng lúc.
2. **Theo dõi Log hệ thống**:
   - Ghi nhận mọi sự kiện mạng, đăng nhập, tạo phòng, nộp bài và cảnh báo gian lận để Admin tra cứu.
3. **Ngân hàng câu hỏi & Câu hỏi tham số động**:
   - Hỗ trợ 3 dạng câu hỏi: **Chọn 1 đáp án đúng**, **Chọn nhiều đáp án đúng**, và **Điền từ/số ngắn**.
   - Phân loại theo **4 mức độ khó**: Dễ, Trung bình, Khó, Cực khó.
   - **Tính năng mở rộng (Parameterized Questions)**: Cho phép tạo câu hỏi có biến số động (mỗi sinh viên nhận số liệu đầu vào khác nhau nhưng cách tính và độ khó tương đương).
4. **Tạo bài thi / Đề thi**:
   - Chọn câu hỏi thủ công hoặc sinh ngẫu nhiên theo ma trận độ khó.
   - **Tạo đề theo chuỗi (Kíp 1 $\rightarrow$ Kíp 2)**: Cho phép kế thừa/trích xuất một tỷ lệ câu hỏi từ đề kíp trước để tạo đề kíp sau.
   - **Sửa đáp án tự động chấm lại (Auto-regrade)**: Nếu phát hiện sai sót và sửa đáp án gốc trong ngân hàng/đề thi, hệ thống tự động tính lại điểm cho các bài làm đã nộp.
5. **Quản lý & Tham gia Phòng thi**:
   - Phòng thi có **mã 6 ký tự** để sinh viên nhập và vào phòng chờ.
   - Hỗ trợ 2 chế độ: **Thi thật (Official)** và **Luyện tập (Practice)**, có thời gian mở/đóng và thời lượng làm bài.
   - Khi tới giờ hoặc Giảng viên bấm bắt đầu, Server **Broadcast** tín hiệu mở đề đồng loạt cho các thí sinh trong phòng.
6. **Làm bài, Chỉnh sửa đáp án & Chống gian lận**:
   - Mỗi lần thí sinh chọn hoặc đổi đáp án, Client gửi bản tin lưu tức thì về Server; nếu rớt mạng vào lại sẽ khôi phục nguyên trạng đáp án và thời gian còn lại.
   - **Luật nộp bài**: Ở chế độ Thi thật, thí sinh chỉ được phép bấm nộp sớm khi đã trôi qua tối thiểu **2/3 thời gian làm bài**; khi hết giờ Server tự động thu bài.
   - **Chống gian lận**: Client bắt sự kiện mất tiêu điểm cửa sổ (Alt+Tab / chuyển sang ứng dụng khác) và báo về Server. Vi phạm **quá 3 lần** sẽ bị Server cưỡng chế thu bài và hủy kết quả (**0 điểm**).
7. **Nộp bài, Xem điểm & Thống kê**:
   - **Sinh viên**: Nhận điểm ngay sau khi nộp. Ở chế độ **Thi thật**, sinh viên chỉ xem được tổng điểm chứ **không xem được đáp án đúng/sai chi tiết từng câu** (chế độ Luyện tập thì xem được).
   - **Giảng viên**: Xem bảng xếp hạng phòng thi, phổ điểm (Min, Max, Trung vị, Điểm TB), tỷ lệ trả lời đúng/sai của từng câu hỏi và thời gian làm bài trung bình.

---

## 3. Cấu Trúc Khung Dự Án & Vai Trò Từng File

Mỗi file trong khung dưới đây đều đã có sẵn **comment gợi ý luồng dữ liệu (Data Flow) và các ý cần xử lý** (nhưng không viết sẵn code áp đặt) để các thành viên làm việc độc lập, không bị xung đột Git và thoải mái sáng tạo:

```text
IT4062.NP.Testing-Website/
├── Makefile                    # Lệnh tắt để build C server và chạy Python client
├── .env.example                # Mẫu cấu hình cổng kết nối và đường dẫn DB
├── README.md                   # Tài liệu hướng dẫn chung này
│
├── server/                     # === BACKEND & NETWORK SERVER (C + SQLite3) ===
│   ├── Makefile                # Biên dịch mã nguồn C với cờ -lsqlite3
│   ├── data/
│   │   ├── schema.sql          # Định nghĩa các bảng SQLite (Users, Questions, Exams, Rooms...)
│   │   └── seed_sample.sql     # Dữ liệu mẫu (Admin, GV, SV, Câu hỏi, Phòng thi) để test nhanh
│   ├── include/
│   │   └── server.h            # Header chung (hằng số cấu hình, struct phiên Client, khai báo hàm)
│   └── src/
│       ├── main.c              # Khởi tạo TCP Socket, vòng lặp select()/poll(), cắt dòng '\n'
│       ├── protocol.c          # Phân tích mã lệnh (Parser), điều phối hàm & gửi Broadcast/Push
│       ├── db.c                # Kết nối SQLite3, chạy schema.sql và các hàm tiện ích truy vấn
│       ├── auth.c              # Xử lý Đăng ký (email HUST), Đăng nhập, Admin duyệt TK & ghi Log
│       ├── exam_manager.c      # Xử lý Ngân hàng câu hỏi, Đề thi (kế thừa kíp, chấm lại) & Phòng thi
│       └── exam_session.c      # Xử lý Làm bài, lưu đáp án tức thì, đếm giờ, bắt gian lận & Thống kê
│
└── client/                     # === DESKTOP CLIENT UI (Python + PyQt6) ===
    ├── requirements.txt        # Các thư viện Python cần thiết (PyQt6, matplotlib)
    ├── main.py                 # Điểm khởi chạy ứng dụng Client
    ├── network.py              # Kết nối Raw TCP Socket và luồng ngầm (QThread) nhận Server Push
    └── ui/
        ├── app_window.py       # Cửa sổ chính (QStackedWidget) chuyển đổi giữa các màn hình
        ├── auth_view.py        # Màn hình Đăng nhập & Đăng ký (kiểm tra email HUST)
        ├── admin_view.py       # Màn hình Admin (Duyệt tài khoản Pending, Xem Log hệ thống)
        ├── teacher_view.py     # Màn hình Giảng viên (Câu hỏi, Đề thi, Phòng thi, Biểu đồ thống kê)
        └── student_view.py     # Màn hình Sinh viên (Nhập mã 6 ký tự, Làm bài, Bắt Alt+Tab, Xem điểm)
```

---

## 4. Gợi Ý Phân Chia Công Việc & Hướng Dẫn Chạy

### Gợi ý chia việc để không đụng độ file (Git Conflict)
- **Thành viên 1 (Core Network & Auth)**: Phụ trách `main.c`, `protocol.c`, `auth.c` và màn hình `auth_view.py`, `admin_view.py`.
- **Thành viên 2 (Database & Quản lý Đề/Phòng thi)**: Phụ trách `schema.sql`, `seed_sample.sql`, `db.c`, `exam_manager.c` và màn hình `teacher_view.py` (phần Câu hỏi, Đề thi, Phòng thi).
- **Thành viên 3 (Phiên thi Realtime, Chống gian lận & Thống kê)**: Phụ trách `exam_session.c`, `network.py` và màn hình `student_view.py` + tab Thống kê trên `teacher_view.py`.

### Cách biên dịch và khởi chạy

1. **Cài đặt thư viện cần thiết (trên Ubuntu/Debian)**:
   ```bash
   sudo apt-get update && sudo apt-get install -y build-essential libsqlite3-dev python3-pip
   pip install -r client/requirements.txt
   ```

2. **Biên dịch và chạy C Server**:
   ```bash
   make build-server
   make run-server
   ```

3. **Chạy ứng dụng Desktop Client**:
   ```bash
   make run-client
   ```
