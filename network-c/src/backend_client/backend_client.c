#include "soictest/backend_client.h"
#include "soictest/config.h"
#include <curl/curl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct response_sink { char *buffer; size_t capacity; size_t used; };
static size_t write_response(char *ptr, size_t size, size_t nmemb, void *userdata) {
    struct response_sink *sink = (struct response_sink *)userdata;
    size_t bytes = size * nmemb;
    if (sink->used + bytes >= sink->capacity) return 0;
    memcpy(sink->buffer + sink->used, ptr, bytes);
    sink->used += bytes;
    sink->buffer[sink->used] = '\0';
    return bytes;
}

int backend_post_json(const char *path, const char *request_json,
                      char *response_buffer, size_t response_capacity) {
    struct app_config config = load_config();
    CURL *curl;
    CURLcode code;
    struct curl_slist *headers = NULL;
    struct response_sink sink = { response_buffer, response_capacity, 0 };
    char url[1024];
    char token_header[512];
    long status = 0;
    int result = -1;

    if (!path || !request_json || !response_buffer || response_capacity == 0) return -1;
    response_buffer[0] = '\0';
    if (snprintf(url, sizeof(url), "%s%s", config.backend_internal_base_url, path) >= (int)sizeof(url)) return -1;
    if (snprintf(token_header, sizeof(token_header), "X-Network-Service-Token: %s", config.service_token) >= (int)sizeof(token_header)) return -1;

    curl = curl_easy_init();
    if (!curl) return -1;
    headers = curl_slist_append(headers, "Content-Type: application/json");
    headers = curl_slist_append(headers, token_header);
    curl_easy_setopt(curl, CURLOPT_URL, url);
    curl_easy_setopt(curl, CURLOPT_HTTPHEADER, headers);
    curl_easy_setopt(curl, CURLOPT_POSTFIELDS, request_json);
    curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, write_response);
    curl_easy_setopt(curl, CURLOPT_WRITEDATA, &sink);
    curl_easy_setopt(curl, CURLOPT_CONNECTTIMEOUT_MS, 1500L);
    curl_easy_setopt(curl, CURLOPT_TIMEOUT_MS, 4000L);
    code = curl_easy_perform(curl);
    if (code == CURLE_OK) {
        curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &status);
        /* HTTP 401/403 là phản hồi từ chối quyền hợp lệ của Java, không phải
         * mất kết nối. Cho dispatcher đọc JSON lỗi và gửi đúng về client. */
        if (status >= 200 && status < 500) result = 0;
    }
    curl_slist_free_all(headers);
    curl_easy_cleanup(curl);
    return result;
}
