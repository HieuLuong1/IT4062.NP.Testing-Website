package vn.soictest.auth.service;

import java.security.SecureRandom;
import java.time.OffsetDateTime;
import java.time.Year;
import java.util.HexFormat;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.mindrot.jbcrypt.BCrypt;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import vn.soictest.auth.dto.AuthDtos.*;
import vn.soictest.auth.entity.StudentProfile;
import vn.soictest.auth.entity.TeacherProfile;
import vn.soictest.auth.entity.User;
import vn.soictest.auth.entity.UserSession;
import vn.soictest.auth.repository.AuthRepositories.StudentProfileRepository;
import vn.soictest.auth.repository.AuthRepositories.TeacherProfileRepository;
import vn.soictest.auth.repository.AuthRepositories.UserRepository;
import vn.soictest.auth.repository.AuthRepositories.UserSessionRepository;

/**
 * =========================================================================================
 * AuthService: Dịch vụ Xác thực, Phân quyền & Quản lý Tài khoản (Học phần Lập trình mạng IT4062)
 * =========================================================================================
 *
 * TẠI SAO LẠI THIẾT KẾ NHƯ THẾ NÀY? (LÝ DO KIẾN TRÚC & NGHIỆP VỤ):
 *
 * 1. QUY TRÌNH PHÊ DUYỆT (APPROVAL FLOW) THAY VÌ GỬI EMAIL OTP QUA SMTP:
 *    - Trong môi trường làm đồ án môn học, việc tích hợp gửi mail thật (Google SMTP) tiềm ẩn
 *      nhiều rủi ro: lộ App Password lên GitHub, IP localhost bị mail server của trường Bách Khoa
 *      đánh dấu spam/chặn kết nối, bị dính Rate-limit khi test lặp đi lặp lại.
 *    - Do đó, giải pháp chuẩn chỉnh và tự chủ (Self-contained) là:
 *      Sinh viên/Giảng viên đăng ký bằng email trường HUST -> Tài khoản vào trạng thái PENDING.
 *      Admin xem danh sách trên trang quản trị và bấm "Phê duyệt" (ACTIVE) hoặc "Từ chối" (REJECTED).
 *
 * 2. TỰ ĐỘNG BÓC TÁCH MÃ SINH VIÊN (MSSV) TỪ EMAIL HUST:
 *    - Email sinh viên HUST có định dạng chuẩn: <tên><khóa_2_số><stt_4_hoặc_5_số>@sis.hust.edu.vn
 *      Ví dụ: hientm235706@sis.hust.edu.vn -> Khóa 23 (năm 2023), STT 5706 -> MSSV: 20235706.
 *    - Hệ thống dùng Regex tự động bóc tách và lưu vào cột riêng `students.student_code`.
 *      Việc này giúp sinh viên không cần gõ thủ công MSSV (tránh sai lệch), đồng thời CSDL có
 *      cột riêng được đánh INDEX để Giáo viên tìm kiếm, thêm vào phòng thi với tốc độ tức thì O(1).
 *
 * 3. QUẢN LÝ PHIÊN (STATEFUL SESSION TOKEN) THAY VÌ STATELESS JWT:
 *    - Đối với hệ thống thi trực tuyến, tính kỷ luật phòng thi và quyền kiểm soát tức thời là tối thượng.
 *    - Nếu dùng JWT thông thường (stateless), khi Giám thị/Admin khóa tài khoản gian lận, token cũ
 *      của thí sinh vẫn có hiệu lực cho đến khi hết hạn (trừ phi dựng thêm Redis blacklist phức tạp).
 *    - Dùng bảng `user_sessions`: Khi Admin khóa tài khoản (lockUser), hệ thống gọi lệnh hủy ngay lập tức
 *      mọi phiên làm việc đang hoạt động (Instant Revocation), đá thí sinh ra khỏi bài thi ngay tức thì.
 *    - Áp dụng "Single Session Policy" (Đăng nhập 1 nơi): Khi thí sinh đăng nhập trên máy mới,
 *      phiên cũ trên máy khác tự động bị hủy để chống chia sẻ tài khoản làm bài hộ.
 * =========================================================================================
 */
@Service
public class AuthService {

    // Regex email sinh viên Bách Khoa: VD: hientm235706@sis.hust.edu.vn
    // Group 1: 2 chữ số năm nhập học (VD: 23 -> năm 2023)
    // Group 2: 4 đến 5 chữ số số thứ tự sinh viên (VD: 5706)
    private static final Pattern STUDENT_EMAIL_PATTERN =
            Pattern.compile("^[a-zA-Z]+(\\d{2})(\\d{4,5})@sis\\.hust\\.edu\\.vn$");

