#ifndef SOICTEST_MESSAGE_H
#define SOICTEST_MESSAGE_H

#include <stddef.h>
#include <json-c/json.h>

#define SOICTEST_PROTOCOL_VERSION 1
#define SOICTEST_MAX_MESSAGE_BYTES (64 * 1024)

/* Parse one complete newline-delimited JSON message. Caller owns the result. */
struct json_object *parse_client_message(const char *data, size_t length);
const char *get_message_type(struct json_object *message);

#endif
