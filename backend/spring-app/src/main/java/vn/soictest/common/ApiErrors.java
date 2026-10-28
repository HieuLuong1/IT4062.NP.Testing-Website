package vn.soictest.common;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Map;
import org.springframework.dao.DataAccessException;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.server.ResponseStatusException;

/** Định dạng lỗi chung cho REST/filter: không trả SQL, password hay stacktrace.
 * Validation có thể chứa giá trị password, vì thế không trả binding error gốc. */
@RestControllerAdvice
public class ApiErrors {
    @ExceptionHandler(ResponseStatusException.class)
    public ResponseEntity<?> business(ResponseStatusException error) {
        return ResponseEntity.status(error.getStatusCode()).body(body(
            "REQUEST_REJECTED", error.getReason() == null ? "Yêu cầu bị từ chối" : error.getReason()));
    }
    @ExceptionHandler({MethodArgumentNotValidException.class, HttpMessageNotReadableException.class,
                       MethodArgumentTypeMismatchException.class})
    public ResponseEntity<?> invalid(Exception error) {
        return ResponseEntity.badRequest().body(body("INVALID_INPUT", "Dữ liệu không hợp lệ"));
    }
    @ExceptionHandler(DataIntegrityViolationException.class)
    public ResponseEntity<?> conflict(DataIntegrityViolationException error) {
        // Ví dụ hai đăng ký cùng email đến đồng thời: constraint DB quyết định cuối.
        return ResponseEntity.status(409).body(body("DATA_CONFLICT", "Dữ liệu trùng hoặc không hợp lệ"));
    }
    @ExceptionHandler(DataAccessException.class)
    public ResponseEntity<?> unavailable(DataAccessException error) {
        return ResponseEntity.status(503).body(body("DATABASE_UNAVAILABLE", "Không thể truy cập dữ liệu"));
    }
    public static Map<String, String> body(String code, String message) {
        return Map.of("code", code, "message", message);
    }
    public static void write(HttpServletResponse response, ObjectMapper mapper, int status,
                             String code, String message) throws IOException {
        response.setStatus(status);
        response.setContentType("application/json");
        response.setCharacterEncoding("UTF-8");
        mapper.writeValue(response.getOutputStream(), body(code, message));
    }
}
