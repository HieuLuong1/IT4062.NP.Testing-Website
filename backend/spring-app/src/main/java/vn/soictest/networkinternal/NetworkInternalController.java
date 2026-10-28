package vn.soictest.networkinternal;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import vn.soictest.auth.service.AuthService;
import vn.soictest.security.PermissionService;
import vn.soictest.security.UserPrincipal;

/** =====================================================================================
 * API nội bộ từ C: service token xác minh dịch vụ, user token xác minh người dùng.
 * Không tin userId/role client khai và không dùng service token thay user token.
 * ===================================================================================== */
@RestController
@RequestMapping("/internal/network")
public class NetworkInternalController {
    private static final Set<String> EXAM_TYPES = Set.of(
        "START_ATTEMPT", "ANSWER_UPDATE", "SUBMIT_ATTEMPT", "VIOLATION", "RESUME_ATTEMPT");
    private final String serviceToken;
    private final AuthService auth;
    private final PermissionService permissions;

    public NetworkInternalController(
            @Value("${soictest.network.service-token:local-dev-only-change-me}") String serviceToken,
            AuthService auth, PermissionService permissions) {
        this.serviceToken = serviceToken;
        this.auth = auth;
        this.permissions = permissions;
    }

    @PostMapping("/messages")
    public Map<String, Object> handleMessage(
            @RequestHeader(name = "X-Network-Service-Token", required = false) String supplied,
            @RequestBody Map<String, Object> message) {
        if (supplied == null || !MessageDigest.isEqual(supplied.getBytes(StandardCharsets.UTF_8),
                serviceToken.getBytes(StandardCharsets.UTF_8))) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Service token không hợp lệ");
        }
        if (!(message.get("token") instanceof String token)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Thiếu user token");
        }
        var user = auth.authenticate(token);
        if (!(message.get("type") instanceof String type)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Thiếu loại thông điệp");
        }
        Map<String, Object> response = new LinkedHashMap<>();
        response.put("version", 1);
        response.put("requestId", message.getOrDefault("requestId", ""));
        if (type.equals("AUTH")) {
            response.put("type", "AUTH_SUCCESS");
            response.put("payload", auth.toDto(user));
            return response;
        }
        if (EXAM_TYPES.contains(type)) {
            String key = type.equals("START_ATTEMPT") ? "sessionId" : "attemptId";
            Object payload = message.get("payload");
            Object value = payload instanceof Map<?, ?> fields ? fields.get(key) : null;
            // Jackson đọc số JSON thành Integer/Long. Không nhận số thực hoặc chuỗi số.
            if (!(value instanceof Integer || value instanceof Long) || ((Number) value).longValue() <= 0) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, key + " phải là số nguyên dương");
            }
            permissions.requireExamMessage(UserPrincipal.from(user), type, ((Number) value).longValue());
        }
        // Chỉ hoàn thiện xác thực/quyền: nhóm thi viết service lưu/chấm/nộp sau.
        // Service đó còn kiểm tra giờ, trạng thái, idempotency trong transaction ghi.
        response.put("type", "ERROR");
        response.put("code", "NOT_IMPLEMENTED");
        return response;
    }
}
