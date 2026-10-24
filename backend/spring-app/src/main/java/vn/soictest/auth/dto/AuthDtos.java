package vn.soictest.auth.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public class AuthDtos {

    public record RegisterRequest(
            @NotBlank(message = "Username không được để trống")
            @Size(min = 3, max = 100, message = "Username phải từ 3 đến 100 ký tự")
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

    public record LoginRequest(
            @NotBlank(message = "Tên đăng nhập hoặc email không được để trống")
            String usernameOrEmail,

            @NotBlank(message = "Mật khẩu không được để trống")
            String password
    ) {}

    public record LoginResponse(
            String token,
            UserDto user
    ) {}

    public record FirstLoginProfileRequest(
            @NotBlank(message = "Họ tên không được để trống")
            String fullname,

            @NotBlank(message = "CCCD không được để trống")
            String cccd,

            String major,
            String department
    ) {}

    public record ApprovalActionRequest(
            @NotBlank(message = "Hành động duyệt không được để trống (APPROVE hoặc REJECT)")
            String action
    ) {}

    public record LockUserRequest(
            @NotNull(message = "Trạng thái locked không được để trống")
            Boolean locked
    ) {}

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
            Integer yearOfStudy
    ) {}
}

