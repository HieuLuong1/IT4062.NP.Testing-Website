package vn.soictest.security;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

/** Role đúng VÀ quan hệ dữ liệu đúng. Dùng principal từ token, không từ body.
 * Các hàm này không thay deadline, trạng thái, chống submit trùng của service thi. */
@Service
public class PermissionService {
    private final PermissionRepository repository;
    public PermissionService(PermissionRepository repository) { this.repository = repository; }

    public boolean ownsQuestion(UserPrincipal user, long id) {
        return user.role().equals("TEACHER") && repository.ownsQuestion(user.id(), id);
    }
    public boolean ownsExam(UserPrincipal user, long id) {
        return user.role().equals("TEACHER") && repository.ownsExam(user.id(), id);
    }
    public boolean managesRoom(UserPrincipal user, long id) {
        return user.role().equals("TEACHER") && repository.managesRoom(user.id(), id);
    }
    public boolean ownsAttempt(UserPrincipal user, long id) {
        return user.role().equals("STUDENT") && repository.ownsAttempt(user.id(), id);
    }
    public void requireExamMessage(UserPrincipal user, String type, long resourceId) {
        boolean allowed = type.equals("START_ATTEMPT")
            ? user.role().equals("STUDENT") && repository.canStartSession(user.id(), resourceId)
            : ownsAttempt(user, resourceId);
        if (!allowed) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Không được thao tác dữ liệu thi này");
    }
}
