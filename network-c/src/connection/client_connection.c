#include "soictest/connection.h"
#include "soictest/message.h"
#include "soictest/message_dispatcher.h"
#include <json-c/json.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

static int send_all(int fd, const char *data, size_t length) {
    size_t sent = 0;
    while (sent < length) {
        ssize_t n = send(fd, data + sent, length - sent, MSG_NOSIGNAL);
        if (n <= 0) return -1;
        sent += (size_t)n;
    }
    return 0;
}

static int process_line(int fd, char *line, size_t length) {
    struct json_object *request = parse_client_message(line, length);
    struct json_object *response;
    const char *json;
    size_t json_length;
    int result;

    if (!request) {
        json = "{\"version\":1,\"type\":\"ERROR\",\"code\":\"INVALID_JSON\"}";
        return send_all(fd, json, strlen(json)) || send_all(fd, "\n", 1) ? -1 : 0;
    }
    response = dispatch_client_message(request);
    json_object_put(request);
    if (!response) return -1;
    json = json_object_to_json_string_ext(response, JSON_C_TO_STRING_PLAIN);
    json_length = strlen(json);
    result = send_all(fd, json, json_length);
    if (result == 0) result = send_all(fd, "\n", 1);
    json_object_put(response);
    return result;
}

void *handle_client_connection(void *client_fd_pointer) {
    int fd = *(int *)client_fd_pointer;
    char buffer[SOICTEST_MAX_MESSAGE_BYTES + 1];
    size_t used = 0;
    char incoming[4096];
    free(client_fd_pointer);

    printf("TCP client connected (fd=%d)\n", fd);
    for (;;) {
        ssize_t count = recv(fd, incoming, sizeof(incoming), 0);
        if (count == 0) break;
        if (count < 0) break;
        for (ssize_t i = 0; i < count; i++) {
            char ch = incoming[i];
            if (ch == '\n') {
                if (used > 0 && buffer[used - 1] == '\r') used--;
                if (process_line(fd, buffer, used) != 0) { close(fd); return NULL; }
                used = 0;
            } else {
                if (used >= SOICTEST_MAX_MESSAGE_BYTES) {
                    const char *error = "{\"version\":1,\"type\":\"ERROR\",\"code\":\"MESSAGE_TOO_LARGE\"}\n";
                    (void)send_all(fd, error, strlen(error));
                    close(fd);
                    return NULL;
                }
                buffer[used++] = ch;
            }
        }
    }
    close(fd);
    printf("TCP client disconnected (fd=%d)\n", fd);
    return NULL;
}
