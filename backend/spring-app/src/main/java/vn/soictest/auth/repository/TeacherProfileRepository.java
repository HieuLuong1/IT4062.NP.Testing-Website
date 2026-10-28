package vn.soictest.auth.repository;

import org.springframework.data.jpa.repository.JpaRepository;
import vn.soictest.auth.entity.TeacherProfile;

/** Hồ sơ giảng viên được giữ nguyên theo module đăng ký của nhóm. */
public interface TeacherProfileRepository extends JpaRepository<TeacherProfile, Long> {}
