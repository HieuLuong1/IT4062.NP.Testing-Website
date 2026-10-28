# ĐẶC TẢ DỰ ÁN CHI TIẾT — HỆ THỐNG THI TRẮC NGHIỆM TRỰC TUYẾN (SOICTEST)

> **Học phần:** Lập trình mạng (IT4062) / Thực hành Lập trình mạng  
> **Bài toán:** Xây dựng ứng dụng thi trắc nghiệm trực tuyến theo mô hình Client – Server  
> **Nguyên tắc tài liệu:**  
> - **Bản chính (Nghiệp vụ & phân quyền):** Là căn cứ **ưu tiên cao nhất** về mặt quy tắc nghiệp vụ, luồng xử lý và phân quyền chức năng.  
> - **Bản phụ (Đặc tả thiết kế & thang điểm):** Cung cấp khung **chấm điểm (rubric)**, yêu cầu kỹ thuật mạng (TCP socket, stream framing), xử lý các trường hợp biên (edge cases) và danh mục các tính năng nâng cao.  
> - **Cơ chế Đăng ký & Kích hoạt tài khoản (Thống nhất chốt):** Sinh viên và Giáo viên được gửi form đăng ký tự do bằng **Email trường** (trạng thái ban đầu: `PENDING`). **Admin thực hiện phê duyệt (Approve/Reject)** trên trang quản trị để kích hoạt tài khoản. Cơ chế này loại bỏ hoàn toàn rủi ro và sự phức tạp của dịch vụ gửi thư SMTP/Gmail bên ngoài (không sợ lộ mật khẩu, không bị chặn spam, 100% chạy mượt khi demo offline/local).

---

## PHẦN I: MÔ HÌNH VÀ KIẾN TRÚC HỆ THỐNG

### 1. Kiến trúc Client – Server
Hệ thống hoạt động theo nguyên tắc:
$$\text{Người dùng (GUI)} \longrightarrow \text{Client} \overset{\text{Socket / Network}}{\longleftrightarrow} \text{Server} \longrightarrow \text{Nghiệp vụ / Chấm điểm} \longleftrightarrow \text{Database}$$

- **Phía Client:** Chịu trách nhiệm hiển thị giao diện và tương tác người dùng. **Client không được tự ý quyết định các thông tin bảo mật hoặc ảnh hưởng đến tính công bằng của bài thi** (ví dụ: Client hiển thị đồng hồ đếm ngược nhưng Server quyết định bài thi đã hết giờ hay chưa; Client hiển thị điểm nhưng Server mới là nơi tính điểm chính thức).
- **Phía Server:** Trung tâm xử lý xác thực, quản lý phiên (session), kiểm soát quyền truy cập, điều phối trạng thái phòng thi, thu nhận đáp án, chấm điểm và lưu trữ cơ sở dữ liệu.

### 2. Kiến trúc thành phần thực tế của dự án (`SOICTest`)

| Thành phần | Thư mục | Công nghệ | Nhiệm vụ chính |
|---|---|---|---|
| **Frontend** | `frontend/` | React + Vite | Giao diện đồ họa (GUI) cho 3 vai trò: Admin, Teacher, Student. Gọi HTTP REST API cho các tác vụ quản lý và kết nối WebSocket khi tham gia ca thi. |
| **Backend & Gateway** | `backend/spring-app/` | Java 21 + Spring Boot | Xử lý logic nghiệp vụ, quản lý tài khoản & phê duyệt đăng ký, chấm điểm, lưu DB. Đóng vai trò **WebSocket-to-TCP Gateway** chuyển đổi thông điệp hai chiều giữa WebSocket (trình duyệt) và TCP Socket (Server C), đồng thời cung cấp API nội bộ cho Server C gọi sang. |
| **Network Server** | `network-c/` | C11 + POSIX Socket | **Trọng tâm môn IT4062:** Quản lý kết nối TCP (I/O Multiplexing bằng `select()`), xử lý truyền dòng byte stream (`\n` framing), kiểm tra định dạng bản tin JSON và điều phối luồng thi thời gian thực. |
| **Database** | PostgreSQL | PostgreSQL + Flyway | Lưu trữ cơ sở dữ liệu bền vững. Chỉ Spring Boot trực tiếp kết nối và đọc/ghi dữ liệu vào Database. |

---

## PHẦN II: NGƯỜI DÙNG, VAI TRÒ VÀ CƠ CHẾ ĐĂNG KÝ / ADMIN PHÊ DUYỆT

