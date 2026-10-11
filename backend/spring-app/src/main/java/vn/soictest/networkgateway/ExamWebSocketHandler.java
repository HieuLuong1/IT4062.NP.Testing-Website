package vn.soictest.networkgateway;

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
import org.springframework.stereotype.Component;
import org.springframework.web.socket.CloseStatus;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketSession;
import org.springframework.web.socket.handler.TextWebSocketHandler;

/**
 * Bridge between a browser WebSocket session and one TCP connection to the C server.
 * This is a scaffold: add authentication, limits, backpressure and robust error handling
 * before using it beyond local development.
 */
@Component
public class ExamWebSocketHandler extends TextWebSocketHandler {
    private final String tcpHost;
    private final int tcpPort;
    private final ConcurrentMap<String, TcpBridge> bridges = new ConcurrentHashMap<>();

    public ExamWebSocketHandler(
            @Value("${soictest.network.host:127.0.0.1}") String tcpHost,
            @Value("${soictest.network.port:9090}") int tcpPort) {
        this.tcpHost = tcpHost;
        this.tcpPort = tcpPort;
    }

    @Override
    public void afterConnectionEstablished(WebSocketSession session) throws Exception {
        TcpBridge bridge = new TcpBridge(session);
        bridge.open();
        bridges.put(session.getId(), bridge);
        bridge.startReader();
    }

    @Override
    protected void handleTextMessage(WebSocketSession session, TextMessage message) throws Exception {
        TcpBridge bridge = bridges.get(session.getId());
        if (bridge == null) {
            session.close(CloseStatus.SERVER_ERROR);
            return;
        }
        bridge.sendToC(message.getPayload());
    }

    @Override
    public void afterConnectionClosed(WebSocketSession session, CloseStatus status) throws Exception {
        TcpBridge bridge = bridges.remove(session.getId());
        if (bridge != null) bridge.close();
    }

    private final class TcpBridge {
        private final WebSocketSession webSession;
        private Socket socket;
        private BufferedReader reader;
        private BufferedWriter writer;
        private final Object writeLock = new Object();

        private TcpBridge(WebSocketSession webSession) {
            this.webSession = webSession;
        }

        private void open() throws IOException {
            socket = new Socket();
            socket.connect(new InetSocketAddress(tcpHost, tcpPort), 1500);
            socket.setKeepAlive(true);
            reader = new BufferedReader(new InputStreamReader(socket.getInputStream(), StandardCharsets.UTF_8));
            writer = new BufferedWriter(new OutputStreamWriter(socket.getOutputStream(), StandardCharsets.UTF_8));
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
                        if (webSession.isOpen()) webSession.sendMessage(new TextMessage(line));
                    }
                } catch (IOException exception) {
                    try {
                        if (webSession.isOpen()) webSession.close(CloseStatus.SERVER_ERROR);
                    } catch (IOException ignored) {
                        // Connection is already failing; nothing else to do in the scaffold.
                    }
                } finally {
                    try { close(); } catch (IOException ignored) { }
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
            if (socket != null) socket.close();
        }
    }
}
