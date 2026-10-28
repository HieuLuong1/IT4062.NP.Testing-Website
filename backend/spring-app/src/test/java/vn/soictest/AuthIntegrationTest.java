package vn.soictest;

import static org.assertj.core.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import java.time.*;
import java.util.*;
import java.util.concurrent.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mindrot.jbcrypt.BCrypt;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import vn.soictest.auth.dto.AuthDtos.LoginRequest;
import vn.soictest.auth.repository.UserRepository;
import vn.soictest.auth.service.AuthService;
import vn.soictest.security.PermissionService;
import vn.soictest.security.UserPrincipal;

/** Test Spring + JPA + filter thật. Không mock repository nên phát hiện lỗi scan/query.
 * Clock giả cho expiry chính xác; concurrency chạy qua transaction Spring thật. */
@SpringBootTest(properties = {
    "spring.datasource.url=jdbc:h2:mem:integration;MODE=PostgreSQL;DB_CLOSE_DELAY=-1",
    "spring.datasource.driver-class-name=org.h2.Driver",
    "spring.datasource.username=sa", "spring.datasource.password=",
    "spring.flyway.enabled=false", "spring.jpa.hibernate.ddl-auto=create-drop"
})
@AutoConfigureMockMvc
@ActiveProfiles("test")
@Import(AuthIntegrationTest.TimeConfig.class)
class AuthIntegrationTest {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @Autowired JdbcTemplate jdbc;
    @Autowired AuthService auth;
    @Autowired UserRepository users;
    @Autowired PermissionService permissions;
    @Autowired MutableClock clock;
    private static final String PASSWORD = "DemoPass123!";
    private static final String HASH = BCrypt.hashpw(PASSWORD, BCrypt.gensalt(10));

    static class MutableClock extends Clock {
        volatile Instant now = Instant.parse("2026-01-01T00:00:00Z");
        public ZoneId getZone() { return ZoneOffset.UTC; }
        public Clock withZone(ZoneId zone) { return this; }
        public Instant instant() { return now; }
    }
    @TestConfiguration
    static class TimeConfig { @Bean @Primary MutableClock testClock() { return new MutableClock(); } }

    @BeforeEach void fixtures() {
        // Chỉ dùng H2 RAM; ID cao tránh xung đột sequence khi test đăng ký mới.
        jdbc.update("DELETE FROM user_sessions"); jdbc.update("DELETE FROM students");
        jdbc.update("DELETE FROM teachers"); jdbc.update("DELETE FROM users");
        for (String table : List.of("attempts","sessions_in_rooms","teacher_manage_rooms","user_join_rooms","questions","exams")) jdbc.update("DELETE FROM " + table);
        clock.now = clock.now.plusSeconds(120);
        String[] roles = {"ADMIN","TEACHER","STUDENT","STUDENT","TEACHER"};
        for(int i=0;i<roles.length;i++) {
            long id=101+i;
            jdbc.update("INSERT INTO users(id,username,fullname,email,password_hash,role,status,is_locked,created_at,updated_at) " +
                "VALUES (?,?,?,?,?,?,'ACTIVE',false,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)",
                id,"user"+id,"User "+id,"user"+id+"@hust.edu.vn",HASH,roles[i]);
        }
        jdbc.update("INSERT INTO students(studentid,student_code) VALUES (103,'20235706')");
        jdbc.update("INSERT INTO sessions_in_rooms VALUES (1,1)");
        jdbc.update("INSERT INTO teacher_manage_rooms VALUES (102,1)");
        jdbc.update("INSERT INTO user_join_rooms VALUES (103,1)");
        jdbc.update("INSERT INTO questions VALUES (1,102)");
        jdbc.update("INSERT INTO exams VALUES (1,102)");
        jdbc.update("INSERT INTO attempts VALUES (1,103,1,1,10,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)");
    }
    private String login(String name) throws Exception {
        String response=mvc.perform(post("/api/v1/auth/login").contentType("application/json")
            .content(mapper.writeValueAsString(Map.of("usernameOrEmail",name,"password",PASSWORD))))
            .andExpect(status().isOk()).andExpect(jsonPath("expiresAt").exists())
            .andReturn().getResponse().getContentAsString();
        return mapper.readTree(response).path("token").asText();
    }
    private String bearer(String token) { return "Bearer " + token; }

