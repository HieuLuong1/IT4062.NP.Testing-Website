package vn.soictest.auth.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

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
            String email,

            @NotBlank(message = "Mật khẩu không được để trống")
            @Size(min = 6, max = 100, message = "Mật khẩu phải từ 6 đến 100 ký tự")
            String password,

            @NotNull(message = "Role không được để trống (STUDENT hoặc TEACHER)")
            String role,

            String cccd
    ) {}

    /**
     * Dữ liệu đăng nhập:
     * - `usernameOrEmail`: Người dùng có thể gõ Tên đăng nhập, Email trường, hoặc Mã sinh viên.
     */
    public record LoginRequest(
            @NotBlank(message = "Tên đăng nhập, email hoặc mã sinh viên không được để trống")
            String usernameOrEmail,

            @NotBlank(message = "Mật khẩu không được để trống")
            String password
    ) {}

    /**
     * Kết quả đăng nhập thành công trả về client:
     * - `token`: 32-byte Hex session token.
     * - `user`: Thông tin chi tiết người dùng.
     */
    public record LoginResponse(
            String token,
            UserDto user
    ) {}

    /**
     * Form cập nhật thông tin lần đầu dành cho Giảng viên (học hàm/học vị, khoa/viện...).
     */
    public record FirstLoginProfileRequest(
            @NotBlank(message = "Họ tên không được để trống")
            String fullname,

            @NotBlank(message = "CCCD không được để trống")
            String cccd,

            String major,
            String department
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
