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

public interface AuthRepositories {

    interface UserRepository extends JpaRepository<User, Long> {
        Optional<User> findByUsername(String username);
        Optional<User> findByEmail(String email);

        @Query("SELECT u FROM User u LEFT JOIN StudentProfile s ON s.studentId = u.id WHERE u.username = :keyword OR u.email = :keyword OR s.studentCode = :keyword")
        Optional<User> findByUsernameOrEmail(@Param("keyword") String keyword);

        boolean existsByUsername(String username);
        boolean existsByEmail(String email);
        boolean existsByCccd(String cccd);

        List<User> findByStatusOrderByIdDesc(String status);
        List<User> findAllByOrderByIdDesc();
    }

    interface UserSessionRepository extends JpaRepository<UserSession, Long> {
        Optional<UserSession> findBySessionTokenAndRevokedFalse(String sessionToken);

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
