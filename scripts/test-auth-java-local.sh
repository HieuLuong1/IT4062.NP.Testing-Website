#!/usr/bin/env bash
# Test Spring Boot bằng H2 rồi PostgreSQL tạm. Không dùng DB/volume hiện tại.
# Cần JDK 21, Maven, PostgreSQL (initdb/pg_ctl/psql), rg trong PATH.
set -euo pipefail
umask 077
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# Maven có thể đã được Maven Wrapper tải về, dù terminal chưa có lệnh mvn.
# Ưu tiên MAVEN_CMD người dùng chỉ định, sau đó PATH, cuối cùng cache wrapper.
if [ -z "${MAVEN_CMD:-}" ]; then
    if command -v mvn >/dev/null 2>&1; then
        MAVEN_CMD="$(command -v mvn)"
    else
        for candidate in "$HOME"/.m2/wrapper/dists/apache-maven-*/*/bin/mvn; do
            if [ -x "$candidate" ]; then MAVEN_CMD="$candidate"; fi
        done
    fi
fi
if [ -z "${MAVEN_CMD:-}" ] || ! command -v "$MAVEN_CMD" >/dev/null 2>&1; then
    printf '%s\n' 'Không tìm thấy Maven. macOS: brew install maven' >&2
    printf '%s\n' 'Hoặc đặt MAVEN_CMD=/duong/dan/bin/mvn rồi chạy lại.' >&2
    exit 1
fi

# Maven/test dùng JDK 21 của project nếu người dùng chưa chọn JAVA_HOME.
# Tôn trọng JAVA_HOME có sẵn; không sửa cấu hình shell của người dùng.
if [ -z "${JAVA_HOME:-}" ] && [ "$(uname -s)" = Darwin ]; then
    for candidate in /usr/local/opt/openjdk@21 /opt/homebrew/opt/openjdk@21; do
        if [ -x "$candidate/bin/java" ]; then export JAVA_HOME="$candidate"; fi
    done
    if [ -z "${JAVA_HOME:-}" ]; then
        JAVA_HOME="$(/usr/libexec/java_home -v 21 2>/dev/null || true)"
        if [ -n "$JAVA_HOME" ]; then export JAVA_HOME; fi
    fi
fi
if [ -n "${JAVA_HOME:-}" ]; then export PATH="$JAVA_HOME/bin:$PATH"; fi
for tool in java initdb pg_ctl psql rg cmake; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        printf 'Thiếu công cụ: %s. Xem docs/auth-java-guide.md, mục 7 và 11.\n' "$tool" >&2
        exit 1
    fi
done
printf '[TEST] Maven: %s\n' "$MAVEN_CMD"
TEST_WORK="$(mktemp -d /private/tmp/soictest-java-auth.XXXXXX)"
TEST_DB_PORT="${AUTH_TEST_DB_PORT:-19432}"
TEST_HTTP_PORT="${AUTH_TEST_HTTP_PORT:-18080}"
DB_STARTED=0
JAVA_PID=""
C_PID=""
cleanup() {
    if [ -n "$JAVA_PID" ]; then
        kill "$JAVA_PID" 2>/dev/null || true
        wait "$JAVA_PID" 2>/dev/null || true
    fi
    if [ -n "$C_PID" ]; then
        kill "$C_PID" 2>/dev/null || true
        wait "$C_PID" 2>/dev/null || true
    fi
    if [ "$DB_STARTED" = 1 ]; then pg_ctl -D "$TEST_WORK/db" -m fast -w stop >/dev/null; fi
    rm -rf "$TEST_WORK"
}
trap cleanup EXIT
"$MAVEN_CMD" -B -q -f "$PROJECT_ROOT/backend/spring-app/pom.xml" package >"$TEST_WORK/maven.log" 2>&1 || {
    tail -100 "$TEST_WORK/maven.log"; exit 1;
}
printf '%s\n' 'PASS: Spring Boot tests + package'
initdb -D "$TEST_WORK/db" -A trust -U auth_test --no-locale -E UTF8 >"$TEST_WORK/init.log" 2>&1 || {
    cat "$TEST_WORK/init.log"; exit 1;
}
pg_ctl -D "$TEST_WORK/db" -l "$TEST_WORK/postgres.log" \
    -o "-p $TEST_DB_PORT -k $TEST_WORK -h 127.0.0.1" -w start || {
    cat "$TEST_WORK/postgres.log"; exit 1;
}
DB_STARTED=1
export DB_HOST=127.0.0.1 DB_PORT="$TEST_DB_PORT" DB_NAME=postgres DB_USER=auth_test DB_PASSWORD=''
# Ép datasource tạm, không để SPRING_DATASOURCE_* của shell trỏ nhầm DB hiện có.
export SPRING_DATASOURCE_URL="jdbc:postgresql://127.0.0.1:$TEST_DB_PORT/postgres"
export SPRING_DATASOURCE_USERNAME=auth_test SPRING_DATASOURCE_PASSWORD=''
export SPRING_DATASOURCE_DRIVER_CLASS_NAME=org.postgresql.Driver
export SPRING_PROFILES_ACTIVE=''
export FRONTEND_ORIGIN=http://localhost:5173 NETWORK_HOST=127.0.0.1
export SERVER_PORT="$TEST_HTTP_PORT" NETWORK_SERVICE_TOKEN=test-service-token
export AUTH_TEST_TCP_PORT="${AUTH_TEST_TCP_PORT:-19091}"
export BACKEND_INTERNAL_BASE_URL="http://127.0.0.1:$TEST_HTTP_PORT/internal/network"
# Chạy C thật để kiểm tra chuỗi WebSocket -> TCP -> HTTP internal.
cmake -S "$PROJECT_ROOT/network-c" -B "$PROJECT_ROOT/network-c/build" >"$TEST_WORK/cmake.log" 2>&1
cmake --build "$PROJECT_ROOT/network-c/build" >>"$TEST_WORK/cmake.log" 2>&1
"$PROJECT_ROOT/network-c/build/soictest-network-server" "$AUTH_TEST_TCP_PORT" >"$TEST_WORK/c.log" 2>&1 &
C_PID=$!
for ((i=0;i<100;i++)); do
    if rg -q 'listening on port' "$TEST_WORK/c.log"; then break; fi
    if ! kill -0 "$C_PID" 2>/dev/null; then cat "$TEST_WORK/c.log"; exit 1; fi
    sleep 0.1
done
export NETWORK_PORT="$AUTH_TEST_TCP_PORT"
start_java() {
    AUTH_SESSION_TTL_SECONDS="$1" java -jar "$PROJECT_ROOT/backend/spring-app/target/soictest-backend-0.1.0-SNAPSHOT.jar" >"$TEST_WORK/java.log" 2>&1 &
    JAVA_PID=$!
    for ((i=0;i<300;i++)); do
        if rg -q 'Started SoictestApplication' "$TEST_WORK/java.log"; then return; fi
        if ! kill -0 "$JAVA_PID" 2>/dev/null; then tail -100 "$TEST_WORK/java.log"; return 1; fi
        sleep 0.1
    done
    tail -100 "$TEST_WORK/java.log"; return 1
}
stop_java() {
    kill "$JAVA_PID"; wait "$JAVA_PID" 2>/dev/null || true; JAVA_PID=""
}
# Flyway của ứng dụng tự nạp V1,V2,V3 vào DB rỗng, không chạy SQL schema bằng tay.
# Kiểm tra nâng cấp dữ liệu phiên cũ trên một DB riêng trong cluster tạm.
psql -X -h 127.0.0.1 -p "$TEST_DB_PORT" -U auth_test -d postgres -v ON_ERROR_STOP=1 -c 'CREATE DATABASE migration_check' >/dev/null
for migration in V1__initial_schema.sql V2__seed_demo_data.sql V3__user_approval_and_sessions.sql V4__add_student_code_to_students.sql; do
    psql -X -h 127.0.0.1 -p "$TEST_DB_PORT" -U auth_test -d migration_check -v ON_ERROR_STOP=1 \
        -f "$PROJECT_ROOT/backend/spring-app/src/main/resources/db/migration/$migration" >/dev/null
done
psql -X -h 127.0.0.1 -p "$TEST_DB_PORT" -U auth_test -d migration_check -v ON_ERROR_STOP=1 \
    -c "INSERT INTO user_sessions(session_token,user_id,expires_at) VALUES (repeat('a',64),3,CURRENT_TIMESTAMP+INTERVAL '1 day')" >/dev/null
psql -X -h 127.0.0.1 -p "$TEST_DB_PORT" -U auth_test -d migration_check -v ON_ERROR_STOP=1 \
    -f "$PROJECT_ROOT/backend/spring-app/src/main/resources/db/migration/V5__hash_session_tokens.sql" >/dev/null
MIGRATED="$(psql -X -At -h 127.0.0.1 -p "$TEST_DB_PORT" -U auth_test -d migration_check \
    -c "SELECT count(*) FROM user_sessions WHERE length(token_hash)=64 AND revoked=false")"
[ "$MIGRATED" = 1 ] || { printf '%s\n' 'FAIL: legacy session migration'; exit 1; }
printf '%s\n' 'PASS: V5 preserves legacy active session as hash'
start_java 120
psql -X -h 127.0.0.1 -p "$TEST_DB_PORT" -U auth_test -d postgres -v ON_ERROR_STOP=1 \
    -f "$PROJECT_ROOT/database/seeds/auth_demo_passwords.sql" >/dev/null
java -cp "$PROJECT_ROOT/backend/spring-app/target/test-classes" vn.soictest.AuthHttpSmoke \
    "http://127.0.0.1:$TEST_HTTP_PORT" "$TEST_WORK/token" normal
stop_java
start_java 120
java -cp "$PROJECT_ROOT/backend/spring-app/target/test-classes" vn.soictest.AuthHttpSmoke \
    "http://127.0.0.1:$TEST_HTTP_PORT" "$TEST_WORK/token" resume
stop_java
start_java 1
java -cp "$PROJECT_ROOT/backend/spring-app/target/test-classes" vn.soictest.AuthHttpSmoke \
    "http://127.0.0.1:$TEST_HTTP_PORT" "$TEST_WORK/token" expired
printf '%s\n' 'PASS: all auth tests; temporary database will be removed.'
