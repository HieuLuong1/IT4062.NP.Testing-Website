package vn.soictest.auth.controller;

import jakarta.validation.Valid;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import vn.soictest.auth.dto.AuthDtos.*;
import vn.soictest.auth.entity.User;
import vn.soictest.auth.service.AuthService;

/**
 * =========================================================================================
 * AuthController: Cung cấp RESTful API cho Xác thực và Quản trị Tài khoản
 * =========================================================================================
 *
 * PHÂN CHIA NHÓM ENDPOINT:
 * 1. Public API (/api/v1/auth/register, /api/v1/auth/login):
 *    Ai cũng có thể gọi, không yêu cầu Authorization Header.
 *
 * 2. Authenticated API (/api/v1/auth/logout, /api/v1/auth/me, /api/v1/auth/first-login):
 *    Yêu cầu gửi kèm Header: `Authorization: Bearer <session_token>`.
 *
 * 3. Admin API (/api/v1/admin/*):
 *    Yêu cầu token phải thuộc về người dùng có quyền ADMIN.
 * =========================================================================================
 */
@RestController
@RequestMapping("/api/v1")
public class AuthController {

    private final AuthService authService;

    public AuthController(AuthService authService) {
        this.authService = authService;
    }

    // =====================================================================================
    // 1. PUBLIC ENDPOINTS (Đăng ký & Đăng nhập)
    // =====================================================================================

    /**
     * POST /api/v1/auth/register
     * Đăng ký tài khoản mới (trạng thái ban đầu sẽ là PENDING chờ duyệt).
     */
    @PostMapping("/auth/register")
    public ResponseEntity<UserDto> register(@Valid @RequestBody RegisterRequest req) {
        UserDto created = authService.register(req);
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }

    /**
     * POST /api/v1/auth/login
     * Đăng nhập bằng (Username / Email / MSSV) + Mật khẩu. Trả về Token phiên làm việc.
     */
    @PostMapping("/auth/login")
    public LoginResponse login(@Valid @RequestBody LoginRequest req) {
        return authService.login(req);
    }

    // =====================================================================================
    // 2. AUTHENTICATED ENDPOINTS (Người dùng đã đăng nhập)
    // =====================================================================================

    /**
     * POST /api/v1/auth/logout
     * Đăng xuất: Vô hiệu hóa session token hiện tại trên máy chủ.
     */
    @PostMapping("/auth/logout")
    public Map<String, String> logout(@RequestHeader(value = "Authorization", required = false) String token) {
        authService.logout(token);
        return Map.of("status", "logged_out");
    }

    /**
     * GET /api/v1/auth/me
     * Lấy thông tin cá nhân của phiên đăng nhập hiện tại.
     */
    @GetMapping("/auth/me")
    public UserDto me(@RequestHeader(value = "Authorization", required = false) String token) {
        User user = authService.authenticate(token);
        return authService.toDto(user);
    }

    /**
     * PUT /api/v1/auth/first-login
     * Cập nhật thông tin lần đầu cho Giảng viên (học hàm, học vị, khoa, viện).
     */
    @PutMapping("/auth/first-login")
    public UserDto firstLogin(
            @RequestHeader(value = "Authorization", required = false) String token,
            @Valid @RequestBody FirstLoginProfileRequest req) {
        User user = authService.authenticate(token);
        return authService.updateFirstLogin(user, req);
    }

    // =====================================================================================
    // 3. ADMIN ENDPOINTS (Dành riêng cho Quản trị viên hệ thống)
    // =====================================================================================

    /**
     * GET /api/v1/admin/registrations/pending
     * Xem danh sách các tài khoản đang chờ Admin phê duyệt.
     */
    @GetMapping("/admin/registrations/pending")
    public List<UserDto> getPendingRegistrations(@RequestHeader(value = "Authorization", required = false) String token) {
        requireAdmin(token);
        return authService.getPendingRegistrations();
    }

    /**
     * GET /api/v1/admin/users
     * Xem toàn bộ danh sách người dùng trong hệ thống.
     */
    @GetMapping("/admin/users")
    public List<UserDto> getAllUsers(@RequestHeader(value = "Authorization", required = false) String token) {
        requireAdmin(token);
        return authService.getAllUsers();
    }

    /**
     * POST /api/v1/admin/registrations/{id}/approve
     * Phê duyệt tài khoản -> Chuyển trạng thái sang ACTIVE (có thể đăng nhập).
     */
    @PostMapping("/admin/registrations/{id}/approve")
    public UserDto approveRegistration(
            @RequestHeader(value = "Authorization", required = false) String token,
            @PathVariable Long id) {
        requireAdmin(token);
        return authService.approveRegistration(id, true);
    }

    /**
     * POST /api/v1/admin/registrations/{id}/reject
     * Từ chối đơn đăng ký -> Chuyển trạng thái sang REJECTED.
     */
    @PostMapping("/admin/registrations/{id}/reject")
    public UserDto rejectRegistration(
            @RequestHeader(value = "Authorization", required = false) String token,
            @PathVariable Long id) {
        requireAdmin(token);
        return authService.approveRegistration(id, false);
    }

    /**
     * PATCH /api/v1/admin/users/{id}/lock
     * Khóa hoặc Mở khóa tài khoản:
     * Khi khóa: Thu hồi tức thì toàn bộ phiên đăng nhập của người dùng.
     */
    @PatchMapping("/admin/users/{id}/lock")
    public UserDto lockUser(
            @RequestHeader(value = "Authorization", required = false) String token,
            @PathVariable Long id,
            @Valid @RequestBody LockUserRequest req) {
        requireAdmin(token);
        return authService.lockUser(id, req.locked());
    }

    // =====================================================================================
    // HÀM TIỆN ÍCH KIỂM TRA QUYỀN ADMIN
    // =====================================================================================

    private User requireAdmin(String token) {
        User user = authService.authenticate(token);
        if (!"ADMIN".equals(user.getRole())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Yêu cầu quyền Quản trị viên (ADMIN)");
        }
        return user;
    }
}
