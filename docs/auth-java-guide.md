# Đăng nhập, quản lý phiên và phân quyền Spring Boot

## 1. Phạm vi

Bản này mở rộng module `auth/controller`, `auth/service`, `auth/entity` và JPA
repositories vừa merge từ GitHub, không tạo module đăng nhập thứ hai. Luồng đăng
ký email HUST -> PENDING -> admin duyệt ACTIVE/REJECTED được giữ lại.

Đã hoàn thiện 7 phần:

1. Tách 4 repository top-level, sửa lỗi Spring không quét interface lồng.
2. Hoàn thiện login bằng username/email/MSSV, kiểm tra trạng thái và mật khẩu.
3. Quản lý phiên: hết hạn, logout, một phiên hoạt động kể cả login đồng thời.
4. Spring Security filter xác thực token và tạo principal dùng chung.
5. Role ADMIN/TEACHER/STUDENT bảo vệ route và service.
6. PermissionService kiểm tra chủ câu hỏi/đề, quản lý phòng, chủ lượt thi.
7. Xác thực/quyền ở WebSocket và API nội bộ; C chuyển thông điệp sang Java thật.

Chưa làm thay nhóm thi: lưu đáp án, chấm/nộp bài, deadline, idempotency và CRUD đề.
Frontend login vẫn placeholder. Không có phân quyền tự động cho handler tương lai:
phải gọi PermissionService và kiểm tra nghiệp vụ trong transaction của handler đó.

Thay đổi vào code của nhóm được liệt kê tại [auth-change-report.md](auth-change-report.md).
Bài giải thích từ căn bản: [auth-java-walkthrough.md](auth-java-walkthrough.md).

## 2. Build và test nhanh

Cần JDK 21, Maven. Trên macOS:

```bash
brew install openjdk@21 maven
export JAVA_HOME="$(brew --prefix openjdk@21)/libexec/openjdk.jdk/Contents/Home"
export PATH="$JAVA_HOME/bin:$PATH"
mvn -f backend/spring-app/pom.xml test
```

Test mặc định dùng H2 RAM riêng, có kiểm tra Spring Context/JPA thật nên không
chỉ dựa vào mock repository. Không cần DB hiện tại. Test profile không dùng Flyway;
bộ test PostgreSQL thật phía dưới kiểm tra các migration V1..V5.

Để kiểm tra đủ PostgreSQL + C + WebSocket/HTTP thật (cần CMake, json-c, libcurl,
PostgreSQL initdb/pg_ctl/psql, rg trong PATH):

```bash
./scripts/test-auth-java-local.sh
```

Script tự tìm Maven trong PATH/cache wrapper, ưu tiên JDK 21 Homebrew nếu chưa
đặt JAVA_HOME. PostgreSQL tạm dùng port 19432, Java 18080, C 19091. Script tự dọn,
không dùng DB/volume project. Không chạy bằng root. Có thể đổi port:

```bash
AUTH_TEST_DB_PORT=19433 AUTH_TEST_HTTP_PORT=18081 AUTH_TEST_TCP_PORT=19092 ./scripts/test-auth-java-local.sh
```

Test gồm: đăng ký/duyệt/từ chối, login bằng các định danh, hash-only token trong DB,
lock/unlock, role/ownership, hai login đồng thời trên PostgreSQL chỉ còn một phiên,
WebSocket -> C TCP -> Java internal, expiry, restart và chuyển phiên cũ qua V5.

## 3. Database demo riêng cho test thủ công

Chạy từ root project; lệnh dùng user/password/port Docker mặc định trong .env.example.
Nếu đã đổi các giá trị này thì thay tương ứng, không xóa volume hay DB đang có.

```bash
docker compose up -d postgres
docker compose exec -T postgres pg_isready -U soictest_app -d soictest
```

Chờ accepting connections. Tạo database riêng một lần (đã có thì bỏ qua):

```bash
docker compose exec -T postgres createdb -U soictest_app soictest_auth_demo
```

Terminal 1:

```bash
export DB_HOST=127.0.0.1 DB_PORT=5432 DB_NAME=soictest_auth_demo
export DB_USER=soictest_app DB_PASSWORD=change_me_local_only
export AUTH_SESSION_TTL_SECONDS=86400
export NETWORK_SERVICE_TOKEN=local-auth-demo-service-token
mvn -f backend/spring-app/pom.xml spring-boot:run
```

