package vn.soictest.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.List;
import org.springframework.dao.DataAccessException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.server.ResponseStatusException;
import vn.soictest.auth.service.AuthService;
import vn.soictest.common.ApiErrors;

/** Một cổng xác thực dùng chung, tránh mỗi API phải tự nhớ kiểm tra token.
 * Không @Component vì SecurityConfig đã đăng ký đúng một lần trong security chain. */
public class BearerTokenFilter extends OncePerRequestFilter {
    private final AuthService auth;
    private final ObjectMapper mapper;

    public BearerTokenFilter(AuthService auth, ObjectMapper mapper) {
        this.auth = auth;
        this.mapper = mapper;
    }

    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        String path = request.getRequestURI().substring(request.getContextPath().length());
        // Public login/register không bị token cũ hết hạn gửi kèm chặn lại.
        return (request.getMethod().equals("POST") &&
                (path.equals("/api/v1/auth/login") || path.equals("/api/v1/auth/register"))) ||
               (request.getMethod().equals("GET") && path.equals("/api/v1/health"));
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws IOException, ServletException {
        String header = request.getHeader("Authorization");
        if (header == null) {
            // Không tự cho phép: bước authorization sau filter sẽ trả 401 cho route cần login.
            chain.doFilter(request, response);
            return;
        }
        try {
            // REST bắt buộc Bearer; AuthService còn hỗ trợ token thuần cho C/WebSocket.
            if (!header.regionMatches(true, 0, "Bearer ", 0, 7)) {
                throw new ResponseStatusException(org.springframework.http.HttpStatus.UNAUTHORIZED, "Cần Bearer token");
            }
            var user = auth.authenticate(header);
            var principal = UserPrincipal.from(user);
            var authentication = new UsernamePasswordAuthenticationToken(principal, null,
                List.of(new SimpleGrantedAuthority("ROLE_" + principal.role())));
            // SecurityContext thuộc request/thread hiện tại. Spring dọn khi request xong.
            SecurityContextHolder.getContext().setAuthentication(authentication);
        } catch (ResponseStatusException error) {
            ApiErrors.write(response, mapper, error.getStatusCode().value(), "AUTH_REJECTED", error.getReason());
            return;
        } catch (DataAccessException error) {
            ApiErrors.write(response, mapper, 503, "DATABASE_UNAVAILABLE", "Không thể truy cập dữ liệu");
            return;
        }
        chain.doFilter(request, response);
    }
}
