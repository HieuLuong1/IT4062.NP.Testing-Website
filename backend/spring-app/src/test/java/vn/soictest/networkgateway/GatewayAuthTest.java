package vn.soictest.networkgateway;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;
import java.time.OffsetDateTime;
import java.util.UUID;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.socket.CloseStatus;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketSession;
import vn.soictest.auth.entity.User;
import vn.soictest.auth.service.AuthService;
import vn.soictest.auth.dto.AuthDtos.UserDto;

/** Unit test riêng cho cổng WebSocket. Test toàn tuyến qua C ở AuthHttpSmoke. */
class GatewayAuthTest {
    @Test void authThenRevokedTokenIsRejectedBeforeTcp() throws Exception {
        AuthService auth=mock(AuthService.class);
        User user=new User();user.setId(3L);user.setRole("STUDENT");
        when(auth.authenticate("a".repeat(64))).thenReturn(user);
        when(auth.toDto(user)).thenReturn(new UserDto(3L,"student","Student",null,null,"STUDENT","ACTIVE",false,null,null,null,"20210001"));
        var handler=new ExamWebSocketHandler("127.0.0.1",1,auth,new ObjectMapper());
        WebSocketSession session=mock(WebSocketSession.class);
        when(session.getId()).thenReturn(UUID.randomUUID().toString());when(session.isOpen()).thenReturn(true);
        handler.afterConnectionEstablished(session);
        handler.handleTextMessage(session,new TextMessage("{\"type\":\"AUTH\",\"token\":\""+"a".repeat(64)+"\"}"));
        var capture=ArgumentCaptor.forClass(TextMessage.class);
        verify(session).sendMessage(capture.capture());
        assertThat(capture.getValue().getPayload()).contains("AUTH_SUCCESS").doesNotContain("a".repeat(64));
        when(auth.authenticate("a".repeat(64))).thenThrow(new ResponseStatusException(HttpStatus.UNAUTHORIZED,"revoked"));
        clearInvocations(session);
        handler.handleTextMessage(session,new TextMessage("{\"type\":\"ANSWER_UPDATE\"}"));
        verify(session).sendMessage(capture.capture());
        assertThat(capture.getValue().getPayload()).contains("AUTH_REJECTED");
        handler.afterConnectionClosed(session,CloseStatus.NORMAL);
    }
    @Test void unauthenticatedMessageDoesNotOpenTcp() throws Exception {
        AuthService auth=mock(AuthService.class);
        when(auth.authenticate(null)).thenThrow(new ResponseStatusException(HttpStatus.UNAUTHORIZED,"missing"));
        var handler=new ExamWebSocketHandler("127.0.0.1",1,auth,new ObjectMapper());
        WebSocketSession session=mock(WebSocketSession.class);
        when(session.getId()).thenReturn("unauth");when(session.isOpen()).thenReturn(true);
        handler.afterConnectionEstablished(session);
        handler.handleTextMessage(session,new TextMessage("{\"type\":\"START_ATTEMPT\"}"));
        var capture=ArgumentCaptor.forClass(TextMessage.class);
        verify(session).sendMessage(capture.capture());
        assertThat(capture.getValue().getPayload()).contains("AUTH_REJECTED");
        handler.afterConnectionClosed(session,CloseStatus.NORMAL);
    }
}
