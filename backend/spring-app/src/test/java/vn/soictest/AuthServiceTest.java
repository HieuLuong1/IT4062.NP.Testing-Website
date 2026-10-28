package vn.soictest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.OffsetDateTime;
import java.time.Clock;
import vn.soictest.auth.service.LoginRateLimiter;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mindrot.jbcrypt.BCrypt;
import org.springframework.web.server.ResponseStatusException;
import vn.soictest.auth.dto.AuthDtos.*;
import vn.soictest.auth.entity.StudentProfile;
import vn.soictest.auth.entity.User;
import vn.soictest.auth.entity.UserSession;
import vn.soictest.auth.repository.StudentProfileRepository;
import vn.soictest.auth.repository.TeacherProfileRepository;
import vn.soictest.auth.repository.UserRepository;
import vn.soictest.auth.repository.UserSessionRepository;
import vn.soictest.auth.service.AuthService;

class AuthServiceTest {

    private UserRepository userRepo;
    private UserSessionRepository sessionRepo;
    private TeacherProfileRepository teacherRepo;
    private StudentProfileRepository studentRepo;
    private AuthService authService;

    @BeforeEach
    void setUp() {
        userRepo = mock(UserRepository.class);
        sessionRepo = mock(UserSessionRepository.class);
        teacherRepo = mock(TeacherProfileRepository.class);
        studentRepo = mock(StudentProfileRepository.class);
        Clock clock = Clock.systemUTC();
        authService = new AuthService(userRepo, sessionRepo, teacherRepo, studentRepo, clock, new LoginRateLimiter(clock), 86400);
    }

    @Test
    void studentRegistrationValidatesHustEmailRegexAndSetsPendingStatus() {
        // 1. Email sai định dạng (không phải đuôi sis.hust.edu.vn)
        RegisterRequest invalidReq = new RegisterRequest(
                "hientm", "Lương Quý Hiệu", "invalid@gmail.com", "pass123", "STUDENT", null);
        assertThatThrownBy(() -> authService.register(invalidReq))
                .isInstanceOf(ResponseStatusException.class)
                .hasMessageContaining("Email sinh viên HUST không hợp lệ");

        // 2. Email sinh viên HUST chuẩn: hientm235706@sis.hust.edu.vn
        RegisterRequest validReq = new RegisterRequest(
                "hientm", "Lương Quý Hiệu", "hientm235706@sis.hust.edu.vn", "pass123", "STUDENT", "001203000001");

        when(studentRepo.existsByStudentCode("20235706")).thenReturn(false);
        when(userRepo.existsByUsername("hientm")).thenReturn(false);
        when(userRepo.existsByEmail("hientm235706@sis.hust.edu.vn")).thenReturn(false);
        when(userRepo.existsByCccd("001203000001")).thenReturn(false);
        when(userRepo.save(any(User.class))).thenAnswer(invocation -> {
            User u = invocation.getArgument(0);
            u.setId(10L);
            return u;
        });
        when(studentRepo.findById(10L)).thenReturn(Optional.of(new StudentProfile(10L, "20235706", "CNTT", 4)));

        UserDto res = authService.register(validReq);
        assertThat(res.username()).isEqualTo("hientm");
        assertThat(res.role()).isEqualTo("STUDENT");
        assertThat(res.status()).isEqualTo("PENDING");
        assertThat(res.studentCode()).isEqualTo("20235706");
    }

    @Test
    void studentRegistrationWithoutUsernameDefaultsToMssv() {
        // Khi sinh viên không nhập username, hệ thống tự động gán username = MSSV (20235706)
        RegisterRequest reqWithoutUsername = new RegisterRequest(
                null, "Lương Quý Hiệu", "hientm235706@sis.hust.edu.vn", "pass123", "STUDENT", null);

        when(studentRepo.existsByStudentCode("20235706")).thenReturn(false);
        when(userRepo.existsByUsername("20235706")).thenReturn(false);
        when(userRepo.existsByEmail("hientm235706@sis.hust.edu.vn")).thenReturn(false);
        when(userRepo.save(any(User.class))).thenAnswer(invocation -> {
            User u = invocation.getArgument(0);
            u.setId(11L);
            return u;
        });
        when(studentRepo.findById(11L)).thenReturn(Optional.of(new StudentProfile(11L, "20235706", "CNTT", 4)));

        UserDto res = authService.register(reqWithoutUsername);
        assertThat(res.username()).isEqualTo("20235706");
        assertThat(res.studentCode()).isEqualTo("20235706");
    }

