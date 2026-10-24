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

    private static final Pattern STUDENT_EMAIL_PATTERN = Pattern.compile("^[a-zA-Z]+(\\d{2})(\\d{4,5})@sis\\.hust\\.edu\\.vn$");
    private static final Pattern TEACHER_EMAIL_PATTERN = Pattern.compile("^[a-zA-Z0-9._-]+@(soict\\.)?hust\\.edu\\.vn$");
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

        if ("STUDENT".equals(role)) {
            Matcher matcher = STUDENT_EMAIL_PATTERN.matcher(email);
            if (!matcher.matches()) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                        "Email sinh viên HUST không hợp lệ. Định dạng yêu cầu: <tên><khóa_2_số><mssv>@sis.hust.edu.vn (VD: hientm235706@sis.hust.edu.vn)");
            }
            int cohortYear = 2000 + Integer.parseInt(matcher.group(1));
            int currentYear = Year.now().getValue();
            yearOfStudy = Math.max(1, currentYear - cohortYear + 1);
        } else {
            if (!TEACHER_EMAIL_PATTERN.matcher(email).matches()) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                        "Email giáo viên không hợp lệ. Yêu cầu đuôi email @hust.edu.vn hoặc @soict.hust.edu.vn");
            }
        }

        String username = req.username().trim();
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
            studentRepo.save(new StudentProfile(user.getId(), "CNTT", yearOfStudy));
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
        if (token != null && !token.isBlank()) {
            sessionRepo.findBySessionTokenAndRevokedFalse(token.trim()).ifPresent(s -> {
                s.setRevoked(true);
                sessionRepo.save(s);
            });
        }
    }

    @Transactional(readOnly = true)
    public User validateToken(String rawToken) {
        if (rawToken == null || rawToken.isBlank()) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Thiếu token xác thực");
        }
        String token = rawToken.startsWith("Bearer ") ? rawToken.substring(7).trim() : rawToken.trim();
        UserSession session = sessionRepo.findBySessionTokenAndRevokedFalse(token)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Phiên đăng nhập không hợp lệ hoặc đã hết hạn"));

        if (!session.isValid()) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Phiên đăng nhập đã hết hạn");
        }

        User user = userRepo.findById(session.getUserId())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Không tìm thấy người dùng"));

        if (user.isLocked()) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Tài khoản đã bị khóa");
        }
        return user;
    }

    @Transactional
    public UserDto updateFirstLogin(User user, FirstLoginProfileRequest req) {
        user.setFullname(req.fullname().trim());
        user.setCccd(req.cccd().trim());
        user = userRepo.save(user);

        if ("TEACHER".equals(user.getRole())) {
            Long uid = user.getId();
            TeacherProfile profile = teacherRepo.findById(uid)
                    .orElseGet(() -> new TeacherProfile(uid, null, null));
            if (req.major() != null) profile.setMajor(req.major().trim());
            if (req.department() != null) profile.setDepartment(req.department().trim());
            teacherRepo.save(profile);
        }
        return toDto(user);
    }

    @Transactional(readOnly = true)
    public List<UserDto> getPendingRegistrations() {
        return userRepo.findByStatusOrderByIdDesc("PENDING").stream().map(this::toDto).toList();
    }

    @Transactional(readOnly = true)
    public List<UserDto> getAllUsers() {
        return userRepo.findAllByOrderByIdDesc().stream().map(this::toDto).toList();
    }

    @Transactional
    public UserDto approveRegistration(Long userId, boolean approve) {
        User user = userRepo.findById(userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Không tìm thấy tài khoản"));
        user.setStatus(approve ? "ACTIVE" : "REJECTED");
        return toDto(userRepo.save(user));
    }

    @Transactional
    public UserDto setLockUser(Long adminUserId, Long targetUserId, boolean locked) {
        if (adminUserId.equals(targetUserId) && locked) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Admin không thể tự khóa chính mình");
        }
        User user = userRepo.findById(targetUserId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Không tìm thấy tài khoản"));
        user.setLocked(locked);
        if (locked) {
            sessionRepo.revokeAllByUserId(targetUserId);
        }
        return toDto(userRepo.save(user));
    }

    public UserDto toDto(User u) {
        String major = null;
        String department = null;
        Integer yearOfStudy = null;
        if ("TEACHER".equals(u.getRole())) {
            var tp = teacherRepo.findById(u.getId()).orElse(null);
            if (tp != null) {
                major = tp.getMajor();
                department = tp.getDepartment();
            }
        } else if ("STUDENT".equals(u.getRole())) {
            var sp = studentRepo.findById(u.getId()).orElse(null);
            if (sp != null) {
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
                yearOfStudy
        );
    }
}
