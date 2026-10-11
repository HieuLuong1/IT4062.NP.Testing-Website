#include "soictest/config.h"
#include <stdlib.h>

struct app_config load_config(void) {
    const char *port_text = getenv("NETWORK_PORT");
    const char *backend = getenv("BACKEND_INTERNAL_BASE_URL");
    const char *token = getenv("NETWORK_SERVICE_TOKEN");
    struct app_config config;
    config.port = port_text ? atoi(port_text) : 9090;
    config.backend_internal_base_url = backend ? backend : "http://127.0.0.1:8080/internal/network";
    config.service_token = token ? token : "local-dev-only-change-me";
    return config;
}