Spring/Flyway tự nạp V1..V5 trên DB rỗng. V1..V4 giữ nguyên, V5 đổi token gốc
sang SHA-256 và bỏ cột secret gốc. Các token cũ do hệ thống cấp còn hạn vẫn dùng được.
Không tự chạy lại V1 lên DB đã có bảng. Nếu DB từng áp dụng migration V3 của bản
code cũ trong stash, dùng database demo mới để tránh xung đột checksum; không repair/xóa DB thật.

Terminal 2, chỉ trên DB demo đã được Spring khởi tạo:

```bash
docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U soictest_app -d soictest_auth_demo < database/seeds/auth_demo_passwords.sql
```

Fixture này đặt mật khẩu admin/teacher1/student1/student2 thành **DemoPass123!**,
không đổi role/status/khóa. Không tự chạy fixture khi build. Không dùng trên DB thật.

## 4. Test từng bước bằng curl

### Chưa login

```bash
curl -i http://localhost:8080/api/v1/auth/me
```

Kỳ vọng 401.

### Login đúng/sai

```bash
curl -i -X POST http://localhost:8080/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"usernameOrEmail":"student1","password":"wrong"}'

curl -i -X POST http://localhost:8080/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"usernameOrEmail":"student1","password":"DemoPass123!"}'
```

Lần đầu 401; lần sau 200 với token, user và expiresAt. Field bắt buộc là
`usernameOrEmail` (không đổi thành username). Sinh viên seed student1 còn có thể
login bằng MSSV `20210001` từ V4; email chỉ dùng khi user đã có email.

Copy token vào biến shell (không công bố token thật):

```bash
TOKEN='thay-bang-token-vua-nhan'
curl -i http://localhost:8080/api/v1/auth/me -H "Authorization: Bearer $TOKEN"
```

### Role và quyền theo dữ liệu

```bash
curl -i http://localhost:8080/api/v1/admin/users -H "Authorization: Bearer $TOKEN"
curl -i http://localhost:8080/api/v1/attempts/1/result -H "Authorization: Bearer $TOKEN"
```

Student1: 403 rồi 200 (bài seed số 1 thuộc student1). Login student2 rồi dùng token
đó xem bài 1: 404. Login teacher1: xem bài 1 được 200 do quản lý phòng; admin/users
vẫn 403. ADMIN xem danh sách user được 200. Không trả password_hash, kết quả thi
không trả đáp án đúng/sai. Đây là endpoint đọc nhỏ để demo quyền, không viết thêm chấm điểm.

### Chính sách một phiên

Login student1 lần nữa ở terminal khác, lấy token mới. Token cũ gọi me -> 401,
token mới -> 200. Điều này vẫn đúng khi hai login đến đồng thời (đã có test).

### Logout

```bash
curl -i -X POST http://localhost:8080/api/v1/auth/logout -H "Authorization: Bearer $TOKEN"
curl -i http://localhost:8080/api/v1/auth/me -H "Authorization: Bearer $TOKEN"
```

Kỳ vọng 200 `status=logged_out`, sau đó 401. Logout bằng token đã thu hồi -> 401
vì filter chặn trước controller. Mất kết nối không phải logout.

### Đăng ký mới, chờ duyệt

```bash
curl -i -X POST http://localhost:8080/api/v1/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"fullname":"Sinh viên demo","email":"demo245678@sis.hust.edu.vn","role":"STUDENT","password":"DemoPass123!"}'
```

Kỳ vọng 201, username/studentCode=20245678, status=PENDING. Login lúc này -> 403.
Login admin, copy token vào ADMIN_TOKEN, lấy id tài khoản mới từ response đăng ký:

```bash
ADMIN_TOKEN='token-admin'
NEW_USER_ID=5 # thay bằng id THỰC TẾ vừa đăng ký
curl -i http://localhost:8080/api/v1/admin/registrations/pending -H "Authorization: Bearer $ADMIN_TOKEN"
curl -i -X POST "http://localhost:8080/api/v1/admin/registrations/$NEW_USER_ID/approve" -H "Authorization: Bearer $ADMIN_TOKEN"
```

