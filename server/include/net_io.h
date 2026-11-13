#ifndef NET_IO_H
#define NET_IO_H
#include "server.h"

void sessionReset(ClientSession *client);
ssize_t sendAll(int fd, const void *buf, size_t len);
int sendLine(int fd, const char *line);
int sessionHandleStream(ClientSession *client);
#endif 