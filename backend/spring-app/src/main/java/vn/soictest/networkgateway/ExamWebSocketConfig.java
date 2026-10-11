package vn.soictest.networkgateway;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.socket.config.annotation.EnableWebSocket;
import org.springframework.web.socket.config.annotation.WebSocketConfigurer;
import org.springframework.web.socket.config.annotation.WebSocketHandlerRegistry;

@Configuration
@EnableWebSocket
public class ExamWebSocketConfig implements WebSocketConfigurer {
    private final ExamWebSocketHandler handler;

    public ExamWebSocketConfig(ExamWebSocketHandler handler) {
        this.handler = handler;
    }

    @Override
    public void registerWebSocketHandlers(WebSocketHandlerRegistry registry) {
        // Local scaffold only. Restrict allowed origins before deploying publicly.
        registry.addHandler(handler, "/ws/exam").setAllowedOriginPatterns("*");
    }
}
