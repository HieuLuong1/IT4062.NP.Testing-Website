# Giải thích module login/session/phân quyền mới

## 1. Ba việc khác nhau

- Đăng nhập: xác minh username/email/MSSV và password.
- Phiên: token đại diện cho lần đăng nhập đã xác minh, có hạn và thu hồi được.
- Phân quyền: người đã xác minh có được thực hiện thao tác trên đúng dữ liệu không?

Đăng nhập đúng chưa đủ quyền admin, và sinh viên không được dùng ID bài người khác.

## 2. Các lớp Spring Boot

```text
HTTP -> BearerTokenFilter -> SecurityConfig -> Controller -> Service -> Repository -> PostgreSQL
```

Login/register công khai, bỏ qua filter token để token cũ không chặn login mới.
Service đăng ký/login có @Transactional: nhiều thao tác DB thành một giao dịch.
@PreAuthorize ở service admin/teacher được @EnableMethodSecurity bật qua Spring proxy.

`@AuthenticationPrincipal` lấy UserPrincipal do filter tạo, không lấy userId từ
body. `record` giữ dữ liệu bất biến. `@Valid` kiểm DTO, service kiểm thêm số BYTE
mật khẩu vì @Size đo ký tự Java. Java quản lý bộ nhớ; socket/stream vẫn phải close.

## 3. Giữ và mở rộng AuthService của nhóm

### register

Giữ quy tắc email/MSSV, chống trùng, BCrypt, PENDING và hồ sơ role. Bổ sung giới
hạn password 72 byte và normalize Locale.ROOT. Chưa đăng nhập khi PENDING/REJECTED.
Admin approve mới ACTIVE. Register không cấp ADMIN.

### login

1. Kiểm tra input và LoginRateLimiter.
2. findLoginIds tìm username/email/MSSV, chỉ nhận đúng một tài khoản.
3. findLockedById lấy User mới bằng SELECT FOR UPDATE.
4. BCrypt.checkpw kiểm password, kiểm ACTIVE và không khóa.
5. revokeAllByUserId thu hồi phiên trước.
6. SecureRandom sinh 32 byte, HexFormat thành 64 ký tự token.
7. SHA-256 token, lưu user_sessions, trả token gốc + user + expiresAt.

Lấy ID trước thay vì nạp User trước khóa để không giữ bản User cũ trong persistence
context. Hai login cùng tài khoản phải lần lượt lấy khóa DB; login sau nhìn thấy
và thu hồi phiên vừa được login trước tạo. Khóa tài khoản/duyệt cũng lấy khóa user.
Transaction giữ khóa đến commit, không chỉ là khóa synchronized trong một Java process.

### authenticate

Nhận Bearer hoặc token thuần cho đường nội bộ. Kiểm tra 64 ký tự hex, hash rồi tìm
phiên chưa revoked, kiểm now < expiresAt, user còn ACTIVE và không bị khóa.
Sai/hết hạn -> 401; user bị cấm -> 403. Đọc role lại từ user mỗi request.
Clock tiêm vào giúp test đúng ranh giới now=expiresAt mà không sleep.

### logout / lockUser

Logout đánh revoked một phiên. LockUser đánh is_locked và thu hồi mọi phiên trong
cùng transaction, ngăn login mới chen vào. Mở khóa không phục hồi token đã thu hồi.
Reject đăng ký cũng thu hồi phiên nếu tài khoản đã có phiên.
Không hủy ngược request đã chạy trước thời điểm khóa/logout.

## 4. Ba cơ chế mật mã

- BCrypt: password người dùng chọn, có salt và cost nằm trong hash. Không giải mã
  hash và không so sánh password với hash bằng equals. Giữ thư viện jbcrypt của nhóm.
- SecureRandom: sinh token khó đoán, không dùng Math.random hoặc thời gian.
- SHA-256: hash token vốn ngẫu nhiên để lưu/tra DB. Không dùng thay BCrypt cho password.

Token không chứa role, userId hoặc expiresAt. Những giá trị đó nằm trên server.
V5 dùng SHA-256 sẵn có PostgreSQL để chuyển token cũ, sau đó bỏ cột secret gốc.

## 5. Xác thực tập trung

