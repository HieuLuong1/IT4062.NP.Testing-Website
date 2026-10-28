package vn.soictest.networkgateway;

import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.socket.config.annotation.EnableWebSocket;
import org.springframework.web.socket.config.annotation.WebSocketConfigurer;
import org.springframework.web.socket.config.annotation.WebSocketHandlerRegistry;

@Configuration
@EnableWebSocket
public class ExamWebSocketConfig implements WebSocketConfigurer {
    private final ExamWebSocketHandler handler;
    private final String origin;

    public ExamWebSocketConfig(ExamWebSocketHandler handler,
            @Value("${soictest.frontend-origin:http://localhost:5173}") String origin) {
        this.origin = origin;
        this.handler = handler;
    }

    @Override
    public void registerWebSocketHandlers(WebSocketHandlerRegistry registry) {
        // Chỉ cho frontend origin đã cấu hình, không chấp nhận wildcard.
        registry.addHandler(handler, "/ws/exam").setAllowedOrigins(origin);
    }
}