Hệ thống có 3 vai trò (Role) độc lập: `ADMIN`, `TEACHER`, `STUDENT`. Role được lưu và kiểm tra nghiêm ngặt tại Server.

### 1. Cơ chế Đăng ký Form & Admin Phê duyệt (Approval Flow)

Để giải quyết đồng thời:
1. Yêu cầu của đề bài: Có chức năng **Đăng ký tài khoản** (đáp ứng tiêu chí 2 điểm Rubric).
2. Yêu cầu của Bản chính (Mục I.3): Đề thi là tài sản trí tuệ, **Admin kiểm soát đầu vào** để ngăn ngừa người dùng vãng lai hoặc kẻ xấu vào phá hoại hệ thống.
3. Tránh rủi ro vận hành: Không phụ thuộc vào cấu hình SMTP bên thứ 3 (Gmail, App Password, rủi ro lộ key lên GitHub, lỗi rate limit, bộ lọc spam của trường HUST).

#### a. Quy định định dạng Email trường:
1. **Đối với Sinh viên (`STUDENT`):**
   - Định dạng: `<prefix><YY><XXXXX>@sis.hust.edu.vn` (ví dụ: `hientm235706@sis.hust.edu.vn`).
   - Kiểm tra Regex: Phần chữ viết tắt + 2 số khóa năm nhập học (`23` = 2023...) + 4-5 số mã sinh viên trong năm (`5706`) + đuôi `@sis.hust.edu.vn`.
   - Hệ thống tự động suy ra MSSV và năm học (`year_of_study`).
2. **Đối với Giáo viên (`TEACHER`):**
   - Định dạng: email giảng viên trường đuôi `@hust.edu.vn` hoặc `@soict.hust.edu.vn` (ví dụ: `anv@hust.edu.vn`).

#### b. Quy trình Đăng ký & Phê duyệt:
```mermaid
sequenceDiagram
    actor User as Sinh viên / Giáo viên
    participant Web as Frontend (React)
    participant Srv as Backend Server
    actor Admin as Quản trị viên (Admin)

    User->>Web: 1. Điền form: Họ tên, Email trường, Mật khẩu, CCCD, Role
    Web->>Srv: POST /api/v1/auth/register
    Srv->>Srv: Kiểm tra định dạng Email & Regex
    Srv->>Srv: Băm mật khẩu (BCrypt), lưu tài khoản với status = PENDING
    Srv-->>Web: Đăng ký thành công! Đang chờ Admin phê duyệt
    Note over User,Web: Chưa thể đăng nhập khi status = PENDING

    Admin->>Web: 2. Đăng nhập trang Admin, xem danh sách "Chờ duyệt"
    Web->>Srv: GET /api/v1/admin/registrations/pending
    Srv-->>Web: Danh sách tài khoản đang chờ
    Admin->>Web: 3. Bấm [Duyệt] hoặc [Từ chối]
    Web->>Srv: POST /api/v1/admin/registrations/{id}/approve
    Srv->>Srv: Cập nhật status = ACTIVE
    Srv-->>Web: Phê duyệt thành công!
    User->>Web: 4. Đăng nhập bình thường vào hệ thống
```

---

### 2. Phân Quyền & Quản Lý Các Vai Trò

#### a. Quản trị viên (`ADMIN` - Hiệu trưởng / Quản trị hệ thống)
- **Quản lý danh sách tài khoản & Phê duyệt đăng ký:**
  - Xem danh sách đăng ký chờ duyệt (`PENDING`), kiểm tra thông tin email trường và bấm **[Duyệt]** (`ACTIVE`) hoặc **[Từ chối]**.
  - Xem toàn bộ danh sách tài khoản trong trường, tìm kiếm, lọc theo vai trò và trạng thái.
  - Khóa hoặc Mở khóa tài khoản (`is_locked`). Khi bị khóa, tài khoản lập tức bị tước quyền truy cập và mọi phiên đang chạy bị thu hồi ngay lập tức.
- Giám sát toàn hệ thống: Xem thông tin phòng thi, đề thi, câu hỏi và xem **Log hoạt động (`activity_logs`)**.

#### b. Giáo viên (`TEACHER`)
- Đăng ký qua form bằng email `@hust.edu.vn`, chờ Admin duyệt.
- **Khai báo thông tin lần đầu (Bản chính I.3.a):**
  - Khi được duyệt và đăng nhập lần đầu, giáo viên hoàn thiện khai báo đầy đủ **Họ tên, CCCD** và thông tin chuyên môn (Khoa/Viện, Bộ môn, Chuyên ngành).
