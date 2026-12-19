#ifndef NET_IO_H
#define NET_IO_H
#include "server.h"

void sessionReset(ClientSession *client);
ssize_t sendAll(int fd, const void *buf, size_t len);
int sendLine(int fd, const char *line);
int sessionHandleStream(ClientSession *client);
void protocolDispatch(ClientSession *client, const char *line, char *resp, size_t resp_size); 
int queueLine(ClientSession *client, const char *line);
int flushOut(ClientSession *client);
#endif 