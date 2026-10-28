package vn.soictest.security;

import vn.soictest.auth.entity.User;

/** Danh tính bất biến trong một request. Không giữ passwordHash hoặc CCCD.
 * Không dùng User entity làm principal để tránh vô tình serialize bí mật. */
public record UserPrincipal(Long id, String username, String role) {
    public static UserPrincipal from(User user) {
        return new UserPrincipal(user.getId(), user.getUsername(), user.getRole());
    }
}