- Quyền chuyên môn:
  - Xem và quản lý ngân hàng câu hỏi, ngân hàng đề của các môn học phụ trách.
  - Quản lý phòng thi (CRUD), giám sát phòng/kíp thi đang diễn ra thời gian thực, xem thống kê kết quả.

#### c. Học sinh (`STUDENT`)
- Đăng ký qua form bằng email `@sis.hust.edu.vn`, chờ Admin duyệt.
- Quản lý phiên (Session): Đăng nhập nhận Session Token; gửi kèm token ở các request sau.
- Vào phòng thi thật bị kiểm soát bởi: **Mã phòng 6 ký tự / Mật khẩu phòng hoặc danh sách được giáo viên thêm vào**.
- Tham gia phòng thi, làm bài, nộp bài, xem kết quả cá nhân và luyện tập tự do.

---

## PHẦN III: ĐẶC TẢ CHI TIẾT CÁC LUỒNG NGHIỆP VỤ (ƯU TIÊN BẢN CHÍNH)

### 1. Quản lý Đề thi & Ngân hàng Câu hỏi

#### a. Ra câu hỏi & Ngân hàng câu hỏi
- **Gắn theo môn học (`courses`):** Mỗi ngân hàng câu hỏi gắn với môn học giáo viên lựa chọn.
- **Thông tin mỗi câu hỏi:**
  - Mã câu hỏi.
  - **3 dạng trắc nghiệm:**
    1. Trắc nghiệm 1 đáp án đúng (`MULTIPLE_CHOICE` / `SINGLE_CHOICE`).
    2. Trắc nghiệm Đúng / Sai (`TRUE_FALSE`).
    3. Trắc nghiệm Trả lời ngắn (`SHORT_ANSWER`).
  - **4 mức độ khó (mặc định hiển thị theo thứ tự):**
    1. Nhận biết (`RECOGNIZE` / mức 1)
    2. Thông hiểu (`UNDERSTAND` / mức 2)
    3. Vận dụng (`APPLY` / mức 3)
    4. Vận dụng cao (`ADVANCED` / mức 4)
  - Nội dung câu hỏi, danh sách lựa chọn (`options`), đáp án đúng, tác giả và thời gian tạo.
- **Hiển thị & Bộ lọc:**
  - Ngân hàng câu hỏi hiển thị theo thứ tự từng dạng: 1 đáp án $\rightarrow$ Đúng/Sai $\rightarrow$ Trả lời ngắn.
  - Sắp xếp mặc định theo độ khó từ Nhận biết đến Vận dụng cao; hỗ trợ tìm kiếm và lọc.
- **Quy tắc sửa / xóa câu hỏi (Bản chính II):**
  - Giáo viên có thể tự thêm câu hỏi mới trực tiếp vào ngân hàng bất kỳ lúc nào.
  - **Giáo viên chỉ được xóa câu hỏi do chính bản thân mình tạo ra**, tuyệt đối không được xóa câu hỏi của giáo viên khác.

#### b. Ra đề thi
- **Thông tin đề thi (`exams`):** Tên bài thi, mã bài thi, môn học, giáo viên phụ trách, số lượng câu hỏi học sinh phải làm (`question_count`), thời gian làm bài (`duration_minutes`), thời gian bắt đầu – kết thúc, trạng thái đề thi.
- **Phân quyền sửa đề thi:**
  - **Chỉ giáo viên phụ trách mới có quyền cập nhật và thay đổi cấu trúc/thông tin đề thi.**
  - Các giáo viên khác chỉ được xem, tham khảo hoặc góp ý, **tuyệt đối không được can thiệp vào cấu trúc đề**.
- **Cơ chế Nhiều kíp thi trong phòng (Kíp 1, Kíp 2,...):**
  - Một phòng thi có thể chia thành nhiều kíp thi (`sessions_in_rooms`).
  - Khi tạo đề thi cho **Kíp 2**, hệ thống **mặc định lấy giống hệt ngân hàng câu hỏi từ Kíp 1**, cho phép giáo viên chỉnh sửa, thêm bớt câu hỏi độc lập giữa 2 kíp.