    // Regex email giảng viên Bách Khoa: có đuôi @hust.edu.vn hoặc @soict.hust.edu.vn
    private static final Pattern TEACHER_EMAIL_PATTERN =
            Pattern.compile("^[a-zA-Z0-9._-]+@(soict\\.)?hust\\.edu\\.vn$");

    // Bộ sinh số ngẫu nhiên an toàn tuyệt đối cho session token
    private static final SecureRandom RANDOM = new SecureRandom();

    private final UserRepository userRepo;
    private final UserSessionRepository sessionRepo;
    private final TeacherProfileRepository teacherRepo;
    private final StudentProfileRepository studentRepo;

    public AuthService(
            UserRepository userRepo,
            UserSessionRepository sessionRepo,
            TeacherProfileRepository teacherRepo,
            StudentProfileRepository studentRepo) {
        this.userRepo = userRepo;
        this.sessionRepo = sessionRepo;
        this.teacherRepo = teacherRepo;
        this.studentRepo = studentRepo;
    }

    // =====================================================================================
    // 1. NGHIỆP VỤ ĐĂNG KÝ (SELF-REGISTRATION)
    // =====================================================================================

    /**
     * Đăng ký tài khoản mới cho Sinh viên hoặc Giảng viên.
     * Tài khoản tạo xong sẽ ở trạng thái PENDING chờ Admin phê duyệt.
     */
    @Transactional
    public UserDto register(RegisterRequest req) {
        String role = req.role().trim().toUpperCase();
        if (!"STUDENT".equals(role) && !"TEACHER".equals(role)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Role đăng ký chỉ có thể là STUDENT hoặc TEACHER");
        }

        String email = req.email().trim().toLowerCase();
        Integer yearOfStudy = null;
        String studentCode = null;

        // Xử lý kiểm tra định dạng email theo từng vai trò
        if ("STUDENT".equals(role)) {
            Matcher matcher = STUDENT_EMAIL_PATTERN.matcher(email);
            if (!matcher.matches()) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                        "Email sinh viên HUST không hợp lệ. Định dạng yêu cầu: <tên><khóa_2_số><mssv>@sis.hust.edu.vn (VD: hientm235706@sis.hust.edu.vn)");
            }
            // Trích xuất năm nhập học và tính năm học hiện tại (năm thứ mấy)
            int cohortYear = 2000 + Integer.parseInt(matcher.group(1));
            int currentYear = Year.now().getValue();
            yearOfStudy = Math.max(1, currentYear - cohortYear + 1);

            // Tự động tạo MSSV chuẩn: "20" + khóa (2 số) + số thứ tự (VD: 20235706)
            studentCode = "20" + matcher.group(1) + matcher.group(2);

