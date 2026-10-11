#include "soictest/network_server.h"
#include "soictest/connection.h"
#include <arpa/inet.h>
#include <errno.h>
#include <netinet/in.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>
#include <pthread.h>

int run_network_server(int port) {
    int server_fd;
    int reuse = 1;
    struct sockaddr_in address;

    signal(SIGPIPE, SIG_IGN);
    server_fd = socket(AF_INET, SOCK_STREAM, 0);
    if (server_fd < 0) { perror("socket"); return 1; }
    if (setsockopt(server_fd, SOL_SOCKET, SO_REUSEADDR, &reuse, sizeof(reuse)) < 0) {
        perror("setsockopt"); close(server_fd); return 1;
    }

    memset(&address, 0, sizeof(address));
    address.sin_family = AF_INET;
    address.sin_addr.s_addr = htonl(INADDR_ANY);
    address.sin_port = htons((unsigned short)port);
    if (bind(server_fd, (struct sockaddr *)&address, sizeof(address)) < 0) {
        perror("bind"); close(server_fd); return 1;
    }
    if (listen(server_fd, 64) < 0) { perror("listen"); close(server_fd); return 1; }

    printf("SOICTest C TCP server listening on port %d\n", port);
    printf("Protocol: one UTF-8 JSON message per line (newline-delimited JSON).\n");
    for (;;) {
        int client_fd = accept(server_fd, NULL, NULL);
        pthread_t thread;
        int *thread_fd;
        if (client_fd < 0) {
            if (errno == EINTR) continue;
            perror("accept"); continue;
        }
        thread_fd = malloc(sizeof(*thread_fd));
        if (!thread_fd) { close(client_fd); continue; }
        *thread_fd = client_fd;
        if (pthread_create(&thread, NULL, handle_client_connection, thread_fd) != 0) {
            perror("pthread_create"); free(thread_fd); close(client_fd); continue;
        }
        pthread_detach(thread);
    }
    close(server_fd);
    return 0;
}