- **Thuật toán lấy ngẫu nhiên câu hỏi (`rand`):**
  - Nếu số lượng câu hỏi trong đề lớn hơn số lượng câu hỏi học sinh phải làm (`question_count`), hệ thống **mặc định dùng thuật toán `rand` để lấy ngẫu nhiên đủ số lượng câu hỏi** cho từng lượt thi (`attempt`).
  - *(Ghi chú Bản chính)*: Không đi sâu chia đều ma trận độ khó/dạng câu phức tạp; dùng thuật toán `rand` để minh họa luồng nghiệp vụ mạng.
- **Khóa đề khi đang thi & Chấm lại (Regrade) sau thi:**
  - Khi phòng thi chuyển sang **“Đang thi” (`IN_PROGRESS`)**, đề thi bị khóa hoàn toàn.
  - Sau khi kết thúc thời gian thi, nếu đề có sai sót đáp án, giáo viên phụ trách cập nhật lại đáp án chuẩn $\rightarrow$ Hệ thống **tự động chấm lại điểm (auto-regrade)** cho toàn bộ học sinh đã làm đề thi đó.

---

### 2. Quản lý Phòng thi & Kíp thi

#### a. Tạo và cấu hình phòng thi
- **Thông tin phòng thi (`exam_rooms`):**
  - Mã phòng thi: Chuỗi **6 ký tự ngẫu nhiên `[a-zA-Z0-9]`** (duy nhất).
  - Tên phòng, tên môn, kỳ thi/học kỳ (`term_name`).
  - Chế độ (`mode`): **Thi thật (`REAL`)** hoặc **Luyện tập (`PRACTICE`)**.
  - Quyền hiển thị (`visibility`): **Công khai (`PUBLIC`)** hoặc **Riêng tư (`PRIVATE`)**.
- **Bộ lọc phòng thi trên màn hình Giáo viên:**
  - Hỗ trợ lọc theo: **Kỳ học**, **Của toàn trường**, **Của riêng bộ môn GV đó phụ trách**.

#### b. Cơ chế Thêm / Tham gia phòng thi
- Giáo viên có thể chủ động thêm học sinh từ danh sách quản lý (học sinh nhận thông báo khi được thêm).
- Hoặc giáo viên chiếu mã phòng 6 ký tự để học sinh tự nhập mã tham gia.
- **Phân biệt hiển thị:**
  - **Thi thật (`REAL`):** Học sinh **không thể tìm thấy trên danh sách chung**, bắt buộc phải có mã phòng 6 ký tự hoặc được thêm trước.
  - **Luyện tập (`PRACTICE`):** Nếu công khai (`PUBLIC`), học sinh thấy ngay và tự do xin gia nhập; nếu riêng tư theo lớp (`PRIVATE`), học sinh vào theo danh sách lớp hoặc khi giáo viên mở công khai.

---

### 3. Quy trình Thi & Giám sát Phòng thi (Thời Gian Thực Qua TCP Socket)

#### a. Trước giờ thi
- Học sinh vào phòng nhưng chưa thể bắt đầu làm bài trước thời điểm `scheduled_start` của Server.

#### b. Khi đang thi thật (`Thi thật - REAL`)
1. **Bắt đầu làm bài:** Đến giờ thi, học sinh gửi yêu cầu; Server kiểm tra session, bốc câu hỏi (`rand`), lưu snapshot câu hỏi vào `attempt_question` và gửi đề về client (không kèm đáp án).
2. **Thay đổi đáp án:** Học sinh chọn/đổi đáp án nhiều lần. Server lưu đáp án mới nhất và dùng đáp án cuối cùng để chấm.
3. **Quy tắc Nộp bài sớm (Bản chính I.2.c):**
   - Học sinh chỉ được phép bấm **Nộp bài sớm khi đã làm bài được ít nhất 2/3 thời gian** của bài thi.
   - Hết giờ làm bài, Server tự động khóa bài và chấm điểm theo các đáp án đã lưu gần nhất.
4. **Quy chế chống gian lận & Hủy bài vi phạm (Bản chính I.2.c):**
   - Học sinh không được chuyển tab/màn hình hoặc thoát ra ngoài.
   - Mỗi lần vi phạm tính 1 lỗi. **Đến lần thứ 3 vi phạm, Server tự động dừng bài thi, hủy toàn bộ kết quả (điểm = 0), và gửi thông báo vi phạm đến tài khoản Giáo viên phụ trách đề thi.**
