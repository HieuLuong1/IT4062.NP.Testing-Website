package vn.soictest.networkgateway;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import vn.soictest.auth.service.AuthService;
import org.springframework.web.server.ResponseStatusException;
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;
import org.springframework.web.socket.CloseStatus;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketSession;
import org.springframework.web.socket.handler.TextWebSocketHandler;

/**
 * Bridge between a browser WebSocket session and one TCP connection to the C server.
 * AUTH được xác minh bởi AuthService trước khi mở TCP tới C.
 * Các cơ chế backpressure/reconnect đầy đủ vẫn thuộc phần tích hợp mạng.
 */
@Component
public class ExamWebSocketHandler extends TextWebSocketHandler {
    private final AuthService auth;
    private final ObjectMapper mapper;
    private final String tcpHost;
    private final int tcpPort;
    private final ConcurrentMap<String, TcpBridge> bridges = new ConcurrentHashMap<>();

    public ExamWebSocketHandler(
            @Value("${soictest.network.host:127.0.0.1}") String tcpHost,
            @Value("${soictest.network.port:9090}") int tcpPort,
            AuthService auth, ObjectMapper mapper) {
        this.auth = auth;
        this.mapper = mapper;
        this.tcpHost = tcpHost;
        this.tcpPort = tcpPort;
    }

    @Override
    public void afterConnectionEstablished(WebSocketSession session) throws Exception {
        TcpBridge bridge = new TcpBridge(session);
        bridges.put(session.getId(), bridge);
    }

    @Override
    protected void handleTextMessage(WebSocketSession session, TextMessage message) throws Exception {
        TcpBridge bridge = bridges.get(session.getId());
        if (bridge == null) {
            session.close(CloseStatus.SERVER_ERROR);
            return;
        }
        // Handshake không thể tự dùng bearer header từ browser. AUTH là bước đầu;
        // mỗi message sau vẫn kiểm tra phiên lại để logout/expiry có hiệu lực.
        String json = message.getPayload();
        if (json.getBytes(StandardCharsets.UTF_8).length > 64 * 1024) {
            session.close(CloseStatus.TOO_BIG_TO_PROCESS);
            return;
        }
        JsonNode parsed;
        try { parsed = mapper.readTree(json); }
        catch (IOException error) { bridge.sendError("INVALID_JSON"); return; }
        if (!(parsed instanceof ObjectNode request) || !request.path("type").isTextual()) {
            bridge.sendError("INVALID_MESSAGE");
            return;
        }
        String token = request.has("token") ? request.path("token").asText("") : bridge.userToken;
        try {
            var user = auth.authenticate(token);
            bridge.userToken = token;
            if (request.path("type").asText().equals("AUTH")) {
                ObjectNode response = mapper.createObjectNode();
                response.put("version", 1);
                response.put("type", "AUTH_SUCCESS");
                if (request.has("requestId")) response.set("requestId", request.get("requestId"));
                response.set("payload", mapper.valueToTree(auth.toDto(user)));
                bridge.sendToBrowser(response.toString());
                return;
            }
            // Không tin token/userId/role client khai; downstream Java xác minh
            // token lần nữa khi C gọi API nội bộ. Không ghi token vào log.
            request.put("token", token);
            if (bridge.socket == null) {
                bridge.open();
                bridge.startReader();
            }
            bridge.sendToC(mapper.writeValueAsString(request));
        } catch (ResponseStatusException error) {
            bridge.userToken = null;
            bridge.sendError("AUTH_REJECTED");
        } catch (DataAccessException error) {
            // DB lỗi không phải lỗi password. Không log request chứa token.
            bridge.sendError("DATABASE_UNAVAILABLE");
        }
    }

    @Override
    public void afterConnectionClosed(WebSocketSession session, CloseStatus status) throws Exception {
        TcpBridge bridge = bridges.remove(session.getId());
        if (bridge != null) bridge.close();
    }

    private final class TcpBridge {
        private final WebSocketSession webSession;
        // Chỉ lưu trong bộ nhớ để chuyển tiếp, không đặt token trong URL/log.
        private String userToken;
        private Socket socket;
        private BufferedReader reader;
        private BufferedWriter writer;
        private final Object writeLock = new Object();

        private TcpBridge(WebSocketSession webSession) {
            this.webSession = webSession;
        }

        private void sendToBrowser(String json) throws IOException {
            // Reader TCP và handler WebSocket có thể cùng gửi: cần khóa cùng session.
            synchronized (webSession) {
                if (webSession.isOpen()) webSession.sendMessage(new TextMessage(json));
            }
        }

        private void sendError(String code) throws IOException {
            ObjectNode error = mapper.createObjectNode();
            error.put("version", 1);
            error.put("type", "ERROR");
            error.put("code", code);
            sendToBrowser(error.toString());
        }

        private void open() throws IOException {
            Socket candidate = new Socket();
            try {
                candidate.connect(new InetSocketAddress(tcpHost, tcpPort), 1500);
                candidate.setKeepAlive(true);
                reader = new BufferedReader(new InputStreamReader(candidate.getInputStream(), StandardCharsets.UTF_8));
                writer = new BufferedWriter(new OutputStreamWriter(candidate.getOutputStream(), StandardCharsets.UTF_8));
                // Chỉ công bố kết nối sau khi đã mở đầy đủ cả luồng đọc/ghi.
                socket = candidate;
            } catch (IOException error) {
                candidate.close(); // Không để rò socket nếu connect/tạo stream thất bại.
                throw error;
            }
        }

        private void sendToC(String json) throws IOException {
            // TCP is a byte stream; newline marks the end of one JSON message.
            if (json.indexOf('\n') >= 0 || json.getBytes(StandardCharsets.UTF_8).length > 64 * 1024) {
                throw new IOException("Invalid message size or embedded newline");
            }
            synchronized (writeLock) {
                writer.write(json);
                writer.write('\n');
                writer.flush();
            }
        }

        private void startReader() {
            Thread readerThread = new Thread(() -> {
                try {
                    String line;
                    while ((line = readLimitedLine(reader, 64 * 1024)) != null) {
                        sendToBrowser(line);
                    }
                } catch (IOException exception) {
                    try {
                        if (webSession.isOpen()) webSession.close(CloseStatus.SERVER_ERROR);
                    } catch (IOException ignored) {
                        // Connection is already failing; nothing else to do in the scaffold.
                    }
                } finally {
                    // EOF bình thường từ C cũng phải kết thúc bridge, không để
                    // browser tưởng đường TCP cũ vẫn dùng được cho message sau.
                    try { close(); } catch (IOException ignored) { }
                    try {
                        if (webSession.isOpen()) webSession.close(CloseStatus.NORMAL);
                    } catch (IOException ignored) { }
                }
            }, "soictest-tcp-reader-" + webSession.getId());
            readerThread.setDaemon(true);
            readerThread.start();
        }

        private String readLimitedLine(BufferedReader source, int maxChars) throws IOException {
            StringBuilder line = new StringBuilder();
            int value;
            while ((value = source.read()) != -1) {
                if (value == '\n') return line.toString();
                if (value != '\r') line.append((char) value);
                if (line.length() > maxChars) throw new IOException("Response too large");
            }
            return line.length() == 0 ? null : line.toString();
        }

        private void close() throws IOException {
            userToken = null;
            if (socket != null) socket.close();
        }
    }
}