Sau duyệt login bằng `20245678` hoặc email được 200. `/reject` đặt REJECTED và
thu hồi phiên (nếu đã có). Kiểm tra regex email không đồng nghĩa xác minh quyền
sở hữu hộp thư: admin duyệt là bước kiểm soát hiện có.

### Khóa/mở khóa và hồ sơ giáo viên

```bash
curl -i -X PATCH http://localhost:8080/api/v1/admin/users/3/lock \
  -H "Authorization: Bearer $ADMIN_TOKEN" -H 'Content-Type: application/json' -d '{"locked":true}'
```

Token user 3 bị thu hồi; login lại khi khóa -> 403. Đổi `false` để mở khóa;
token đã thu hồi không tự sống lại. Giáo viên cập nhật chính hồ sơ của mình qua
PUT `/api/v1/auth/first-login`, không được đổi role/id qua body. Các field hiện có:
fullname, cccd, major, department. Cơ chế bắt buộc hồ sơ đầy đủ trước chức năng cụ
thể cần phối hợp với nhóm nghiệp vụ, không thêm một cờ first-login chưa được chốt.

### Hết hạn và restart

Dừng Java, chạy lại với `AUTH_SESSION_TTL_SECONDS=10`. Login lấy token MỚI, chờ
hơn 10 giây, me -> 401. TTL mới không sửa hạn của phiên đã cấp. Mặc định 86400 giây.
Restart trong lúc token còn hạn vẫn me được vì phiên ở PostgreSQL.

## 5. Test C/Gateway

Để tự chạy C với cùng service token và Java local:

```bash
export NETWORK_SERVICE_TOKEN=local-auth-demo-service-token
export BACKEND_INTERNAL_BASE_URL=http://127.0.0.1:8080/internal/network
cmake -S network-c -B network-c/build
cmake --build network-c/build
./network-c/build/soictest-network-server 9090
```

Terminal khác:

```bash
nc 127.0.0.1 9090
```

Nhập JSON một dòng, thay TOKEN:

```json
{"version":1,"requestId":"c1","type":"AUTH","token":"TOKEN"}
```

Kỳ vọng AUTH_SUCCESS. Với ANSWER_UPDATE cần payload.attemptId; START_ATTEMPT cần
payload.sessionId. Sai role/chủ bài/thành viên phòng -> ERROR. Đúng quyền vẫn
NOT_IMPLEMENTED vì nhóm thi chưa viết handler lưu/chấm/nộp. C không tự kiểm password
hoặc truy cập PostgreSQL; vẫn dùng select/ghép dòng của nhóm.

Browser WebSocket gửi AUTH trước heartbeat/yêu cầu thi. Gateway dùng AuthService
xác minh mỗi message; token hết hạn/thu hồi -> AUTH_REJECTED. C gọi internal API
phải gửi service token và user token độc lập. FRONTEND_ORIGIN mặc định localhost:5173.
Test tự động kiểm tra cả tuyến WebSocket -> C -> Java, không chỉ giả lập.

## 6. Giới hạn và hợp đồng tích hợp

- Phiên hiện tại do JPA/user_sessions quản lý, không tạo thêm auth_sessions.
- Principal không chứa password hash/CCCD; DTO profile vẫn dùng cho self/admin.
- Route mới phải khai báo trong SecurityConfig; quyền theo dữ liệu phải được gọi
  trong service. Chỉ role không thay quyền sở hữu, deadline hay trạng thái bài thi.
- Khi khóa, login và admin cùng khóa user để tuần tự hóa thay đổi phiên. Logout
  không hủy ngược request đã chạy trước đó; request tiếp theo bị từ chối.
- Limiter là 20 login/30 giây toàn tiến trình, không phân loại IP/tài khoản, restart reset.
- Phiên revoked/expired chưa có job tự dọn, nhưng xác thực vẫn từ chối đúng.
- C vẫn blocking cho send và gọi HTTP nội bộ trong select đơn luồng, chưa có worker pool.
- TCP/WSS/TLS khi triển khai thật cần cấu hình; demo local chưa có TLS cho TCP Java-C.
