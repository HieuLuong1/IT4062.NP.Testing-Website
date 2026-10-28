package vn.soictest.auth.repository;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.Optional;
import vn.soictest.auth.entity.StudentProfile;

/** Hồ sơ sinh viên, dùng lại cho đăng ký, MSSV và profile. */
public interface StudentProfileRepository extends JpaRepository<StudentProfile, Long> {
    Optional<StudentProfile> findByStudentCode(String studentCode);
    boolean existsByStudentCode(String studentCode);
}