5. **Chế độ Giám sát của Giáo viên (Bản chính I.2.c):**
   - Trong giờ thi, giáo viên vào mục *Quản lý phòng thi / Kíp thi* để theo dõi: số sinh viên đang làm bài, sinh viên đã nộp bài, sinh viên bị hủy bài do vi phạm.
   - Toàn bộ log lịch sử (vào thi, gửi đáp án, sự cố bất thường) được lưu trữ theo từng kíp thi để phòng ngừa phá hoại.

#### c. Chế độ Luyện tập (`PRACTICE`)
- Giao diện làm bài tương tự nhưng **không có lệnh cấm/hủy bài vi phạm**, không chặn nộp sớm 2/3 thời gian, cho phép làm lại nhiều lần; giáo viên không giám sát phòng luyện tập.

---

### 4. Chấm điểm, Bảo mật Đề thi & Thống kê

#### a. Đối với Học sinh
- Sau khi hoàn thành bài, học sinh xem **Điểm số đạt được** và **Thời gian làm bài**.
- **Bảo mật ngân hàng đề (Bản chính I.1.c):** **Mặc định hệ thống KHÔNG CHO HỌC SINH XEM LẠI CHI TIẾT ĐÚNG / SAI TỪNG CÂU HỎI**. Nếu có thắc mắc, học sinh liên hệ trực tiếp với giáo viên phụ trách.
- Học sinh xem lịch sử điểm và biểu đồ điểm của bản thân qua các lần thi.

#### b. Đối với Giáo viên
- Xem chi tiết bài làm và điểm số của từng học sinh.
- **Tính bất biến:** Tuyệt đối không ai có quyền sửa đáp án bài làm của học sinh trong Database.
- **Thống kê toàn bộ kết quả kíp thi (Bản chính I.1.c):**
  1. Phân bố điểm số toàn bộ học sinh (Phổ điểm, điểm trung bình, cao nhất, thấp nhất).
  2. **Thời gian nộp bài trung bình chia theo đơn vị phút.**
  3. **Số lượng (và tỷ lệ) trả lời đúng của từng câu hỏi trong đề thi.**
  - Hiển thị trực quan dưới dạng biểu đồ/đồ thị.

---

## PHẦN IV: BẢNG TỔNG HỢP MA TRẬN CHỨC NĂNG

| Vai trò | Tên chức năng | Đầu vào (Input) | Đầu ra (Output) / Hành vi |
|---|---|---|---|
| **Giáo viên** | **Đăng ký** | Họ tên, email `@hust.edu.vn`, mật khẩu, CCCD. | Gửi form đăng ký, tài khoản ở trạng thái `PENDING` chờ Admin duyệt. |
| | **Đăng nhập / Đăng xuất** | Email/Username, mật khẩu. | Đăng nhập khi đã được duyệt. Lần đầu đăng nhập kiểm tra hoàn thiện hồ sơ CCCD, bộ môn. |
| | **Quản lý phòng thi** | Danh sách phòng thi hiển thị trên màn hình. Lọc theo: kỳ học, toàn trường, bộ môn GV phụ trách. | Danh sách phòng thi tương ứng kèm trạng thái. |
| | **CRUD phòng thi** | Thông tin phòng, chọn công khai/riêng tư, môn học, kỳ thi. | Khởi tạo phòng thi, sinh mã phòng 6 ký tự `[a-zA-Z0-9]`. |
| | **CRUD câu hỏi** | Mã, dạng câu, nội dung, options, đáp án, độ khó. | Lưu vào ngân hàng câu hỏi. **Chỉ được xóa câu hỏi của chính mình tạo**, cấm xóa câu của GV khác. |
| | **CRUD đề thi** | Thông tin đề, câu hỏi. Đề Kíp 2 mặc định copy từ Kíp 1 (cho phép sửa/thêm/bớt). | 1 phòng có nhiều đề (theo kíp), 1 đề có nhiều câu hỏi. Khóa đề khi đang thi; sửa đáp án sau thi $\rightarrow$ auto-regrade. |
| | **Quản lý phòng đang thi** | Vào mục Quản lý phòng/kíp thi khi đang trong giờ thi. | Danh sách thí sinh đang làm, đã nộp, bị hủy bài do vi phạm; log lịch sử thao tác của thí sinh trong kíp thi. |
| | **Thống kê bài làm** | Chọn phòng/kíp thi cần xem. | Phổ điểm, thời gian nộp trung bình (phút), số câu trả lời đúng từng câu hỏi, hiển thị biểu đồ. |
| **Học sinh** | **Đăng ký** | Họ tên, email `...YYXXXXX@sis.hust.edu.vn`, mật khẩu. | Gửi form đăng ký, kiểm tra regex email HUST $\rightarrow$ Lưu trạng thái `PENDING` chờ Admin duyệt. |
| | **Đăng nhập / Đăng xuất** | Email/Username, mật khẩu. | Đăng nhập khi đã được duyệt $\rightarrow$ Cấp Session Token, chuyển vào Dashboard. |
| | **Tham gia phòng thi** | Mã phòng 6 ký tự, mật khẩu (hoặc được mời). | Ghi nhận tham gia phòng thi. Phòng thi thật bị ẩn khỏi danh sách chung. |
| | **Thi thật** | Bắt đầu khi đến giờ làm bài. | Làm bài, đổi đáp án; **chỉ nộp bài sớm khi được 2/3 thời gian**; **chuyển màn hình quá 3 lần tự động dừng và hủy bài thi**; ẩn đáp án chi tiết khi nộp xong. |
| | **Luyện tập** | Chọn bài luyện tập công khai hoặc tự tạo bài. | Làm bài tự do, **không tính lỗi vi phạm chuyển màn hình**, không chặn nộp sớm, được làm lại nhiều lần; GV không giám sát phòng này. |
| | **Thống kê bài làm** | Xem lịch sử cá nhân. | Bảng điểm của bản thân, thời gian làm bài, biểu đồ lịch sử điểm. |
| **Admin** | **Duyệt đăng ký** | Danh sách yêu cầu chờ duyệt (`PENDING`). | Bấm **[Duyệt]** kích hoạt tài khoản (`ACTIVE`) hoặc **[Từ chối]**. |
| | **Quản lý tài khoản** | Xem danh sách, tìm kiếm, lọc role/trạng thái. | Thiết lập role; khóa tài khoản (thu hồi ngay mọi session đang chạy); mở khóa tài khoản. |
| | **Quản lý log hoạt động** | Bộ lọc thời gian, actor, action. | Danh sách log hoạt động toàn hệ thống (`activity_logs`). |

