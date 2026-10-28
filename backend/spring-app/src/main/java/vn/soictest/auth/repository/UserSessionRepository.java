package vn.soictest.auth.repository;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.Optional;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import vn.soictest.auth.entity.UserSession;

/** Token gốc chỉ ở client; repository tìm theo SHA-256 token. */
public interface UserSessionRepository extends JpaRepository<UserSession, Long> {
    Optional<UserSession> findByTokenHashAndRevokedFalse(String tokenHash);

    /** Flush thay đổi User trước bulk UPDATE (ví dụ khóa tài khoản).
     * Gọi trong transaction đang giữ khóa user để không đua với login mới. */
    @Modifying(flushAutomatically = true)
    @Query("UPDATE UserSession s SET s.revoked=true WHERE s.userId=:userId AND s.revoked=false")
    int revokeAllByUserId(@Param("userId") Long userId);
}