BearerTokenFilter lấy Authorization header và gọi AuthService.authenticate.
Sau đó tạo UserPrincipal không password/CCCD và authority ROLE_ADMIN/... trong
SecurityContext. Spring dọn context cuối request, không dùng biến static lưu user.

SecurityConfig quy định public/role/authenticated rồi denyAll. STATELESS chỉ nghĩa
không dùng cookie JSESSIONID/HttpSession của Spring Security; bảng phiên ứng dụng
vẫn nằm trong DB. CSRF tắt vì dùng Bearer header; nếu đổi cookie phải xem lại.

LoginRateLimiter là fixed-window counter: hết 30 giây reset, đủ 20 lượt trả 429.
`synchronized` bảo vệ counter trước nhiều thread, không bao cả BCrypt/database.
Đây là giới hạn demo toàn tiến trình, không phải cơ chế chống DoS đầy đủ.

## 6. Quyền theo dữ liệu

PermissionService kiểm đúng role VÀ gọi PermissionRepository đọc quan hệ bằng SQL
tham số: ownsQuestion, ownsExam, managesRoom, ownsAttempt. `&&` dừng sớm nếu sai role.
requireExamMessage dùng sessionId cho START_ATTEMPT, attemptId cho các thao tác khác.
Bắt đầu yêu cầu student đã có quan hệ tham gia phòng; giờ thi là việc service thi sau.

AttemptResultService/Repository là ví dụ hoàn chỉnh: bài status=1, student chỉ bài
mình, teacher phòng mình quản lý, admin xem tóm tắt. Không trả đáp án. Không có hàng
được phép xem -> 404, không tiết lộ bài người khác. Không thực hiện chấm điểm.

Các helper không tự gắn vào các handler chưa tồn tại. Nhóm làm CRUD cần gọi ở
service và kiểm trạng thái/deadline trong transaction ghi để tránh race condition.

## 7. Các hàm và file cần đọc

| Nhóm | Hàm quan trọng | Vai trò |
|---|---|---|
| AuthController | register/login/me/logout/firstLogin | HTTP/DTO, principal |
| AuthService | register/login/authenticate/logout | Nghiệp vụ đăng nhập/phiên |
| AuthService | approveRegistration/lockUser | Admin, transaction khóa user |
| UserRepository | findLoginIds/findLockedById | Định danh và khóa chống đua |
| UserSessionRepository | findByTokenHashAndRevokedFalse/revokeAllByUserId | Tra hash/thu hồi |
| BearerTokenFilter | shouldNotFilter/doFilterInternal | Xác thực chung và context |
| SecurityConfig | security/clock/corsConfigurationSource | Route, clock, origin |
| PermissionService | ownsQuestion/ownsExam/managesRoom/ownsAttempt | Role + quan hệ |
| AttemptResultService | get | Đọc kết quả đã lọc quyền |
| NetworkInternalController | handleMessage | Service token + user token |
| Gateway | handleTextMessage | Xác minh message trước khi gửi C |

Optional biểu diễn không có dữ liệu. `orElseThrow(() -> ...)` tạo exception khi
rỗng; lambda `(rs,row) -> ...` chuyển hàng JDBC sang DTO. Spring Data tự tạo query
cho tên method như findByTokenHashAndRevokedFalse; @Query dùng JPQL tên entity/field,
không phải tên cột SQL. Các repository là interface top-level để Spring quét được.

## 8. Các lỗi và test

401 thiếu/sai/hết hạn/thu hồi phiên. 403 đúng danh tính nhưng không được thao tác
(hoặc tài khoản chưa duyệt/khóa). 404 không có kết quả được phép thấy. 400 input
sai. 409 dữ liệu trùng. 429 quá lượt login. 503 DB lỗi. ApiErrors không trả SQL,
stacktrace, password trong binding error.

Test H2 khởi tạo Spring/JPA thật, giữ 5 test cũ và bổ sung approval/expiry/role/
ownership/concurrency. Test PostgreSQL thật kiểm Flyway V1..V5 và concurrent login;
WebSocket -> C -> Java xác minh cả service/user token. Restart Java vẫn dùng được
phiên DB còn hạn, mất TCP không đồng nghĩa logout.

Lệnh build, fixture và curl: [auth-java-guide.md](auth-java-guide.md).
Đối chiếu phần đã sửa của nhóm: [auth-change-report.md](auth-change-report.md).
