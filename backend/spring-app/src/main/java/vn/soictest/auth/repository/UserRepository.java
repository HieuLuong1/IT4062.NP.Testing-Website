package vn.soictest.auth.repository;

import org.springframework.data.jpa.repository.JpaRepository;
import jakarta.persistence.LockModeType;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import vn.soictest.auth.entity.User;

/** Repository top-level để Spring tự quét được. Không gom interface lồng nữa. */
public interface UserRepository extends JpaRepository<User, Long> {
    Optional<User> findByUsername(String username);
    Optional<User> findByEmail(String email);

    /** Chỉ lấy ID trước khi khóa, tránh nạp User cũ vào persistence context.
     * Một chuỗi có thể trùng username của A và email/MSSV của B: trả danh sách
     * để service từ chối trường hợp mơ hồ, không chọn nhầm tài khoản. */
    @Query("SELECT u.id FROM User u LEFT JOIN StudentProfile s ON s.studentId=u.id " +
           "WHERE u.username=:keyword OR LOWER(u.email)=LOWER(:keyword) OR s.studentCode=:keyword")
    List<Long> findLoginIds(@Param("keyword") String keyword);

    /** SELECT FOR UPDATE: mọi login/khóa/duyệt cùng user phải chờ nhau tới commit.
     * Phải gọi bên trong @Transactional; khóa DB vẫn dùng được với nhiều Java instance. */
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("SELECT u FROM User u WHERE u.id=:id")
    Optional<User> findLockedById(@Param("id") Long id);

    boolean existsByUsername(String username);
    boolean existsByEmail(String email);
    boolean existsByCccd(String cccd);
    List<User> findByStatusOrderByIdDesc(String status);
    List<User> findAllByOrderByIdDesc();
}
