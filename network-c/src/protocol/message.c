#include "soictest/message.h"
#include <string.h>

struct json_object *parse_client_message(const char *data, size_t length) {
    struct json_tokener *tokener;
    struct json_object *object;
    enum json_tokener_error error;
    if (data == NULL || length == 0 || length > SOICTEST_MAX_MESSAGE_BYTES) return NULL;
    tokener = json_tokener_new();
    if (tokener == NULL) return NULL;
    object = json_tokener_parse_ex(tokener, data, (int)length);
    error = json_tokener_get_error(tokener);
    json_tokener_free(tokener);
    if (error != json_tokener_success || object == NULL || !json_object_is_type(object, json_type_object)) {
        if (object) json_object_put(object);
        return NULL;
    }
    return object;
}

const char *get_message_type(struct json_object *message) {
    struct json_object *type_value = NULL;
    if (!message || !json_object_object_get_ex(message, "type", &type_value) ||
        !json_object_is_type(type_value, json_type_string)) return NULL;
    return json_object_get_string(type_value);
}