---

## PHẦN V: YÊU CẦU KỸ THUẬT MẠNG, GIAO THỨC & CÁC TRƯỜNG HỢP BIÊN (TỪ BẢN PHỤ)

### 1. Xử lý truyền dòng (Stream Framing) trên TCP Socket
- Giao thức byte-stream không tự giữ ranh giới message. Mọi gói tin JSON trao đổi qua TCP bắt buộc kết thúc bằng ký tự xuống dòng (`\n`).
- Server C duy trì bộ đệm riêng (buffer) theo từng socket client để tích lũy byte cho đến khi đủ dòng `\n` mới tách chuỗi JSON để xử lý.

### 2. Vào/Ra Socket trên Server C (I/O Multiplexing)
- Sử dụng POSIX Socket API (`socket`, `bind`, `listen`, `accept`).
- Sử dụng `select()` đơn luồng để quản lý đồng thời socket lắng nghe và các kết nối client.
- Gửi dữ liệu qua hàm `send_all()` đảm bảo gửi đủ 100% byte, không bị partial send.

### 3. Xử lý các trường hợp biên (Edge Cases - Bản phụ mục 6)
1. **Đóng Client hoặc mất mạng giữa chừng:** Server không tự coi là Submit, giữ `Attempt` cho tới hết giờ; cho phép reconnect và tiếp tục bài thi.
2. **Gửi đáp án sau khi hết giờ:** Server từ chối ngay lập tức, không phụ thuộc đồng hồ Client.
3. **Submit 2 lần:** Server áp dụng idempotency, chỉ tính lần submit đầu tiên.
4. **Một tài khoản đăng nhập trên 2 thiết bị:** Áp dụng chính sách 1 session hoạt động; login mới sẽ vô hiệu hóa session cũ.
5. **Sửa/xóa câu hỏi khi đang thi:** Không làm thay đổi nội dung thí sinh đang làm bài (dùng snapshot trong `attempt_question`).

---

## PHẦN VI: BẢNG THANG ĐIỂM CHẤM DỰ ÁN (RUBRIC TỪ BẢN PHỤ)

