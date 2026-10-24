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

@Service
public class AuthService {

    // Regex email sinh viên HUST: <tên><khóa_2_số><mssv>@sis.hust.edu.vn (VD: hientm235706@sis.hust.edu.vn)
    private static final Pattern STUDENT_EMAIL_PATTERN =
            Pattern.compile("^[a-zA-Z]+(\\d{2})(\\d{4,5})@sis\\.hust\\.edu\\.vn$");

    // Regex email giảng viên HUST: @hust.edu.vn hoặc @soict.hust.edu.vn
    private static final Pattern TEACHER_EMAIL_PATTERN =
            Pattern.compile("^[a-zA-Z0-9._-]+@(soict\\.)?hust\\.edu\\.vn$");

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

    @Transactional
    public UserDto register(RegisterRequest req) {
        String role = req.role().trim().toUpperCase();
        if (!"STUDENT".equals(role) && !"TEACHER".equals(role)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Role đăng ký chỉ có thể là STUDENT hoặc TEACHER");
        }

        String email = req.email().trim().toLowerCase();
        Integer yearOfStudy = null;
        String studentCode = null;

        if ("STUDENT".equals(role)) {
            Matcher matcher = STUDENT_EMAIL_PATTERN.matcher(email);
            if (!matcher.matches()) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                        "Email sinh viên HUST không hợp lệ. Định dạng yêu cầu: <tên><khóa_2_số><mssv>@sis.hust.edu.vn (VD: hientm235706@sis.hust.edu.vn)");
            }
            int cohortYear = 2000 + Integer.parseInt(matcher.group(1));
            int currentYear = Year.now().getValue();
            yearOfStudy = Math.max(1, currentYear - cohortYear + 1);
            studentCode = "20" + matcher.group(1) + matcher.group(2);

