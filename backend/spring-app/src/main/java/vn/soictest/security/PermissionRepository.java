package vn.soictest.security;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

/** Các bảng nghiệp vụ thi chưa có entity. Chỉ dùng truy vấn đọc tham số tại đây;
 * không viết thêm bộ tài khoản/phiên JDBC song song với JPA hiện có của nhóm. */
@Repository
public class PermissionRepository {
    private final JdbcTemplate jdbc;
    public PermissionRepository(JdbcTemplate jdbc) { this.jdbc = jdbc; }

    public boolean ownsQuestion(Long userId, long id) {
        return exists("SELECT COUNT(*) FROM questions WHERE id=? AND created_by_teacher=?", id, userId);
    }
    public boolean ownsExam(Long userId, long id) {
        return exists("SELECT COUNT(*) FROM exams WHERE id=? AND created_by=?", id, userId);
    }
    public boolean managesRoom(Long userId, long id) {
        return exists("SELECT COUNT(*) FROM teacher_manage_rooms WHERE room_id=? AND teacher_id=?", id, userId);
    }
    public boolean ownsAttempt(Long userId, long id) {
        return exists("SELECT COUNT(*) FROM attempts WHERE id=? AND user_work=?", id, userId);
    }
    public boolean canStartSession(Long userId, long id) {
        // Phải tham gia phòng trước. Đến giờ mới bắt đầu: phần service thi kiểm tra thêm.
        return exists("SELECT COUNT(*) FROM sessions_in_rooms s JOIN user_join_rooms j " +
                      "ON j.room_id=s.belong_to_room WHERE s.id=? AND j.user_id=?", id, userId);
    }
    private boolean exists(String sql, Object... parameters) {
        // Varargs gom giá trị thành mảng cho các dấu ?; dữ liệu không trở thành mã SQL.
        Long count = jdbc.queryForObject(sql, Long.class, parameters);
        return count != null && count > 0;
    }
}
