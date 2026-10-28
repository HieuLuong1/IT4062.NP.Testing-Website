package vn.soictest.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Clock;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import vn.soictest.auth.service.AuthService;
import vn.soictest.common.ApiErrors;

/** =====================================================================================
 * Chính sách HTTP tập trung: public / đã xác thực / đúng role / mặc định từ chối.
 * @EnableMethodSecurity kích hoạt @PreAuthorize ở service, kể cả được gọi từ controller khác.
 * ===================================================================================== */
@Configuration
@EnableMethodSecurity
public class SecurityConfig {
    @Bean
    public Clock clock() { return Clock.systemUTC(); }

    @Bean
    public SecurityFilterChain security(HttpSecurity http, AuthService auth, ObjectMapper mapper) throws Exception {
        return http
            // Dùng header Bearer, không dùng cookie tự động. Nếu chuyển cookie cần bật lại CSRF.
            .csrf(csrf -> csrf.disable()).cors(cors -> {})
            .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .formLogin(form -> form.disable()).httpBasic(basic -> basic.disable()).logout(logout -> logout.disable())
            .authorizeHttpRequests(access -> access
                .requestMatchers(HttpMethod.POST, "/api/v1/auth/register", "/api/v1/auth/login").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/v1/health").permitAll()
                // Controller nội bộ tự kiểm tra service token VÀ user token.
                .requestMatchers(HttpMethod.POST, "/internal/network/messages").permitAll()
                // Browser xác thực bằng message AUTH sau handshake WebSocket.
                .requestMatchers(HttpMethod.GET, "/ws/exam").permitAll()
                .requestMatchers("/api/v1/admin/**").hasRole("ADMIN")
                .requestMatchers(HttpMethod.GET, "/api/v1/auth/me", "/api/v1/attempts/*/result").authenticated()
                .requestMatchers(HttpMethod.POST, "/api/v1/auth/logout").authenticated()
                .requestMatchers(HttpMethod.PUT, "/api/v1/auth/first-login").hasRole("TEACHER")
                .anyRequest().denyAll())
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint((req,res,ex) -> ApiErrors.write(res, mapper, 401, "AUTH_REQUIRED", "Cần đăng nhập"))
                .accessDeniedHandler((req,res,ex) -> ApiErrors.write(res, mapper, 403, "FORBIDDEN", "Không có quyền truy cập")))
            .addFilterBefore(new BearerTokenFilter(auth, mapper), UsernamePasswordAuthenticationFilter.class)
            .build();
    }

    @Bean
    public CorsConfigurationSource corsConfigurationSource(
            @Value("${soictest.frontend-origin:http://localhost:5173}") String origin) {
        var config = new CorsConfiguration();
        config.setAllowedOrigins(List.of(origin));
        config.setAllowedMethods(List.of("GET","POST","PUT","PATCH","OPTIONS"));
        config.setAllowedHeaders(List.of("Authorization","Content-Type"));
        config.setAllowCredentials(false);
        var source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", config);
        return source;
    }
}
