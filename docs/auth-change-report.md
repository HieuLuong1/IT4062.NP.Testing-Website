# Đối chiếu thay đổi với code nhóm tại commit 2fb035d

Không apply/pop nguyên stash. Stash `auth-java-local-before-pull-2026-10-27` vẫn
được giữ. Một số helper/ý tưởng test và bridge của bản local được chọn lọc, chỉnh
lại để dùng AuthService JPA/DTO/schema của nhóm. Không tạo auth service hay bảng
phiên thứ hai.

## 1. File của nhóm đã sửa

| File | Thay đổi cụ thể và lý do |
|---|---|
| `auth/repository/AuthRepositories.java` | Thay file chứa nested interfaces bằng 4 repository top-level để Spring quét được. Không bỏ chức năng truy vấn hồ sơ. |
| `auth/service/AuthService.java` | Giữ đăng ký regex/HUST, PENDING, duyệt/từ chối, BCrypt, hồ sơ. Sửa import; login lấy ID rồi khóa user để serial hóa login/lock; từ chối định danh mơ hồ; hash token; Clock/TTL; limiter; password 72 byte; expiry đúng ranh giới; thêm method security admin/teacher; lấy profile theo principal; reject thu hồi phiên; chuẩn hóa token. |
| `auth/controller/AuthController.java` | Giữ nguyên các URL, request usernameOrEmail và response logout. Bỏ requireAdmin lặp từng endpoint vì SecurityConfig + method security bảo vệ chung. Me/first-login lấy principal server, không tự khai userId. |
| `auth/dto/AuthDtos.java` | Giữ DTO và tên trường của nhóm; giới hạn kích thước theo cột/BCrypt, che password/token trong toString; thêm expiresAt vào LoginResponse. |
| `auth/entity/User.java` | Thêm JsonIgnore trên getter passwordHash để tránh serialize hash nếu entity vô tình trả ra. Không sửa schema user. |
| `auth/entity/UserSession.java` | sessionToken đổi thành tokenHash ánh xạ cột V5, giữ id/userId/createdAt/expiresAt/revoked. |
| `networkgateway/ExamWebSocketHandler.java` | Tạo bridge chưa mở TCP; AUTH kiểm tra Java trước. Mọi message xác minh token lại; token hợp lệ mới chuyển C. Khóa gửi WS, dọn socket khi connect lỗi/EOF; không log token. |
| `networkgateway/ExamWebSocketConfig.java` | Origin frontend từ cấu hình, thay wildcard. |
| `networkinternal/NetworkInternalController.java` | Kiểm tra service token và user token độc lập; AUTH trả thông tin user; message thi kiểm tra student và chủ bài/thành viên phòng rồi NOT_IMPLEMENTED. |
| `pom.xml` | Thêm Spring Security; H2 chỉ cho test. Giữ jbcrypt đang dùng chung với đăng ký. |
| `application.yml` | TTL mặc định 86400, frontend origin, tắt default generated user của Spring, giới hạn log payload/stacktrace. |
| `AuthServiceTest.java` | Giữ 5 test cũ, đổi import/constructor/hash-session/mocks theo repository mới. |
| `HealthControllerTest.java` | Chuyển từ MVC slice chỉ health sang Spring Context với profile H2 để bảo đảm auth beans/JPA khởi tạo được. |
| `network-c/include/soictest/connection.h` | Sửa comment không gọi cơ chế blocking hiện có là non-blocking hoàn toàn. |
| `network-c/src/connection/client_connection.c` | Giữ select/buffer/ghép dòng. Dòng hoàn chỉnh gọi parser/dispatcher có sẵn thay SUCCESS cố định; nhận được message dài hơn 4 KiB; không log token nguyên văn. |
| `network-c/src/backend_client/backend_client.c` | HTTP 401/403 được xem là phản hồi lỗi nghiệp vụ để chuyển JSON về client, không báo nhầm mất backend. |
| `network-c/include/soictest/backend_client.h` | Cập nhật comment hợp đồng HTTP 2xx/4xx và yêu cầu kiểm tra code/type. |
| `network-c/src/handlers/message_dispatcher.c` | Chuẩn hóa JSON lỗi REST thành type=ERROR và gắn requestId đúng yêu cầu. |
| `network-c/CMakeLists.txt` | Imported pkg-config targets giữ đường dẫn linker Homebrew, tránh lỗi library json-c not found. Không thêm thư viện auth C. |