| STT | Yêu cầu chức năng / Kỹ thuật | Điểm chuẩn | Hiện thực tương ứng trong dự án |
|:---:|---|:---:|---|
| 1 | **Xử lý truyền dòng** | **1.0** | Tách thông điệp JSON qua ký tự `\n`, đệm dữ liệu ghép dòng trên TCP Socket C. |
| 2 | **Cài đặt cơ chế vào/ra socket trên Server** | **2.0** | Server C quản lý đa kết nối bằng I/O Multiplexing (`select()`), gửi đủ byte qua `send_all()`. |
| 3 | **Đăng ký và quản lý tài khoản** | **2.0** | Tự đăng ký bằng Email trường HUST (regex kiểm tra khóa/MSSV), Admin duyệt phê duyệt tài khoản, băm mật khẩu BCrypt. |
| 4 | **Đăng nhập và quản lý phiên (Session)** | **2.0** | Cấp Session Token, xác thực token ở mọi request, hủy phiên khi Logout / Khóa TK / Single-session. |
| 5 | **Kiểm soát quyền truy cập** | **1.0** | Phân quyền 3 role `ADMIN`, `TEACHER`, `STUDENT` tại Server; kiểm tra quyền sở hữu câu hỏi, quyền sửa đề. |
| 6 | **Phân loại câu hỏi theo độ khó, chủ đề** | **1.0 – 3.0** | 3 dạng câu hỏi, 4 mức độ khó (Nhận biết $\rightarrow$ Vận dụng cao), gắn với môn học, bộ lọc & sắp xếp chuẩn. |
| 7 | **Tạo phòng thi** | **2.0** | Mã phòng ngẫu nhiên 6 ký tự `[a-zA-Z0-9]`, cấu hình đề thi, thời gian, Real/Practice, Public/Private. |
| 8 | **Xem danh sách phòng thi** | **1.0** | Lọc phòng theo quyền, kỳ học, toàn trường, bộ môn; ẩn phòng thi thật với học sinh chưa vào. |
| 9 | **Tham gia vào phòng thi** | **2.0** | Kiểm tra điều kiện, thêm học sinh theo danh sách hoặc nhập mã phòng 6 ký tự. |
| 10 | **Bắt đầu bài thi** | **1.0** | Kiểm tra giờ Server, khởi tạo Attempt, bốc ngẫu nhiên câu hỏi (`rand`), gửi đề về client. |
| 11 | **Thay đổi phương án trả lời trước đó** | **1.0** | Nhận bản tin đổi đáp án, lưu đáp án mới nhất vào DB thời gian thực. |
| 12 | **Nộp bài và chấm điểm** | **2.0** | Kiểm tra điều kiện 2/3 thời gian (thi thật), tự động khóa và chấm khi hết giờ, đối chiếu đáp án lưu kết quả. |
| 13 | **Xem kết quả thi của các phòng thi** | **1.0** | Ẩn chi tiết đúng/sai với học sinh; Giáo viên xem đầy đủ điểm số của các thí sinh trong phòng. |
| 14 | **Tham gia chế độ luyện tập** | **1.0** | Làm bài luyện tập không phạt vi phạm chuyển tab, không chặn nộp sớm, được làm lại nhiều lần. |
| 15 | **Ghi log hoạt động** | **1.0** | Ghi log hệ thống `activity_logs` và log sự kiện vi phạm / thao tác trong ca thi `special_event`. |
| 16 | **Lưu trữ thông tin bài thi + đồ thị** | **2.0** | Lưu lịch sử thi; vẽ đồ thị phân bố điểm số, thời gian nộp bài trung bình (phút), tỷ lệ đúng từng câu. |
| 17 | **Giao diện đồ họa (GUI)** | **3.0** | Giao diện React rõ ràng cho Admin / Teacher / Student, màn hình làm bài thi tập trung, đồng hồ đếm ngược. |
| 18 | **Các chức năng nâng cao [NÂNG CAO]** | **1.0 – 10.0** | Reconnect khôi phục bài thi, Leaderboard, Question snapshot, auto-regrade, v.v. |

---

## PHẦN VII: DANH MỤC CÁC CHỨC NĂNG NÂNG CAO [NÂNG CAO] (TỪ BẢN PHỤ MỤC 7)

*(Nhóm ưu tiên hoàn thiện ổn định 100% các chức năng tính điểm trong Rubric trước khi mở rộng các tính năng này)*

