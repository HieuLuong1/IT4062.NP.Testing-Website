package vn.soictest.networkinternal;

import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

/** Internal entry point called by the C server. Add real service calls per message type. */
@RestController
@RequestMapping("/internal/network")
public class NetworkInternalController {
    private final String serviceToken;

    public NetworkInternalController(
            @Value("${soictest.network.service-token:local-dev-only-change-me}") String serviceToken) {
        this.serviceToken = serviceToken;
    }

    @PostMapping("/messages")
    public Map<String, Object> handleMessage(
            @RequestHeader(name = "X-Network-Service-Token", required = false) String token,
            @RequestBody Map<String, Object> message) {
        if (token == null || !token.equals(serviceToken)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid internal service token");
        }

        Object type = message.get("type");
        Map<String, Object> response = new LinkedHashMap<>();
        response.put("version", 1);
        response.put("requestId", message.getOrDefault("requestId", ""));
        response.put("type", "ERROR");
        response.put("code", "NOT_IMPLEMENTED");
        response.put("message", "Business handler is not implemented yet");
        response.put("receivedType", type == null ? "UNKNOWN" : type.toString());
        // TODO: route validated messages to attempt/room services; never trust client-supplied score or role.
        return response;
    }
}