Các thay đổi doc/config khác: `.env.example`, README/backend README/scripts README,
`docs/api-contract.md`, `docs/protocol.md`; `docs/project-specification.md` chỉ sửa
đường dẫn danh sách chờ duyệt cho khớp controller, không đổi nghiệp vụ.

## 2. File mới

- 4 repository top-level: UserRepository, UserSessionRepository, StudentProfileRepository,
  TeacherProfileRepository. UserRepository thêm findLoginIds/findLockedById;
  UserSessionRepository tra tokenHash và bulk revoke.
- `auth/service/LoginRateLimiter.java`: cửa sổ 20 lượt/30 giây, đồng bộ counter.
- `security/UserPrincipal.java`, `BearerTokenFilter.java`, `SecurityConfig.java`:
  xác thực dùng chung, context mỗi request, route/role policy.
- `security/PermissionService.java`, `PermissionRepository.java`: role + quan hệ dữ liệu.
- `common/ApiErrors.java`: định dạng lỗi, không lộ SQL/password.
- `attempt/AttemptResultController.java`, `AttemptResultService.java`, `AttemptResultRepository.java`:
  endpoint đọc kết quả tóm tắt để chứng minh quyền theo dữ liệu; không sửa điểm/bài.
- `V5__hash_session_tokens.sql`: nâng cấp token cũ sang SHA-256, giữ phiên còn hạn.
- `AuthIntegrationTest.java`: JPA/filter/approval/concurrency/roles/ownership thật trên H2.
- `networkgateway/GatewayAuthTest.java`: AUTH/thu hồi trước khi mở TCP.
- `AuthHttpSmoke.java`: HTTP/WebSocket/TCP thật, PostgreSQL và restart/expiry.
- Profile/schema test H2: không dùng database local.
- `database/seeds/auth_demo_passwords.sql`: fixture phải chạy chủ động, chỉ DB demo.
- `scripts/test-auth-java-local.sh`: test tạm, tự dọn PostgreSQL/Java/C.
- `docs/auth-java-guide.md`, `auth-java-walkthrough.md`, báo cáo này.

## 3. Những phần giữ nguyên

- Migration V1–V4, schema đăng ký và dữ liệu seed của nhóm.
- Quy tắc email HUST, suy MSSV, default username, hồ sơ học sinh/giáo viên.
- PENDING -> ACTIVE/REJECTED và quyền admin duyệt/khóa.
- Mặc định 24 giờ, một phiên hoạt động; logout vẫn HTTP 200 status=logged_out.
- Server C vẫn select đơn luồng, không kiểm password/role và không ghi DB.
- Không viết CRUD đề/câu hỏi/phòng, thuật toán chấm, deadline, first-login policy mới
  hoặc form React thay thành viên khác.

## 4. Lưu ý trước khi tích hợp

V5 cần deploy cùng code mới vì cột session_token đổi thành token_hash. Bản Java cũ
không chạy được với schema V5. Nếu DB đang dùng migration V3 khác từ bản local
trong stash, thử trên DB demo mới; không tự repair/xóa dữ liệu chung.

API login thêm expiresAt là thay đổi cộng thêm. Frontend giữ usernameOrEmail,
token và user như trước, gửi Bearer cho REST và AUTH trước message WebSocket.
Đường nội bộ START_ATTEMPT dùng payload.sessionId; các thao tác bài đã có dùng
payload.attemptId. Đây là hợp đồng mới được ghi trong protocol/API docs.
