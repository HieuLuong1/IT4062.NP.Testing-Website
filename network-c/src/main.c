#include "soictest/config.h"
#include "soictest/network_server.h"
#include <curl/curl.h>
#include <stdio.h>

int main(void) {
    const struct app_config config = load_config();
    if (curl_global_init(CURL_GLOBAL_DEFAULT) != CURLE_OK) {
        fprintf(stderr, "Could not initialize libcurl\n");
        return 1;
    }
    return run_network_server(config.port);
}
