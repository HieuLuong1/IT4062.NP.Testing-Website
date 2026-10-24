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

@RestController
@RequestMapping("/api/v1")
public class AuthController {

    private final AuthService authService;

    public AuthController(AuthService authService) {
        this.authService = authService;
    }

    // --- 1. Public Auth Endpoints ---

    @PostMapping("/auth/register")
    public ResponseEntity<UserDto> register(@Valid @RequestBody RegisterRequest req) {
        UserDto created = authService.register(req);
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }

    @PostMapping("/auth/login")
    public LoginResponse login(@Valid @RequestBody LoginRequest req) {
        return authService.login(req);
    }

    // --- 2. Authenticated User Endpoints ---

    @PostMapping("/auth/logout")
    public Map<String, String> logout(@RequestHeader(value = "Authorization", required = false) String token) {
        authService.logout(token);
        return Map.of("status", "logged_out");
    }

    @GetMapping("/auth/me")
    public UserDto me(@RequestHeader(value = "Authorization", required = false) String token) {
        User user = authService.validateToken(token);
        return authService.toDto(user);
    }

    @PutMapping("/auth/first-login")
    public UserDto firstLogin(
            @RequestHeader(value = "Authorization", required = false) String token,
            @Valid @RequestBody FirstLoginProfileRequest req) {
        User user = authService.validateToken(token);
        return authService.updateFirstLogin(user, req);
    }

    // --- 3. Admin Management & Approval Endpoints ---

    @GetMapping("/admin/registrations/pending")
    public List<UserDto> getPendingRegistrations(@RequestHeader(value = "Authorization", required = false) String token) {
        requireAdmin(token);
        return authService.getPendingRegistrations();
    }

    @GetMapping("/admin/users")
    public List<UserDto> getAllUsers(@RequestHeader(value = "Authorization", required = false) String token) {
        requireAdmin(token);
        return authService.getAllUsers();
    }

    @PostMapping("/admin/registrations/{id}/approve")
    public UserDto approveRegistration(
            @RequestHeader(value = "Authorization", required = false) String token,
            @PathVariable Long id) {
        requireAdmin(token);
        return authService.approveRegistration(id, true);
    }

    @PostMapping("/admin/registrations/{id}/reject")
    public UserDto rejectRegistration(
            @RequestHeader(value = "Authorization", required = false) String token,
            @PathVariable Long id) {
        requireAdmin(token);
        return authService.approveRegistration(id, false);
    }

    @PatchMapping("/admin/users/{id}/lock")
    public UserDto lockUser(
            @RequestHeader(value = "Authorization", required = false) String token,
            @PathVariable Long id,
            @Valid @RequestBody LockUserRequest req) {
        User admin = requireAdmin(token);
        return authService.setLockUser(admin.getId(), id, req.locked());
    }

    private User requireAdmin(String token) {
        User user = authService.validateToken(token);
        if (!"ADMIN".equals(user.getRole())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Yêu cầu quyền Quản trị viên (ADMIN)");
        }
        return user;
    }
}