1. **Tự động sinh nhiều phiên bản đề:** Dùng chung ngân hàng câu hỏi nhưng xáo trộn ngẫu nhiên thứ tự câu hỏi và phương án trả lời.
2. **Tự động lưu và khôi phục bài thi (Autosave & Reconnect):** Lưu đáp án liên tục lên Server; Client rớt mạng vào lại tiếp tục làm bài.
3. **Giới hạn số lần làm bài:** Cấu hình số lần tối đa được làm một bài thi hoặc bài luyện tập.
4. **Leaderboard (Bảng xếp hạng):** Hiển thị bảng xếp hạng điểm và thời gian nộp bài sau khi kết thúc phòng thi.
5. **Phân tích kết quả theo chủ đề và độ khó:** Thống kê chi tiết tỷ lệ % đúng theo từng Topic và Difficulty.
6. **Quản lý phiên bản câu hỏi (Question Versioning):** Sửa câu hỏi sinh version mới, bảo toàn bài thi cũ.
7. **Mật khẩu phòng thi & Mã tham gia:** Bổ sung mật khẩu bảo vệ phòng thi ngoài mã phòng 6 ký tự.
8. **Force Submit & Quản lý sự cố:** Giáo viên hoặc Admin có nút cưỡng chế kết thúc ca thi khi có sự cố.
9. **Phát hiện hoạt động bất thường qua log:** Cảnh báo khi tài khoản có hành vi gửi request bất thường.

---

## PHẦN VIII: ÁNH XẠ CƠ SỞ DỮ LIỆU HIỆN TẠI (POSTGRESQL FLYWAY `V1` + `V2`)

1. **`users`**: Tài khoản người dùng (`id`, `username`, `fullname`, `password_hash`, `role`, `is_locked`, `created_at`, `updated_at`). *(Bổ sung: `email`, `phone`, `cccd`, `status`: `PENDING`/`ACTIVE` phục vụ phê duyệt)*.
2. **`teachers`**: Hồ sơ giáo viên (`teacherid` FK $\rightarrow$ `users.id`, `major`, `department`).
3. **`students`**: Hồ sơ học sinh (`studentid` FK $\rightarrow$ `users.id`, `major`, `year_of_study`).
4. **`courses`**: Môn học / Học phần (`id`, `code`, `name`).
5. **`teacher_courses`**: Phân công môn học cho giáo viên (`teacher_id`, `course_id`).
6. **`questions`**: Ngân hàng câu hỏi (`id`, `questiontype`: `MULTIPLE_CHOICE`/`TRUE_FALSE`/`SHORT_ANSWER`, `content`, `difficulty`: 1..4, `belong_to_course`, `created_by_teacher`, `created_at`, `updated_at`).
7. **`question_options`**: Các lựa chọn đáp án trắc nghiệm (`id`, `question_id`, `content`, `is_correct`).
8. **`question_short_answers`**: Đáp án chuẩn câu hỏi trả lời ngắn (`id`, `question_id`, `answer_text`).
9. **`exam_rooms`**: Phòng thi (`id`, `room_code` CHAR(6) UNIQUE, `name`, `term_name`, `mode`: `REAL`/`PRACTICE`, `visibility`: `PRIVATE`/`PUBLIC`, `belong_to_course`, `created_at`).
10. **`teacher_manage_rooms`**: Giáo viên phụ trách quản lý phòng thi (`teacher_id`, `room_id`).
11. **`user_join_rooms`**: Danh sách học sinh tham gia phòng thi (`user_id`, `room_id`).
12. **`exams`**: Đề thi (`id`, `status`: 0-Draft/1-Published/2-Archived, `title`, `created_by`, `duration_minutes`, `question_count`, `created_at`, `updated_at`).
13. **`exam_questions`**: Danh sách câu hỏi trong đề thi (`exam_id`, `question_id`).
14. **`sessions_in_rooms`**: Ca thi / Kíp thi trong phòng (`id`, `session_name`, `start_time`, `end_time`, `status`: 0-Scheduled/1-Active/2-Completed, `belong_to_room`, `have_exam`, `created_at`, `updated_at`).
15. **`attempts`**: Lượt làm bài của học sinh (`id`, `user_work`, `belong_to_session`, `start_at`, `end_at`, `score`, `status`: 0-In Progress/1-Completed/2-Abandoned, `violation_count`).
16. **`attempt_question`**: Snapshot các câu hỏi bốc cho lượt thi (`attempt_id`, `question_id`).
17. **`answers`** & **`answer_options`**: Câu trả lời của học sinh cho từng câu trong lượt thi.
18. **`special_event`**: Ghi vết sự kiện vi phạm chuyển màn hình / mất focus của học sinh trong ca thi.
19. **`activity_logs`**: Log hoạt động hệ thống của Admin, Giáo viên, Học sinh.
