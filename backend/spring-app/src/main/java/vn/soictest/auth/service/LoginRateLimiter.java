package vn.soictest.auth.service;

import java.time.Clock;
import java.time.Instant;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

/** =====================================================================================
 * Giới hạn LOGIN theo cửa sổ thời gian cố định: 20 lượt / 30 giây / Java instance.
 * Bộ đếm nhỏ, dễ demo; không coi đây là cơ chế chống DoS hoàn chỉnh.
 * ===================================================================================== */
@Component
public class LoginRateLimiter {
    private final Clock clock;
    private Instant start = Instant.EPOCH;
    private int count;

    public LoginRateLimiter(Clock clock) { this.clock = clock; }

    /** synchronized chỉ khóa cập nhật counter, không khóa thao tác BCrypt/database. */
    public synchronized void check() {
        Instant now = clock.instant();
        if (!now.isBefore(start.plusSeconds(30))) {
            start = now;
            count = 0;
        }
        if (count >= 20) throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "Thử lại sau");
        count++;
    }
}
