#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "server.h"

static int splitFields(char *str, char delim, char *fields[], int maxFields){
    if(!str || !fields || maxFields <= 0) return 0; 
    int count = 0; 
    fields[count++] = str; 
    for(char *p = str; *p != 0; p++){
        if(*p == delim){
            *p = '\0'; 
            if(count < maxFields) fields[count++] = p + 1;
            else break; 
        }
    }
    return count; 
}

void protocolDispatch(ClientSession *client, const char *line, char *resp, size_t resp_size){
    if(!client || !line || !resp || resp_size == 0) return; 
    resp[0] = '\0';
    // Làm việc trên xâu resBuf do xâu line là const char * không thể thay đổi trực tiếp 
    char resBuf[MAX_LINE_LEN] = {0};
    strncpy(resBuf, line, sizeof(resBuf) - 1); 
    resBuf[sizeof(resBuf) - 1] = '\0';
    
    char *fields[16]; 
    memset(fields, 0, sizeof(fields));
    int nFields = splitFields(resBuf, '|', fields, 16); 
    if(nFields == 0 || strlen(fields[0]) == 0){
        snprintf(resp, resp_size, "ERR|EMPTY COMMAND");
        return; 
    }
    const char *cmd = fields[0]; 
    // Xử lí đối với các lệnh mà client chưa cần đăng nhập vẫn làm được 
    // PING 
    if(strcmp(cmd, "PING") == 0){
        snprintf(resp, resp_size, "PONG|Server Is OK"); 
        return;
    }
    // REGISTER 
    if(strcmp(cmd, "REGISTER") == 0){
        // Cú pháp: REGISTER|username|password|full_name|role
        if(nFields < 5){
            snprintf(resp, resp_size, "ERR|INVALID_PARAMS"); 
            return;
        }
        auth_register(fields[1], fields[2], fields[3], fields[4], resp, resp_size); 
        return;
    }
    // LOGIN 
    if(strcmp(cmd, "LOGIN") == 0){
        // Cú pháp: LOGIN|username|password 
        if(nFields < 3){
            snprintf(resp, resp_size, "ERR|INVALID_PARAMS");
            return;
        }
        auth_login(client, fields[1], fields[2], resp, resp_size); 
        return; 
    }
    // Xử lí đối với các lệnh đã đăng nhập thành công 
    if(!client->is_authenticated){
        snprintf(resp, resp_size, "ERR|UNAUTHORISED");
        return;
    }
    //LOGOUT 
    if(strcmp(cmd, "LOGOUT") == 0){
        auth_logout(client, resp, resp_size);
        return; 
    }
}