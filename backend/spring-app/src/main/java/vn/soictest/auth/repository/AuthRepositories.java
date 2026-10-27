package vn.soictest.auth.repository;

import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import vn.soictest.auth.entity.StudentProfile;
import vn.soictest.auth.entity.TeacherProfile;
import vn.soictest.auth.entity.User;
import vn.soictest.auth.entity.UserSession;

/**
 * Gom nhóm toàn bộ Spring Data JPA Repositories cho module Auth vào 1 file duy nhất.
 */
public interface AuthRepositories {

    interface UserRepository extends JpaRepository<User, Long> {
        Optional<User> findByUsername(String username);
        Optional<User> findByEmail(String email);

        /**
         * Tìm kiếm linh hoạt người dùng qua Username, Email hoặc Mã sinh viên (student_code):
         * Sử dụng LEFT JOIN sang bảng StudentProfile để tìm kiếm trong 1 câu truy vấn duy nhất.
         */
        @Query("SELECT u FROM User u LEFT JOIN StudentProfile s ON s.studentId = u.id WHERE u.username = :keyword OR u.email = :keyword OR s.studentCode = :keyword")
        Optional<User> findByUsernameOrEmail(@Param("keyword") String keyword);

        boolean existsByUsername(String username);
        boolean existsByEmail(String email);
        boolean existsByCccd(String cccd);

        // Lấy danh sách tài khoản theo trạng thái (ví dụ: 'PENDING' để Admin duyệt)
        List<User> findByStatusOrderByIdDesc(String status);
        List<User> findAllByOrderByIdDesc();
    }

    interface UserSessionRepository extends JpaRepository<UserSession, Long> {
        // Tìm session đang hoạt động theo token (chưa bị revoke)
        Optional<UserSession> findBySessionTokenAndRevokedFalse(String sessionToken);

        /**
         * Hủy toàn bộ phiên đang hoạt động của 1 user.
         * Phục vụ: Single Session Policy (đăng nhập máy mới) & Admin cưỡng chế khóa tài khoản.
         */
        @Modifying
        @Query("UPDATE UserSession s SET s.revoked = true WHERE s.userId = :userId AND s.revoked = false")
        int revokeAllByUserId(@Param("userId") Long userId);
    }

    interface TeacherProfileRepository extends JpaRepository<TeacherProfile, Long> {}

    interface StudentProfileRepository extends JpaRepository<StudentProfile, Long> {
        Optional<StudentProfile> findByStudentCode(String studentCode);
        boolean existsByStudentCode(String studentCode);
    }
}
