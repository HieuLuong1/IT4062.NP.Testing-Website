# SOICTest — Khung dự án thi trắc nghiệm trực tuyến

Đây là **khung ban đầu để cả nhóm phát triển**, chưa phải ứng dụng hoàn chỉnh. Những chỗ ghi `TODO` là phần cần bổ sung.

## 1. Dự án gồm những phần nào?

SOICTest có ba vai trò: **Admin**, **Teacher** và **Student**. Hệ thống quản lý tài khoản, câu hỏi, đề thi, phòng/kíp thi, bài làm, kết quả và thống kê.

Dự án chia thành các phần vì mỗi phần có một nhiệm vụ riêng:

| Phần | Công nghệ | Nhiệm vụ chính |
|---|---|---|
| `frontend/` | React + JavaScript | Hiển thị giao diện và nhận thao tác người dùng |
| `backend/spring-app/` | Java + Spring Boot | Xử lý nghiệp vụ, REST API và dữ liệu |
| `network-c/` | C + TCP socket | Trọng tâm môn IT4062: nhận nhiều kết nối TCP, đọc/ghi dữ liệu và xử lý giao thức riêng |
| PostgreSQL | Cơ sở dữ liệu | Lưu dữ liệu lâu dài |
| `docs/` | Markdown | Thống nhất cách các phần giao tiếp và quy tắc cần làm |

**Điểm quan trọng:** trình duyệt không thể mở TCP socket tùy ý. Vì vậy React kết nối đến Spring Boot bằng WebSocket; Spring Boot làm **cầu nối** và mở một kết nối TCP đến C cho mỗi phiên WebSocket. C vẫn là TCP server được viết bằng C, dùng socket API của hệ điều hành. Spring Boot xử lý nghiệp vụ và truy cập cơ sở dữ liệu; C tập trung vào kết nối, giao thức và luồng thông điệp thi.

## 2. Luồng dữ liệu dễ hình dung

### Chức năng thông thường

`React → REST API của Spring Boot → Service → Repository → PostgreSQL`

Ví dụ: giáo viên tạo câu hỏi. React gửi dữ liệu; Spring Boot kiểm tra quyền và dữ liệu; Repository lưu vào PostgreSQL; kết quả được trả về giao diện.

### Khi đang thi

`React → WebSocket → Spring Boot Gateway → TCP → C Server`

Phản hồi đi theo chiều ngược lại. Gateway chỉ chuyển thông điệp giữa WebSocket và TCP. C nhận và phân tích thông điệp bằng giao thức đã thống nhất. Khi cần kiểm tra quy tắc nghiệp vụ hoặc lưu kết quả, C gọi API nội bộ của Spring Boot; Spring Boot mới là nơi quyết định nghiệp vụ và ghi database.

TCP là luồng byte, không tự giữ ranh giới từng thông điệp. Vì vậy giao thức giữa Java và C dùng **mỗi thông điệp JSON kết thúc bằng ký tự xuống dòng (`\n`)**. C phải ghép dữ liệu nhận được thành từng dòng; không được giả định một lần `recv()` tương ứng đúng một thông điệp.

## 3. Cấu trúc thư mục

```text
SOICTest_v2/
├── README.md                 # Bắt đầu từ đây: dự án và cách chạy
├── docker-compose.yml        # Chạy PostgreSQL bằng Docker
├── .env.example              # Mẫu cấu hình local
├── frontend/                 # Giao diện React
├── backend/spring-app/       # Spring Boot: REST, WebSocket Gateway, nghiệp vụ
├── network-c/                # C TCP server: socket và giao thức mạng
├── database/                 # SQL tham khảo, dữ liệu demo, truy vấn mẫu
├── docs/                     # Kiến trúc, giao thức, API, quy tắc nghiệp vụ
├── tests/                    # Kiểm thử, gồm kiểm thử nhiều client
└── scripts/                  # Script hỗ trợ phát triển
```

### `frontend/`

- `src/app/`: ghép các trang thành ứng dụng.
- `src/pages/`: các trang lớn như đăng nhập, phòng thi, làm bài và thống kê.
- `src/features/`: thành phần theo chức năng, ví dụ ngân hàng câu hỏi hoặc phòng thi.
- `src/shared/api/`: hàm dùng chung để gọi REST API.
- `src/shared/realtime/`: mở WebSocket đến Spring Boot Gateway và tạo thông điệp theo giao thức.

Tách trang và chức năng giúp mã giao diện không dồn vào một file. Frontend chỉ hiển thị và gửi yêu cầu; không tự quyết định quyền, điểm hay thời gian thi hợp lệ.

### `backend/spring-app/`

