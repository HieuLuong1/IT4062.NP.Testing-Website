package vn.soictest.attempt;

import java.math.BigDecimal;
import java.time.Instant;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import vn.soictest.security.UserPrincipal;
import org.springframework.web.server.ResponseStatusException;

/** Nghiệp vụ đọc kết quả tóm tắt để minh họa phân quyền theo từng bản ghi.
 * Không chấm điểm, không sửa bài làm và không trả đáp án đúng/sai. */
@Service
public class AttemptResultService {
    private final AttemptResultRepository repository;

    public AttemptResultService(AttemptResultRepository repository) {
        this.repository = repository;
    }

    /** DTO phản hồi: BigDecimal giữ điểm thập phân, Instant biểu diễn thời điểm.
     * record tự tạo accessor như score(), không cần viết getter/setter thủ công. */
    public record Result(long attemptId, long userId, BigDecimal score, Instant startedAt, Instant endedAt) {}

    public Result get(UserPrincipal user, long attemptId) {
        if (attemptId <= 0) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Mã lượt thi phải là số dương");
        }

        // Optional có dữ liệu -> trả DTO. Rỗng -> tạo exception bằng lambda () -> ...
        // Gộp không tồn tại/không có quyền để không lộ bài của người khác.
        return repository.findVisibleResult(user, attemptId).orElseThrow(() -> new ResponseStatusException(
            HttpStatus.NOT_FOUND, "Không tìm thấy kết quả được phép xem"));
    }
}
