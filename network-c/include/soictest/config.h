#ifndef SOICTEST_CONFIG_H
#define SOICTEST_CONFIG_H

struct app_config {
    int port;
    const char *backend_internal_base_url;
    const char *service_token;
};

struct app_config load_config(void);

#endif
