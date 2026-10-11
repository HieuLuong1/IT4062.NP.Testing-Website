#ifndef SOICTEST_CONNECTION_H
#define SOICTEST_CONNECTION_H

/* Handle one accepted TCP client. The function closes client_fd before returning. */
void *handle_client_connection(void *client_fd_pointer);

#endif
