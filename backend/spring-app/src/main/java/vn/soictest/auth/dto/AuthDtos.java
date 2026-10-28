package vn.soictest.auth.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.time.OffsetDateTime;

/**
 * Tập hợp các DTO (Data Transfer Objects) phục vụ toàn bộ luồng Auth & Quản lý người dùng.
 * Gom nhóm thành các Record tinh gọn trong 1 file theo nguyên tắc KISS & YAGNI.
 */
public class AuthDtos {

    /**
     * Dữ liệu form đăng ký tài khoản mới:
     * - `username`: Tùy chọn (Nếu để trống, sinh viên tự lấy MSSV, giáo viên tự lấy tiền tố email).
     * - `email`: Bắt buộc phải là email trường Bách Khoa (@sis.hust.edu.vn hoặc @hust.edu.vn).
     * - `role`: "STUDENT" hoặc "TEACHER".
     * - `cccd`: Tùy chọn điền lúc đăng ký, dùng xác minh danh tính thi.
     */
    public record RegisterRequest(
            @Size(min = 3, max = 100, message = "Username phải từ 3 đến 100 ký tự nếu cung cấp")
            String username,

            @NotBlank(message = "Họ tên không được để trống")
            @Size(max = 255)
            String fullname,

            @NotBlank(message = "Email trường không được để trống")
            @Size(max = 255) String email,

            @NotBlank(message = "Mật khẩu không được để trống")
            @Size(min = 6, max = 72, message = "Mật khẩu phải từ 6 đến 72 ký tự; tối đa 72 byte UTF-8")
            String password,

            @NotNull(message = "Role không được để trống (STUDENT hoặc TEACHER)")
            String role,

            @Size(max = 20) String cccd
    ) {
        @Override public String toString() { return "RegisterRequest[credentials=REDACTED]"; }
    }

    /**
     * Dữ liệu đăng nhập:
     * - `usernameOrEmail`: Người dùng có thể gõ Tên đăng nhập, Email trường, hoặc Mã sinh viên.
     */
    public record LoginRequest(
            @NotBlank(message = "Tên đăng nhập, email hoặc mã sinh viên không được để trống")
            @Size(max = 255) String usernameOrEmail,

            @NotBlank(message = "Mật khẩu không được để trống")
            @Size(max = 72) String password
    ) {
        @Override public String toString() { return "LoginRequest[credentials=REDACTED]"; }
    }

    /**
     * Kết quả đăng nhập thành công trả về client:
     * - `token`: 32-byte Hex session token.
     * - `user`: Thông tin chi tiết người dùng.
     */
    public record LoginResponse(
            String token,
            UserDto user,
            OffsetDateTime expiresAt
    ) {
        // expiresAt chỉ thêm vào response, không đổi tên token/user mà frontend đang dùng.
        @Override public String toString() { return "LoginResponse[token=REDACTED]"; }
    }

    /**
     * Form cập nhật thông tin lần đầu dành cho Giảng viên (học hàm/học vị, khoa/viện...).
     */
    public record FirstLoginProfileRequest(
            @NotBlank(message = "Họ tên không được để trống")
            @Size(max = 255) String fullname,

            @NotBlank(message = "CCCD không được để trống")
            @Size(max = 20) String cccd,

            @Size(max = 100) String major,
            @Size(max = 100) String department
    ) {}

    /**
     * Yêu cầu khóa hoặc mở khóa tài khoản người dùng từ Admin.
     */
    public record LockUserRequest(
            @NotNull(message = "Trạng thái locked không được để trống")
            Boolean locked
    ) {}

    /**
     * DTO thông tin người dùng công khai gửi về client (đã lược bỏ mật khẩu hash).
     */
    public record UserDto(
            Long id,
            String username,
            String fullname,
            String email,
            String cccd,
            String role,
            String status,
            boolean locked,
            String major,
            String department,
            Integer yearOfStudy,
            String studentCode
    ) {}
}