            if (studentRepo.existsByStudentCode(studentCode)) {
                throw new ResponseStatusException(HttpStatus.CONFLICT, "Mã sinh viên " + studentCode + " từ email đã tồn tại trong hệ thống");
            }
        } else {
            if (!TEACHER_EMAIL_PATTERN.matcher(email).matches()) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                        "Email giáo viên không hợp lệ. Yêu cầu đuôi email @hust.edu.vn hoặc @soict.hust.edu.vn");
            }
        }

        String username;
        if (req.username() != null && !req.username().isBlank()) {
            username = req.username().trim();
        } else if ("STUDENT".equals(role)) {
            username = studentCode;
        } else {
            username = email.substring(0, email.indexOf('@'));
        }

        if (userRepo.existsByUsername(username)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Tên đăng nhập đã tồn tại");
        }
        if (userRepo.existsByEmail(email)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Email đã được sử dụng");
        }
        if (req.cccd() != null && !req.cccd().isBlank() && userRepo.existsByCccd(req.cccd().trim())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Số CCCD đã tồn tại");
        }

        User user = new User();
        user.setUsername(username);
        user.setFullname(req.fullname().trim());
        user.setEmail(email);
        user.setCccd(req.cccd() != null && !req.cccd().isBlank() ? req.cccd().trim() : null);
        user.setPasswordHash(BCrypt.hashpw(req.password(), BCrypt.gensalt(10)));
        user.setRole(role);
        user.setStatus("PENDING");
        user.setLocked(false);
        user = userRepo.save(user);

        if ("STUDENT".equals(role)) {
            studentRepo.save(new StudentProfile(user.getId(), studentCode, "CNTT", yearOfStudy));
        } else {
            teacherRepo.save(new TeacherProfile(user.getId(), null, null));
        }

        return toDto(user);
    }

    @Transactional
    public LoginResponse login(LoginRequest req) {
        String keyword = req.usernameOrEmail().trim();
        User user = userRepo.findByUsernameOrEmail(keyword)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Sai tên đăng nhập hoặc mật khẩu"));

        if (!BCrypt.checkpw(req.password(), user.getPasswordHash())) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Sai tên đăng nhập hoặc mật khẩu");
        }

        if ("PENDING".equals(user.getStatus())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Tài khoản đang chờ Admin phê duyệt");
        }
        if ("REJECTED".equals(user.getStatus())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Tài khoản đã bị Admin từ chối");
        }
        if (!"ACTIVE".equals(user.getStatus())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Tài khoản chưa được kích hoạt");
        }
        if (user.isLocked()) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Tài khoản đã bị khóa");
        }

        // Single session policy: hủy các phiên cũ của user
        sessionRepo.revokeAllByUserId(user.getId());

        byte[] tokenBytes = new byte[32];
        RANDOM.nextBytes(tokenBytes);
        String token = HexFormat.of().formatHex(tokenBytes);

        UserSession session = new UserSession();
        session.setSessionToken(token);
        session.setUserId(user.getId());
        session.setExpiresAt(OffsetDateTime.now().plusHours(24));
        session.setRevoked(false);
        sessionRepo.save(session);

        return new LoginResponse(token, toDto(user));
    }

    @Transactional
    public void logout(String token) {
        if (token == null || token.isBlank()) return;
        sessionRepo.findBySessionTokenAndRevokedFalse(token).ifPresent(s -> {
            s.setRevoked(true);
            sessionRepo.save(s);
        });
    }

    public User getAuthenticatedUser(String authHeader) {
        if (authHeader == null || !authHeader.startsWith("Bearer ")) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Thiếu hoặc sai định dạng Authorization Header");
        }
        String token = authHeader.substring(7).trim();
        UserSession session = sessionRepo.findBySessionTokenAndRevokedFalse(token)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Phiên đăng nhập không hợp lệ hoặc đã hết hạn"));

        if (session.getExpiresAt().isBefore(OffsetDateTime.now())) {
            session.setRevoked(true);
            sessionRepo.save(session);
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Phiên đăng nhập đã hết hạn");
        }

        User user = userRepo.findById(session.getUserId())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Người dùng không tồn tại"));

        if (user.isLocked() || !"ACTIVE".equals(user.getStatus())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Tài khoản không được phép truy cập");
        }

        return user;
    }

    public UserDto getCurrentUser(String authHeader) {
        return toDto(getAuthenticatedUser(authHeader));
    }

    @Transactional
    public UserDto updateTeacherFirstLogin(String authHeader, FirstLoginProfileRequest req) {
        User user = getAuthenticatedUser(authHeader);
        if (!"TEACHER".equals(user.getRole())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Chỉ giáo viên mới cập nhật thông tin First-login");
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

    // ==========================================
    // ADMIN ACTIONS
    // ==========================================

    public List<UserDto> getPendingRegistrations(String authHeader) {
        requireAdmin(authHeader);
        return userRepo.findByStatusOrderByIdDesc("PENDING").stream().map(this::toDto).toList();
    }

    public List<UserDto> getAllUsers(String authHeader) {
        requireAdmin(authHeader);
        return userRepo.findAllByOrderByIdDesc().stream().map(this::toDto).toList();
    }

    @Transactional
    public UserDto approveRegistration(String authHeader, Long targetUserId) {
        requireAdmin(authHeader);
        User user = userRepo.findById(targetUserId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Không tìm thấy người dùng"));
        user.setStatus("ACTIVE");
        return toDto(userRepo.save(user));
    }

    @Transactional
    public UserDto rejectRegistration(String authHeader, Long targetUserId) {
        requireAdmin(authHeader);
        User user = userRepo.findById(targetUserId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Không tìm thấy người dùng"));
        user.setStatus("REJECTED");
        return toDto(userRepo.save(user));
    }

    @Transactional
    public UserDto lockUser(String authHeader, Long targetUserId, boolean locked) {
        requireAdmin(authHeader);
        User user = userRepo.findById(targetUserId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Không tìm thấy người dùng"));
        user.setLocked(locked);
        // Thu hồi phiên làm việc tức thì khi bị khóa
        if (locked) {
            sessionRepo.revokeAllByUserId(targetUserId);
        }
        return toDto(userRepo.save(user));
    }

    private void requireAdmin(String authHeader) {
        User caller = getAuthenticatedUser(authHeader);
        if (!"ADMIN".equals(caller.getRole())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Yêu cầu quyền Quản trị viên (ADMIN)");
        }
    }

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
