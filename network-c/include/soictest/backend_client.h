#ifndef SOICTEST_BACKEND_CLIENT_H
#define SOICTEST_BACKEND_CLIENT_H

#include <stddef.h>

/* POST JSON to an internal Spring Boot endpoint. Returns 0 on HTTP 2xx/4xx (caller must inspect JSON type/code).
 * This starter interface needs production timeout, TLS and response handling. */
int backend_post_json(const char *path, const char *request_json,
                      char *response_buffer, size_t response_capacity);

#endif
