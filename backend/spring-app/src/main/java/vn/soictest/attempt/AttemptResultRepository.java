package vn.soictest.attempt;

import java.util.Optional;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import vn.soictest.security.UserPrincipal;

/** Trả kết quả đã lọc quyền ngay trong SQL, không tải bài người khác rồi trả nhầm.
 * user phải là principal server xác minh, không tạo từ userId/role trong body. */
@Repository
public class AttemptResultRepository {
    private final JdbcTemplate jdbc;

    public AttemptResultRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<AttemptResultService.Result> findVisibleResult(UserPrincipal user, long attemptId) {
        /* Điều kiện chung: đúng id và bài đã hoàn thành (status=1).
         * Sau đó cần MỘT trong ba nhánh OR:
         * 1. STUDENT và bài thuộc user đó.
         * 2. ADMIN được xem tóm tắt toàn hệ thống.
         * 3. TEACHER có bản ghi quản lý phòng của kíp thi.
         * EXISTS chỉ hỏi có quan hệ hay không, không cần lấy danh sách quản lý.
         * Dấu ? nhận tham số cuối jdbc.query theo thứ tự từ trái sang phải. */
        var results = jdbc.query("""
            SELECT a.id,a.user_work,a.score,a.start_at,a.end_at FROM attempts a
            JOIN sessions_in_rooms s ON s.id=a.belong_to_session
            WHERE a.id=? AND a.status=1 AND (
              (?='STUDENT' AND a.user_work=?) OR ?='ADMIN' OR
              (?='TEACHER' AND EXISTS (SELECT 1 FROM teacher_manage_rooms m
               WHERE m.room_id=s.belong_to_room AND m.teacher_id=?)))
            """, (rs, row) -> new AttemptResultService.Result(
                rs.getLong("id"), rs.getLong("user_work"), rs.getBigDecimal("score"),
                rs.getTimestamp("start_at").toInstant(),
                rs.getTimestamp("end_at") == null ? null : rs.getTimestamp("end_at").toInstant()),
            attemptId, user.role(), user.id(), user.role(), user.role(), user.id());

        // Không có hàng -> Optional.empty; có hàng -> Optional chứa DTO đầu tiên.
        // JdbcTemplate tự dọn JDBC resources, DTO giữ giá trị độc lập với ResultSet.
        return results.stream().findFirst();
    }
}