    @Test
    void loginBlocksPendingAndAllowsActive() {
        User user = new User();
        user.setId(20L);
        user.setUsername("teacher1");
        user.setEmail("teacher1@hust.edu.vn");
        user.setPasswordHash(BCrypt.hashpw("secret123", BCrypt.gensalt(10)));
        user.setRole("TEACHER");
        user.setStatus("PENDING");
        user.setLocked(false);

        when(userRepo.findLoginIds("teacher1")).thenReturn(java.util.List.of(20L));
        when(userRepo.findLockedById(20L)).thenReturn(Optional.of(user));

        LoginRequest loginReq = new LoginRequest("teacher1", "secret123");

        // Khi PENDING -> bị chặn 403 Forbidden
        assertThatThrownBy(() -> authService.login(loginReq))
                .isInstanceOf(ResponseStatusException.class)
                .hasMessageContaining("chờ Quản trị viên phê duyệt");

        // Sau khi Admin duyệt thành ACTIVE -> đăng nhập thành công cấp session
        user.setStatus("ACTIVE");
        LoginResponse loginRes = authService.login(loginReq);
        assertThat(loginRes.token()).isNotBlank();
        assertThat(loginRes.user().username()).isEqualTo("teacher1");
        // Kiểm tra Single Session: hủy các phiên cũ
        verify(sessionRepo).revokeAllByUserId(20L);
    }

    @Test
    void adminLockingUserRevokesSessions() {
        User user = new User();
        user.setId(30L);
        user.setUsername("student1");
        user.setRole("STUDENT");
        user.setStatus("ACTIVE");
        user.setLocked(false);

        when(userRepo.findLockedById(30L)).thenReturn(Optional.of(user));
        when(userRepo.save(any(User.class))).thenAnswer(invocation -> invocation.getArgument(0));

        authService.lockUser(30L, true);

        assertThat(user.isLocked()).isTrue();
        // Cưỡng chế hủy phiên ngay lập tức
        verify(sessionRepo).revokeAllByUserId(30L);
    }

    @Test
    void authenticateValidatesTokenAndExpiry() {
        User user = new User();
        user.setId(100L);
        user.setUsername("active_user");
        user.setStatus("ACTIVE");
        user.setLocked(false);

        UserSession validSession = new UserSession();
        validSession.setTokenHash(hash("a".repeat(64)));
        validSession.setUserId(100L);
        validSession.setExpiresAt(OffsetDateTime.now().plusHours(2));
        validSession.setRevoked(false);

        when(sessionRepo.findByTokenHashAndRevokedFalse(hash("a".repeat(64)))).thenReturn(Optional.of(validSession));
        when(userRepo.findById(100L)).thenReturn(Optional.of(user));

        // Token hợp lệ kèm tiền tố Bearer
        User authUser = authService.authenticate("Bearer " + "a".repeat(64));
        assertThat(authUser.getUsername()).isEqualTo("active_user");

        // Token đã hết hạn
        UserSession expiredSession = new UserSession();
        expiredSession.setTokenHash(hash("b".repeat(64)));
        expiredSession.setExpiresAt(OffsetDateTime.now().minusMinutes(5));
        expiredSession.setRevoked(false);

        when(sessionRepo.findByTokenHashAndRevokedFalse(hash("b".repeat(64)))).thenReturn(Optional.of(expiredSession));

        assertThatThrownBy(() -> authService.authenticate("Bearer " + "b".repeat(64)))
                .isInstanceOf(ResponseStatusException.class)
                .hasMessageContaining("hết hạn");
    }
    private static String hash(String token) {
        try {
            return java.util.HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256")
                .digest(token.getBytes(java.nio.charset.StandardCharsets.US_ASCII)));
        } catch (java.security.NoSuchAlgorithmException error) { throw new AssertionError(error); }
    }

}
