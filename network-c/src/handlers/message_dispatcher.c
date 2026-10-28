#include "soictest/message_dispatcher.h"
#include "soictest/message.h"
#include "soictest/backend_client.h"
#include <stdio.h>
#include <string.h>

static struct json_object *make_error(const char *code, const char *message) {
    struct json_object *response = json_object_new_object();
    if (!response) return NULL;
    json_object_object_add(response, "version", json_object_new_int(SOICTEST_PROTOCOL_VERSION));
    json_object_object_add(response, "type", json_object_new_string("ERROR"));
    json_object_object_add(response, "code", json_object_new_string(code));
    json_object_object_add(response, "message", json_object_new_string(message));
    return response;
}

struct json_object *dispatch_client_message(struct json_object *message) {
    const char *type = get_message_type(message);
    const char *request_json;
    char response_buffer[SOICTEST_MAX_MESSAGE_BYTES + 1];
    struct json_object *response;

    if (!type) return make_error("INVALID_MESSAGE", "Missing message type");
    if (strcmp(type, "HEARTBEAT") == 0) {
        response = json_object_new_object();
        if (!response) return NULL;
        json_object_object_add(response, "version", json_object_new_int(SOICTEST_PROTOCOL_VERSION));
        json_object_object_add(response, "type", json_object_new_string("HEARTBEAT_ACK"));
        struct json_object *request_id = NULL;
        if (json_object_object_get_ex(message, "requestId", &request_id)) {
            json_object_object_add(response, "requestId", json_object_get(request_id));
        }
        return response;
    }

    /* Business messages are delegated to Spring Boot; it owns permissions and data. */
    request_json = json_object_to_json_string_ext(message, JSON_C_TO_STRING_PLAIN);
    if (backend_post_json("/messages", request_json, response_buffer, sizeof(response_buffer)) != 0) {
        return make_error("BACKEND_UNAVAILABLE", "Could not process the request through the backend");
    }
    response = json_tokener_parse(response_buffer);
    if (!response || !json_object_is_type(response, json_type_object)) {
        if (response) json_object_put(response);
        return make_error("INVALID_BACKEND_RESPONSE", "Backend returned an invalid response");
    }
    /* Lỗi REST không có type vẫn phải thành ERROR, không ACK nhầm 401/403. */
    struct json_object *response_type = NULL;
    if (!json_object_object_get_ex(response, "type", &response_type)) {
        json_object_object_add(response, "version", json_object_new_int(SOICTEST_PROTOCOL_VERSION));
        json_object_object_add(response, "type", json_object_new_string("ERROR"));
    }
    struct json_object *request_id = NULL;
    if (json_object_object_get_ex(message, "requestId", &request_id)) {
        json_object_object_add(response, "requestId", json_object_get(request_id));
    }
    return response;
}