- `controller/` trong từng chức năng: nhận HTTP request và trả response.
- `service/`: xử lý quy tắc nghiệp vụ, ví dụ có được bắt đầu thi hay sửa đề không.
- `repository/`: đọc/ghi dữ liệu thông qua JPA/SQL.
- `entity/`: mô tả dữ liệu lưu trong database.
- `dto/`: cấu trúc dữ liệu nhận từ hoặc trả về API.
- `security/`: xác thực người dùng và kiểm tra quyền.
- `networkgateway/`: nhận WebSocket từ trình duyệt, tạo kết nối TCP tới C và chuyển thông điệp hai chiều.
- `networkinternal/`: API nội bộ để C yêu cầu Spring Boot xử lý nghiệp vụ. API này cần được bảo vệ trước khi dùng thật.

Gateway và nghiệp vụ nằm trong cùng ứng dụng Spring Boot để nhóm không phải vận hành hai chương trình Java riêng. Dù vậy, chúng nằm ở package khác nhau vì nhiệm vụ khác nhau.

### `network-c/`

- `include/soictest/*.h`: khai báo hàm và cấu trúc để các file C dùng chung.
- `src/main.c`: điểm bắt đầu chương trình.
- `src/server/`: tạo TCP socket, mở cổng, chấp nhận kết nối và quản lý vòng đời server.
- `src/connection/`: xử lý từng kết nối TCP và dữ liệu đến/đi.
- `src/protocol/`: phân tích, kiểm tra và tạo thông điệp JSON.
- `src/handlers/`: chọn cách xử lý theo loại thông điệp, như `HEARTBEAT` hoặc `ANSWER_UPDATE`.
- `src/backend_client/`: gọi API nội bộ của Spring Boot khi cần nghiệp vụ hoặc lưu dữ liệu.
- `src/utils/`: đọc cấu hình và tiện ích chung.
- `tests/`: kiểm thử giao thức và nhiều kết nối.

Tách các phần này để mã socket không lẫn với mã phân tích JSON hay xử lý từng loại thông điệp. **C không tự ghi vào PostgreSQL và không phải nơi duy nhất quyết định điểm/quyền**; điều đó tránh việc Java và C thực hiện cùng một quy tắc theo hai cách khác nhau.

### `database/`, `docs/`, `tests/`, `scripts/`

- `database/`: truy vấn mẫu, dữ liệu demo và ghi chú database. Migration chính được đặt trong `backend/spring-app/src/main/resources/db/migration/` để Flyway áp dụng theo thứ tự.
- `docs/`: tài liệu chung để thành viên viết Java, C và React hiểu cùng một giao thức/API.
- `tests/`: kiểm thử các phần và thử nhiều client kết nối cùng lúc.
- `scripts/`: lệnh tự động hóa các việc lặp lại khi phát triển.

## 4. Cách chạy bản khung trên máy local

Cần Git, Docker Compose, JDK 21, Maven, Node.js LTS/npm, C compiler, CMake, `libcurl` và `json-c` development packages.

1. Tạo file cấu hình local:

   ```bash
   cp .env.example .env
   ```

2. Chạy PostgreSQL:

   ```bash
   docker compose up -d postgres
   ```

3. Từ thư mục gốc dự án, chạy Spring Boot (REST API và WebSocket Gateway). Mỗi terminal cần nạp cấu hình từ `.env`:

   ```bash
   set -a; source .env; set +a
   cd backend/spring-app
   mvn spring-boot:run
   ```

4. Ở terminal khác (cũng bắt đầu từ thư mục gốc dự án), nạp cấu hình rồi chạy C TCP server:

   ```bash
   set -a; source .env; set +a
   cd network-c
   cmake -S . -B build
   cmake --build build
   ./build/soictest-network-server
   ```

5. Ở terminal khác, chạy giao diện:

   ```bash
   cd frontend
   cp .env.example .env.local  # chỉ cần làm lần đầu
   npm install
   npm run dev
   ```

Các phần hiện là **scaffold**: cấu trúc và một số điểm nối đã được chuẩn bị, nhưng chức năng thi, xác thực, xử lý thông điệp và bảo mật chưa hoàn thiện. Chưa dùng với dữ liệu thật hoặc triển khai công khai.

## 5. Trước khi chia việc

1. Cả nhóm đọc `docs/architecture.md` để thống nhất vai trò từng phần.
2. Đọc `docs/protocol.md` trước khi sửa thông điệp giữa Java và C.
3. Đọc `docs/api-contract.md` trước khi thêm REST API.
4. Thống nhất thay đổi database bằng migration mới; không sửa migration cũ đã được áp dụng.
5. Mỗi thành viên chỉ nên sửa hợp đồng chung khi đã trao đổi với người phụ trách phần liên quan.

## Đăng nhập và phân quyền Spring Boot

Module mới giữ luồng đăng ký HUST/PENDING/admin duyệt, bổ sung Spring Security,
phiên hash token và khóa chống login đồng thời. Hướng dẫn/test terminal:
[auth-java-guide.md](docs/auth-java-guide.md). Những file nhóm đã sửa:
[auth-change-report.md](docs/auth-change-report.md).
