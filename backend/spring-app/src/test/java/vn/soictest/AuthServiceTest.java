package vn.soictest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mindrot.jbcrypt.BCrypt;
import org.springframework.web.server.ResponseStatusException;
import vn.soictest.auth.dto.AuthDtos.*;
import vn.soictest.auth.entity.User;
import vn.soictest.auth.repository.AuthRepositories.StudentProfileRepository;
import vn.soictest.auth.repository.AuthRepositories.TeacherProfileRepository;
import vn.soictest.auth.repository.AuthRepositories.UserRepository;
import vn.soictest.auth.repository.AuthRepositories.UserSessionRepository;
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
        authService = new AuthService(userRepo, sessionRepo, teacherRepo, studentRepo);
    }

    @Test
    void studentRegistrationValidatesHustEmailRegexAndSetsPendingStatus() {
        // Invalid email
        RegisterRequest invalidReq = new RegisterRequest(
                "hientm", "Lương Quý Hiệu", "invalid@gmail.com", "pass123", "STUDENT", null);
        assertThatThrownBy(() -> authService.register(invalidReq))
                .isInstanceOf(ResponseStatusException.class)
                .hasMessageContaining("Email sinh viên HUST không hợp lệ");

        // Valid HUST email
        RegisterRequest validReq = new RegisterRequest(
                "hientm", "Lương Quý Hiệu", "hientm235706@sis.hust.edu.vn", "pass123", "STUDENT", "001203000001");

        when(userRepo.existsByUsername("hientm")).thenReturn(false);
        when(userRepo.existsByEmail("hientm235706@sis.hust.edu.vn")).thenReturn(false);
        when(userRepo.existsByCccd("001203000001")).thenReturn(false);
        when(userRepo.save(any(User.class))).thenAnswer(invocation -> {
            User u = invocation.getArgument(0);
            u.setId(10L);
            return u;
        });

        UserDto res = authService.register(validReq);
        assertThat(res.username()).isEqualTo("hientm");
        assertThat(res.role()).isEqualTo("STUDENT");
        assertThat(res.status()).isEqualTo("PENDING");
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

        when(userRepo.findByUsernameOrEmail("teacher1")).thenReturn(Optional.of(user));

        LoginRequest loginReq = new LoginRequest("teacher1", "secret123");

        // Khi PENDING -> bị chặn
        assertThatThrownBy(() -> authService.login(loginReq))
                .isInstanceOf(ResponseStatusException.class)
                .hasMessageContaining("chờ Admin phê duyệt");

        // Sau khi Admin duyệt thành ACTIVE -> đăng nhập thành công cấp session
        user.setStatus("ACTIVE");
        LoginResponse loginRes = authService.login(loginReq);
        assertThat(loginRes.token()).isNotBlank();
        assertThat(loginRes.user().username()).isEqualTo("teacher1");
        verify(sessionRepo).revokeAllByUserId(20L);
    }

    @Test
    void adminLockingUserRevokesSessions() {
        User user = new User();
        user.setId(30L);
        user.setUsername("student1");
        user.setLocked(false);

        when(userRepo.findById(30L)).thenReturn(Optional.of(user));
        when(userRepo.save(any(User.class))).thenAnswer(i -> i.getArgument(0));

        authService.setLockUser(1L, 30L, true);

        assertThat(user.isLocked()).isTrue();
        verify(sessionRepo).revokeAllByUserId(30L);
    }
}