            // Kiểm tra xem MSSV này đã từng có ai đăng ký trước đó chưa
            if (studentRepo.existsByStudentCode(studentCode)) {
                throw new ResponseStatusException(HttpStatus.CONFLICT, "Mã sinh viên " + studentCode + " từ email đã tồn tại trong hệ thống");
            }
        } else {
            if (!TEACHER_EMAIL_PATTERN.matcher(email).matches()) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                        "Email giáo viên không hợp lệ. Yêu cầu đuôi email @hust.edu.vn hoặc @soict.hust.edu.vn");
            }
        }

        // Tự động gán username nếu người dùng để trống:
        // - Sinh viên: username mặc định là MSSV (VD: 20235706)
        // - Giảng viên: username mặc định là phần tên trước dấu @ của email
        String username;
        if (req.username() != null && !req.username().isBlank()) {
            username = req.username().trim();
        } else if ("STUDENT".equals(role)) {
            username = studentCode;
        } else {
            username = email.substring(0, email.indexOf('@'));
        }

        // Kiểm tra tính duy nhất (Unique Constraints)
        if (userRepo.existsByUsername(username)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Tên đăng nhập đã tồn tại: " + username);
        }
        if (userRepo.existsByEmail(email)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Email đã được sử dụng");
        }
        if (req.cccd() != null && !req.cccd().isBlank() && userRepo.existsByCccd(req.cccd().trim())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Số CCCD đã tồn tại");
        }

        // Tạo bản ghi User chung (trạng thái ban đầu là PENDING)
        User user = new User();
        user.setUsername(username);
        user.setFullname(req.fullname().trim());
        user.setEmail(email);
        user.setCccd(req.cccd() != null && !req.cccd().isBlank() ? req.cccd().trim() : null);
        user.setPasswordHash(BCrypt.hashpw(req.password(), BCrypt.gensalt(10)));
        user.setRole(role);
        user.setStatus("PENDING"); // Bắt buộc chờ duyệt
        user.setLocked(false);
        user = userRepo.save(user);

        // Tạo bản ghi hồ sơ chi tiết tương ứng (StudentProfile / TeacherProfile)
        if ("STUDENT".equals(role)) {
            studentRepo.save(new StudentProfile(user.getId(), studentCode, "Công nghệ Thông tin", yearOfStudy));
        } else {
            teacherRepo.save(new TeacherProfile(user.getId(), null, null));
        }

        return toDto(user);
    }

    // =====================================================================================
    // 2. NGHIỆP VỤ ĐĂNG NHẬP & PHIÊN LÀM VIỆC (AUTHENTICATION & SESSIONS)
    // =====================================================================================

    /**
     * Đăng nhập hệ thống:
     * - Hỗ trợ đăng nhập linh hoạt bằng: Tên đăng nhập, Email, hoặc Mã sinh viên.
     * - Kiểm tra mật khẩu (BCrypt).
     * - Kiểm tra trạng thái tài khoản (phải là ACTIVE và không bị khóa).
     * - Cấp session token ngẫu nhiên (32 bytes) có hạn 24 giờ.
     * - Hủy các phiên cũ của tài khoản này (Single Session Policy).
     */
    @Transactional
    public LoginResponse login(LoginRequest req) {
        String keyword = req.usernameOrEmail().trim();

        // Tìm người dùng theo Username, Email hoặc MSSV
        User user = userRepo.findByUsernameOrEmail(keyword)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Sai tên đăng nhập hoặc mật khẩu"));

        // Kiểm tra mật khẩu băm
        if (!BCrypt.checkpw(req.password(), user.getPasswordHash())) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Sai tên đăng nhập hoặc mật khẩu");
        }

        // Kiểm tra phê duyệt của Admin
        if ("PENDING".equals(user.getStatus())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Tài khoản đang chờ Quản trị viên phê duyệt");
        }
        if ("REJECTED".equals(user.getStatus())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Tài khoản đã bị Quản trị viên từ chối cấp quyền");
        }
        if (!"ACTIVE".equals(user.getStatus())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Tài khoản chưa được kích hoạt");
        }
        if (user.isLocked()) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Tài khoản đã bị khóa bởi Quản trị viên");
        }

        // Single Session Policy: Vô hiệu hóa toàn bộ token cũ của tài khoản này
        sessionRepo.revokeAllByUserId(user.getId());

        // Sinh Session Token ngẫu nhiên (32 bytes Hex string, độ an toàn cực cao)
        byte[] tokenBytes = new byte[32];
        RANDOM.nextBytes(tokenBytes);
        String token = HexFormat.of().formatHex(tokenBytes);

        // Lưu phiên vào bảng user_sessions
        UserSession session = new UserSession();
        session.setSessionToken(token);
        session.setUserId(user.getId());
        session.setExpiresAt(OffsetDateTime.now().plusHours(24));
        session.setRevoked(false);
        sessionRepo.save(session);

        return new LoginResponse(token, toDto(user));
    }

    /**
     * Đăng xuất: Vô hiệu hóa (revoke) token phiên hiện tại.
     */
    @Transactional
    public void logout(String authHeaderOrToken) {
        String token = extractToken(authHeaderOrToken);
        if (token == null) return;

        sessionRepo.findBySessionTokenAndRevokedFalse(token).ifPresent(s -> {
            s.setRevoked(true);
            sessionRepo.save(s);
        });
    }

    /**
     * Xác thực Token từ Request Header (dạng "Bearer <token>" hoặc token thuần):
     * - Trả về đối tượng User hợp lệ.
     * - Ném lỗi 401 Unauthorized nếu token không tồn tại, đã hết hạn hoặc bị hủy.
     * - Ném lỗi 403 Forbidden nếu tài khoản bị khóa hoặc chưa ACTIVE.
     */
    public User authenticate(String authHeaderOrToken) {
        String token = extractToken(authHeaderOrToken);
        if (token == null) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Thiếu hoặc sai định dạng Authorization Header");
        }

        // Tìm phiên làm việc chưa bị hủy
        UserSession session = sessionRepo.findBySessionTokenAndRevokedFalse(token)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Phiên đăng nhập không hợp lệ hoặc đã bị hủy"));

        // Kiểm tra thời hạn hết hạn
        if (session.getExpiresAt().isBefore(OffsetDateTime.now())) {
            session.setRevoked(true);
            sessionRepo.save(session);
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Phiên đăng nhập đã hết hạn, vui lòng đăng nhập lại");
        }

        // Lấy thông tin User tương ứng
        User user = userRepo.findById(session.getUserId())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Người dùng không tồn tại"));

        if (user.isLocked() || !"ACTIVE".equals(user.getStatus())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Tài khoản hiện không được phép truy cập");
        }

        return user;
    }

    /**
     * Cập nhật thông tin lần đầu đăng nhập (dành cho Giảng viên: học hàm, bộ môn...).
     */
    @Transactional
    public UserDto updateFirstLogin(User user, FirstLoginProfileRequest req) {
        if (!"TEACHER".equals(user.getRole())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Chỉ giáo viên mới cần cập nhật thông tin bổ sung");
        }

        Long userId = user.getId();
        user.setFullname(req.fullname().trim());
        user.setCccd(req.cccd().trim());
        User savedUser = userRepo.save(user);

        TeacherProfile tp = teacherRepo.findById(userId)
                .orElseGet(() -> new TeacherProfile(userId, null, null));
        tp.setMajor(req.major());
        tp.setDepartment(req.department());
        teacherRepo.save(tp);

        return toDto(savedUser);
    }

    // =====================================================================================
    // 3. NGHIỆP VỤ QUẢN TRỊ VIÊN (ADMIN APPROVAL & USER MANAGEMENT)
    // =====================================================================================

    /**
     * Lấy danh sách các tài khoản đang chờ phê duyệt (status = 'PENDING').
     */
    public List<UserDto> getPendingRegistrations() {
        return userRepo.findByStatusOrderByIdDesc("PENDING").stream().map(this::toDto).toList();
    }

    /**
     * Lấy toàn bộ danh sách tài khoản trong hệ thống.
     */
    public List<UserDto> getAllUsers() {
        return userRepo.findAllByOrderByIdDesc().stream().map(this::toDto).toList();
    }

    /**
     * Phê duyệt hoặc Từ chối yêu cầu đăng ký:
     * - approve = true  -> status = 'ACTIVE' (Cho phép đăng nhập)
     * - approve = false -> status = 'REJECTED' (Từ chối)
     */
    @Transactional
    public UserDto approveRegistration(Long targetUserId, boolean approve) {
        User user = userRepo.findById(targetUserId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Không tìm thấy người dùng với ID: " + targetUserId));
        user.setStatus(approve ? "ACTIVE" : "REJECTED");
        return toDto(userRepo.save(user));
    }

    /**
     * Khóa hoặc Mở khóa tài khoản:
     * - Khi khóa (locked = true): Cưỡng chế hủy ngay lập tức toàn bộ phiên đang hoạt động của người dùng đó.
     */
    @Transactional
    public UserDto lockUser(Long targetUserId, boolean locked) {
        User user = userRepo.findById(targetUserId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Không tìm thấy người dùng với ID: " + targetUserId));
        user.setLocked(locked);

        // Thu hồi phiên làm việc tức thì khi bị khóa
        if (locked) {
            sessionRepo.revokeAllByUserId(targetUserId);
        }
        return toDto(userRepo.save(user));
    }

    // =====================================================================================
    // 4. HÀM TIỆN ÍCH DÙNG CHUNG (HELPERS)
    // =====================================================================================

    /**
     * Tách token thuần túy từ Header Authorization (xử lý tiền tố "Bearer ").
     */
    private String extractToken(String authHeaderOrToken) {
        if (authHeaderOrToken == null || authHeaderOrToken.isBlank()) {
            return null;
        }
        String trimmed = authHeaderOrToken.trim();
        if (trimmed.startsWith("Bearer ") || trimmed.startsWith("bearer ")) {
            return trimmed.substring(7).trim();
        }
        return trimmed;
    }

    /**
     * Chuyển đổi User Entity sang UserDto kèm theo thông tin hồ sơ (Sinh viên / Giảng viên).
     */
    public UserDto toDto(User u) {
        String major = null;
        String department = null;
        Integer yearOfStudy = null;
        String studentCode = null;

        if ("TEACHER".equals(u.getRole())) {
            var tp = teacherRepo.findById(u.getId()).orElse(null);
            if (tp != null) {
                major = tp.getMajor();
                department = tp.getDepartment();
            }
        } else if ("STUDENT".equals(u.getRole())) {
            var sp = studentRepo.findById(u.getId()).orElse(null);
            if (sp != null) {
                studentCode = sp.getStudentCode();
                major = sp.getMajor();
                yearOfStudy = sp.getYearOfStudy();
            }
        }

        return new UserDto(
                u.getId(),
                u.getUsername(),
                u.getFullname(),
                u.getEmail(),
                u.getCccd(),
                u.getRole(),
                u.getStatus(),
                u.isLocked(),
                major,
                department,
                yearOfStudy,
                studentCode
        );
    }
}