    @Test void loginIdentifiersAndSingleSession() throws Exception {
        String first=login("user103");
        String second=login("USER103@HUST.EDU.VN");
        mvc.perform(get("/api/v1/auth/me").header("Authorization",bearer(first))).andExpect(status().isUnauthorized());
        String third=login("20235706");
        mvc.perform(get("/api/v1/auth/me").header("Authorization",bearer(second))).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/v1/auth/me").header("Authorization",bearer(third)))
            .andExpect(status().isOk()).andExpect(jsonPath("id").value(103)).andExpect(jsonPath("passwordHash").doesNotExist());
        assertThat(jdbc.queryForList("SELECT token_hash FROM user_sessions",String.class)).doesNotContain(third);
    }
    @Test void pendingRejectedLockedAndWrongCredentials() throws Exception {
        for(String state:List.of("PENDING","REJECTED")) {
            jdbc.update("UPDATE users SET status=? WHERE id=103",state);
            mvc.perform(post("/api/v1/auth/login").contentType("application/json")
                .content(mapper.writeValueAsString(Map.of("usernameOrEmail","user103","password",PASSWORD))))
                .andExpect(status().isForbidden());
        }
        jdbc.update("UPDATE users SET status='ACTIVE',is_locked=true WHERE id=103");
        mvc.perform(post("/api/v1/auth/login").contentType("application/json")
            .content(mapper.writeValueAsString(Map.of("usernameOrEmail","user103","password",PASSWORD)))).andExpect(status().isForbidden());
        for(String name:List.of("user103","missing","' OR 1=1 --")) {
            mvc.perform(post("/api/v1/auth/login").contentType("application/json")
                .content(mapper.writeValueAsString(Map.of("usernameOrEmail",name,"password","wrong")))).andExpect(status().isUnauthorized());
        }
    }
    @Test void registrationApprovalAndRejectFlow() throws Exception {
        String body=mapper.writeValueAsString(Map.of("fullname","New Student","email","test245678@sis.hust.edu.vn","password",PASSWORD,"role","STUDENT"));
        String response=mvc.perform(post("/api/v1/auth/register").contentType("application/json").content(body))
            .andExpect(status().isCreated()).andExpect(jsonPath("status").value("PENDING"))
            .andExpect(jsonPath("studentCode").value("20245678")).andReturn().getResponse().getContentAsString();
        long id=mapper.readTree(response).path("id").asLong();
        mvc.perform(post("/api/v1/auth/login").contentType("application/json")
            .content(mapper.writeValueAsString(Map.of("usernameOrEmail","20245678","password",PASSWORD)))).andExpect(status().isForbidden());
        String admin=login("user101");
        mvc.perform(post("/api/v1/admin/registrations/"+id+"/approve").header("Authorization",bearer(admin)))
            .andExpect(status().isOk()).andExpect(jsonPath("status").value("ACTIVE"));
        String token=login("20245678");
        mvc.perform(get("/api/v1/auth/me").header("Authorization",bearer(token))).andExpect(status().isOk());
        mvc.perform(post("/api/v1/admin/registrations/"+id+"/reject").header("Authorization",bearer(admin))).andExpect(status().isOk());
        mvc.perform(get("/api/v1/auth/me").header("Authorization",bearer(token))).andExpect(status().isUnauthorized());
        mvc.perform(post("/api/v1/auth/register").contentType("application/json").content(body)).andExpect(status().isConflict());
    }
    @Test void roleAndResourcePermissions() throws Exception {
        String student=login("user103");
        mvc.perform(get("/api/v1/admin/users").header("Authorization",bearer(student))).andExpect(status().isForbidden());
        mvc.perform(get("/api/v1/attempts/1/result").header("Authorization",bearer(student)))
            .andExpect(status().isOk()).andExpect(jsonPath("answers").doesNotExist());
        for(String name:List.of("user104","user105")) {
            mvc.perform(get("/api/v1/attempts/1/result").header("Authorization",bearer(login(name))))
                .andExpect(status().isNotFound());
        }
        mvc.perform(get("/api/v1/attempts/1/result").header("Authorization",bearer(login("user102"))))
            .andExpect(status().isOk());
        assertThat(permissions.ownsQuestion(new UserPrincipal(102L,"t","TEACHER"),1)).isTrue();
        assertThat(permissions.ownsExam(new UserPrincipal(105L,"t","TEACHER"),1)).isFalse();
        assertThat(permissions.managesRoom(new UserPrincipal(102L,"t","TEACHER"),1)).isTrue();
    }
    @Test void expiryLogoutAndStaleLoginHeader() throws Exception {
        String token=login("user103");
        mvc.perform(get("/api/v1/auth/me").header("Authorization","bearer "+token)).andExpect(status().isOk());
        clock.now=clock.now.plusSeconds(60);
        mvc.perform(get("/api/v1/auth/me").header("Authorization",bearer(token))).andExpect(status().isUnauthorized());
        token=login("user103");
        mvc.perform(post("/api/v1/auth/logout").header("Authorization",bearer(token))).andExpect(status().isOk());
        mvc.perform(get("/api/v1/auth/me").header("Authorization",bearer(token))).andExpect(status().isUnauthorized());
        mvc.perform(post("/api/v1/auth/login").header("Authorization",bearer(token)).contentType("application/json")
            .content(mapper.writeValueAsString(Map.of("usernameOrEmail","user103","password",PASSWORD)))).andExpect(status().isOk());
    }
    @Test void adminLockRevokesAndRoleChangesTakeEffect() throws Exception {
        String student=login("user103"),admin=login("user101");
        jdbc.update("UPDATE users SET role='ADMIN' WHERE id=103");
        mvc.perform(get("/api/v1/admin/users").header("Authorization",bearer(student))).andExpect(status().isOk());
        jdbc.update("UPDATE users SET role='STUDENT' WHERE id=103");
        mvc.perform(patch("/api/v1/admin/users/103/lock").header("Authorization",bearer(admin))
            .contentType("application/json").content("{\"locked\":true}")).andExpect(status().isOk());
        mvc.perform(get("/api/v1/auth/me").header("Authorization",bearer(student))).andExpect(status().isUnauthorized());
        jdbc.update("UPDATE users SET is_locked=false WHERE id=103");
        mvc.perform(get("/api/v1/auth/me").header("Authorization",bearer(student))).andExpect(status().isUnauthorized());
    }
    @Test void simultaneousLoginsLeaveOneSession() throws Exception {
        ExecutorService pool=Executors.newFixedThreadPool(2);
        CountDownLatch start=new CountDownLatch(1);
        Callable<String> task=()->{start.await();return auth.login(new LoginRequest("user103",PASSWORD)).token();};
        try {
            Future<String> first=pool.submit(task),second=pool.submit(task);start.countDown();
            String a=first.get(10,TimeUnit.SECONDS),b=second.get(10,TimeUnit.SECONDS);
            assertThat(a).isNotEqualTo(b);
            assertThat(jdbc.queryForObject("SELECT COUNT(*) FROM user_sessions WHERE user_id=103 AND revoked=false",Long.class)).isEqualTo(1);
        } finally {pool.shutdownNow();}
    }
    @Test void invalidTokensInputAndUndeclaredRoutes() throws Exception {
        mvc.perform(get("/api/v1/auth/me")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/v1/auth/me").header("Authorization","Bearer fake")).andExpect(status().isUnauthorized());
        mvc.perform(post("/api/v1/auth/login").contentType("application/json")
            .content(mapper.writeValueAsString(Map.of("usernameOrEmail","user103","password","ế".repeat(30)))))
            .andExpect(status().isBadRequest());
        String token=login("user103");
        mvc.perform(get("/api/v1/undeclared").header("Authorization",bearer(token))).andExpect(status().isForbidden());
        mvc.perform(get("/api/v1/attempts/abc/result").header("Authorization",bearer(token))).andExpect(status().isBadRequest());
    }
    @Test void loginRateLimitResetsAfterWindow() throws Exception {
        for(int i=0;i<20;i++) {
            mvc.perform(post("/api/v1/auth/login").contentType("application/json")
                .content("{\"usernameOrEmail\":\"missing\",\"password\":\"wrong\"}"))
                .andExpect(status().isUnauthorized());
        }
        mvc.perform(post("/api/v1/auth/login").contentType("application/json")
            .content("{\"usernameOrEmail\":\"missing\",\"password\":\"wrong\"}"))
            .andExpect(status().isTooManyRequests());
        clock.now=clock.now.plusSeconds(30);
        login("user103");
    }
    @Test void teacherFirstLoginKeepsRoleAndUpdatesOwnProfile() throws Exception {
        String teacher=login("user102");
        mvc.perform(put("/api/v1/auth/first-login").header("Authorization",bearer(teacher))
            .contentType("application/json").content("{\"fullname\":\"Teacher Updated\",\"cccd\":\"001000000001\",\"major\":\"CS\",\"department\":\"Network\"}"))
            .andExpect(status().isOk()).andExpect(jsonPath("role").value("TEACHER"))
            .andExpect(jsonPath("major").value("CS"));
        mvc.perform(put("/api/v1/auth/first-login").header("Authorization",bearer(login("user103")))
            .contentType("application/json").content("{\"fullname\":\"Fake\",\"cccd\":\"001000000002\"}"))
            .andExpect(status().isForbidden());
    }
    @Test void internalRequiresBothTokensAndChecksOwner() throws Exception {
        String token=login("user103");
        String body=mapper.writeValueAsString(Map.of("type","AUTH","token",token));
        mvc.perform(post("/internal/network/messages").contentType("application/json").content(body)).andExpect(status().isUnauthorized());
        mvc.perform(post("/internal/network/messages").header("X-Network-Service-Token","test-service-token")
            .contentType("application/json").content(body)).andExpect(status().isOk()).andExpect(jsonPath("type").value("AUTH_SUCCESS"));
        String other=login("user104");
        body=mapper.writeValueAsString(Map.of("type","ANSWER_UPDATE","token",other,"payload",Map.of("attemptId",1)));
        mvc.perform(post("/internal/network/messages").header("X-Network-Service-Token","test-service-token")
            .contentType("application/json").content(body)).andExpect(status().isForbidden());
        body=mapper.writeValueAsString(Map.of("type","START_ATTEMPT","token",token,"payload",Map.of("sessionId",1)));
        mvc.perform(post("/internal/network/messages").header("X-Network-Service-Token","test-service-token")
            .contentType("application/json").content(body)).andExpect(status().isOk()).andExpect(jsonPath("code").value("NOT_IMPLEMENTED"));
    }
}
