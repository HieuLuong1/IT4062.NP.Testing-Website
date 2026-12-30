#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "server.h"
#include "exam_room.h"
#include "exam_session.h"
#include "exam_answers.h"
#include "exam_manager.h"
#include "student_rooms.h"
#include "room_lobby.h"
#include "session_monitor.h"
#include "logger.h"
#include "exam_stats.h"
#include "exam_submit.h"
#include "net_io.h"
#include <limits.h>
#include <sys/stat.h>

static int isSafeImageName(const char *name) {
    if (!name || !*name) return 0;
    if (strstr(name, "..") != NULL) return 0;
    for (const char *p = name; *p; p++) {
        char c = *p;
        int ok = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-' || c == '.';
        if (!ok) return 0;
    }
    return 1;
}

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
    int uid = client->is_authenticated ? client->user_id : -1; 
    //loggerWrite(LOG_DEBUG, "REQ", client->fd, uid, "CMD_RECV", "RECEIVED", "%s", line);
    resp[0] = '\0';
    if (resp_size > INT_MAX) return;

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
        if(nFields != 5 || strlen(fields[1]) == 0 || strlen(fields[2]) == 0 ||
           strlen(fields[3]) == 0 || strlen(fields[4]) == 0 ||
           strchr(fields[1], ' ') != NULL || strchr(fields[4], ' ') != NULL){
            snprintf(resp, resp_size, "ERR|INVALID_PARAMS"); 
            return;
        }
        /* Chuyển nguyên các trường phân cách bằng '|' đồng bộ với lệnh LOGIN. */
        char params[MAX_LINE_LEN];
        snprintf(params, sizeof(params), "%s|%s|%s|%s", fields[1], fields[2], fields[3], fields[4]);
        auth_handle_register(client, params, resp, (int)resp_size);
        return;
    }
    // LOGIN 
    if(strcmp(cmd, "LOGIN") == 0){
        // Cú pháp: LOGIN|username|password 
        if(nFields != 3 || strlen(fields[1]) == 0 || strlen(fields[2]) == 0){
            snprintf(resp, resp_size, "ERR|INVALID_PARAMS");
            return;
        }
        char params[MAX_LINE_LEN];
        snprintf(params, sizeof(params), "%s|%s", fields[1], fields[2]);
        auth_handle_login(client, params, resp, (int)resp_size);
        return; 
    }
    /* Tạo phòng dùng DB chính và ID trong ClientSession, không có ID giả lập.
     * Chưa login thì truyền 0 để handler trả UNAUTHENTICATED đúng hợp đồng. */
    if (strcmp(cmd, "CREATE_ROOM") == 0) {
        room_handle_create(db_get_connection(),
                           client->is_authenticated ? client->user_id : 0,
                           line, resp, resp_size);
        return;
    }
    /* Các lệnh sinh viên dùng cùng DB và ClientSession của server chính.
     * Handler kiểm tra lại role/status trong DB; không tin ID do client gửi. */
    if (!strcmp(cmd, "LIST_ROOMS")) {
        student_rooms_list(db_get_connection(), client->is_authenticated ? client->user_id : 0,
                           line, resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "JOIN_ROOM_BY_CODE") || !strcmp(cmd, "JOIN_ROOM")) {
        student_rooms_join(db_get_connection(), client->is_authenticated ? client->user_id : 0,
                           line, resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "LIST_TEACHER_ROOMS") || !strcmp(cmd, "GET_ROOM_DETAILS")) {
        room_lobby_handle(db_get_connection(), client->is_authenticated ? client->user_id : 0,
                          line, resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "GET_SESSION_PROGRESS")) {
        session_monitor_handle(db_get_connection(), client->is_authenticated ? client->user_id : 0,
                               line, resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "SAVE_ANSWER")) {
        /* Truyền nguyên line để dấu | trong chuỗi JSON không bị cắt trường. */
        exam_answers_save(db_get_connection(), client->is_authenticated ? client->user_id : 0,
                          line, resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "LIST_PRACTICE_ATTEMPTS")) {
        exam_session_history(db_get_connection(), client->is_authenticated ? client->user_id : 0,
                             line, resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "GET_ATTEMPT_RESULT")) {
        exam_session_result(db_get_connection(), client->is_authenticated ? client->user_id : 0,
                            line, resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "GET_ATTEMPT_REVIEW")) {
        exam_session_review(db_get_connection(), client->is_authenticated ? client->user_id : 0,
                            line, resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "START_ATTEMPT")) {
        exam_session_start(db_get_connection(), client->is_authenticated ? client->user_id : 0,
                           line, resp, resp_size);
        return;
    }
    // Xử lí đối với các lệnh đã đăng nhập thành công 
    if(!client->is_authenticated){
        snprintf(resp, resp_size, "ERR|UNAUTHORISED");
        return;
    }
    // LOGOUT 
    if(strcmp(cmd, "LOGOUT") == 0){
        auth_handle_logout(client, resp, (int)resp_size);
        return; 
    }
    // ADMIN_LIST_USERS / ADMIN_LIST (tùy chọn lọc: all | pending | approved | blocked | rejected)
    if(strcmp(cmd, "ADMIN_LIST_USERS") == 0 || strcmp(cmd, "ADMIN_LIST") == 0){
        if(nFields > 2 || (nFields == 2 && strlen(fields[1]) == 0)){
            snprintf(resp, resp_size, "ERR|INVALID_PARAMS");
            return;
        }
        const char *filter = (nFields == 2) ? fields[1] : "all";
        auth_handle_admin_list(client, filter, resp, (int)resp_size);
        return;
    }
    // ADMIN_APPROVE|<user_id>, ADMIN_REJECT|<user_id>, ADMIN_LOCK|<user_id>, ADMIN_UNLOCK|<user_id>
    if(strcmp(cmd, "ADMIN_APPROVE") == 0 || strcmp(cmd, "ADMIN_REJECT") == 0 ||
       strcmp(cmd, "ADMIN_LOCK") == 0 || strcmp(cmd, "ADMIN_UNLOCK") == 0){
        if(nFields != 2 || strlen(fields[1]) == 0){
            snprintf(resp, resp_size, "ERR|INVALID_PARAMS");
            return;
        }
        auth_handle_admin_action(client, cmd, fields[1], resp, (int)resp_size);
        return;
    }
    //LIST_RESULT_ROOMS
    if(strcmp(cmd, "LIST_RESULT_ROOMS") == 0){
        handleListRooms(db_get_connection(), client->user_id, client->role, resp, resp_size);
        return;
    }
    //LIST_RESULT_ROOM|<roomCode> 
    if(strcmp(cmd, "LIST_RESULT_ROOM") == 0){
        if(nFields != 2 || strlen(fields[1]) == 0){
            snprintf(resp, resp_size, "ERR|INVALID_PARAMS");
            return;
        }
        handleListRoom(db_get_connection(), client->user_id, client->role, fields[1], resp, resp_size);
        return;
    }
    //SUBMIT_EXAM|<attempt_id>
    if(strcmp(cmd, "SUBMIT_EXAM") == 0){
        if(nFields != 2 || strlen(fields[1]) == 0){
            snprintf(resp, resp_size, "ERR|INVALID_PARAMS");
            return;
        }
        handleSubmitExam(db_get_connection(), client->user_id, client->role, atoi(fields[1]), resp, resp_size);
        return;
    }
    //EXPORT_ROOM_DETAIL|<roomCode>
    if(strcmp(cmd, "EXPORT_ROOM_DETAIL") == 0){
        if(nFields != 2 || strlen(fields[1]) == 0){
            snprintf(resp, resp_size, "ERR|INVALID_PARAMS");
            return;
        }
        handleExportRoomDetail(db_get_connection(), client->user_id, client->role, fields[1], resp, resp_size);
        return;
    }
    //UPLOAD_IMAGE|<ext>|<size>
    if(strcmp(cmd, "UPLOAD_IMAGE") == 0){
        if (strcmp(client->role, "teacher") != 0) {
            snprintf(resp, resp_size, "ERR|FORBIDDEN");
            return;
        }
        if (nFields != 3 || !*fields[1] || !*fields[2]) {
            snprintf(resp, resp_size, "ERR|INVALID_PARAMS");
            return;
        }
        if (client->binaryMode) {
            snprintf(resp, resp_size, "ERR|UPLOAD_IN_PROGRESS");
            return;
        }
        const char *ext = fields[1];
        if (strcmp(ext, "png") != 0 && strcmp(ext, "jpg") != 0 && strcmp(ext, "jpeg") != 0 && strcmp(ext, "webp") != 0) {
            snprintf(resp, resp_size, "ERR|INVALID_IMAGE_TYPE");
            return;
        }
        char *endp = NULL;
        long long sz = strtoll(fields[2], &endp, 10);
        if (!endp || *endp != '\0' || sz <= 0 || sz > MAX_IMAGE_SIZE) {
            snprintf(resp, resp_size, "ERR|INVALID_IMAGE_SIZE");
            return;
        }
        char fname[256];
        char fpath[512];
        snprintf(fname, sizeof(fname), "q_%ld_%d.%s", (long)time(NULL), client->fd, ext);
        snprintf(fpath, sizeof(fpath), "%s/%s", IMAGE_DIR_PATH, fname);
        FILE *fp = fopen(fpath, "wb");
        if (!fp) {
            snprintf(resp, resp_size, "ERR|IMAGE_OPEN_FAILED");
            return;
        }
        client->bin_fp = fp;
        client->binaryRemaining = (size_t)sz;
        strncpy(client->imageName, fname, sizeof(client->imageName) - 1);
        client->imageName[sizeof(client->imageName) - 1] = '\0';
        client->binaryMode = 1;
        snprintf(resp, resp_size, "OK|READY_FOR_IMAGE|%s", fname);
        return;
    }
    //GET_IMAGE|<image_name>
    if(strcmp(cmd, "GET_IMAGE") == 0){
        if (nFields != 2 || !isSafeImageName(fields[1])) {
            snprintf(resp, resp_size, "ERR|INVALID_IMAGE_NAME");
            return;
        }
        char fpath[512];
        snprintf(fpath, sizeof(fpath), "%s/%s", IMAGE_DIR_PATH, fields[1]);
        FILE *fp = fopen(fpath, "rb");
        if (!fp) {
            snprintf(resp, resp_size, "ERR|IMAGE_NOT_FOUND");
            return;
        }
        struct stat st;
        if (fstat(fileno(fp), &st) < 0 || !S_ISREG(st.st_mode) || st.st_size <= 0 || st.st_size > MAX_IMAGE_SIZE) {
            fclose(fp);
            snprintf(resp, resp_size, "ERR|INVALID_IMAGE_SIZE");
            return;
        }
        // Đẩy toàn bộ nội dung còn tồn đọng trong client ra trước
        if (flushOut(client) < 0) {
            fclose(fp);
            snprintf(resp, resp_size, "ERR|SEND_FAILED");
            return;
        }
        char header[128];
        snprintf(header, sizeof(header), "OK|IMAGE|%lld", (long long)st.st_size);
        if (sendLine(client->fd, header) < 0) {
            fclose(fp);
            return;
        }
        char chunk[8192];
        size_t nread;
        // Gửi đủ file thì kết thúc 
        while ((nread = fread(chunk, 1, sizeof(chunk), fp)) > 0) {
            if (sendAll(client->fd, chunk, nread) < 0) {
                break;
            }
        }
        fclose(fp);
        resp[0] = '\0';
        return;
    }
    /* ---- Nhóm lệnh Quản lý Ngân hàng câu hỏi (exam_manager.c) ----
     * Lưu ý: client->is_authenticated đã được kiểm tra ở trên; exam_manager.c sẽ kiểm tra tiếp vai trò Giảng viên & quyền sở hữu. */
    if (!strcmp(cmd, "LIST_MY_CHAPTERS")) { manager_handle_list_chapters(db_get_connection(), client, resp, resp_size); return; }
    if (!strcmp(cmd, "LIST_COURSES")) { manager_handle_list_courses(db_get_connection(), client, resp, resp_size); return; }
    if (!strcmp(cmd, "CREATE_COURSE")) {
        /* Cú pháp: CREATE_COURSE|<course_name> */
        if (nFields != 2 || !*fields[1]) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS"); return; }
        manager_handle_create_course(db_get_connection(), client, fields[1], resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "TOGGLE_TEACHER_COURSE")) {
        /* Cú pháp: TOGGLE_TEACHER_COURSE|<course_id>|<0|1> */
        if (nFields != 3 || !*fields[1] || !*fields[2]) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS"); return; }
        manager_handle_toggle_teacher_course(db_get_connection(), client, fields[1], fields[2], resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "CREATE_CHAPTER")) {
        /* Cú pháp: CREATE_CHAPTER|<course_id>|<title> */
        if (nFields != 3 || !*fields[1] || !*fields[2]) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS"); return; }
        manager_handle_create_chapter(db_get_connection(), client, fields[1], fields[2], resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "LIST_QUESTIONS")) {
        /* Cú pháp: LIST_QUESTIONS|<course_id>|<type>|<difficulty>|<keyword> */
        if (nFields != 5) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS"); return; }
        manager_handle_list_questions(db_get_connection(), client, fields[1], fields[2], fields[3], fields[4], resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "GET_QUESTION") || !strcmp(cmd, "DELETE_QUESTION")) {
        /* Cú pháp: GET_QUESTION|<question_id> hoặc DELETE_QUESTION|<question_id> */
        if (nFields != 2 || !*fields[1]) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS"); return; }
        if (!strcmp(cmd, "GET_QUESTION")) manager_handle_get_question(db_get_connection(), client, fields[1], resp, resp_size);
        else manager_handle_delete_question(db_get_connection(), client, fields[1], resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "CREATE_QUESTION")) {
        /* Cú pháp: CREATE_QUESTION|<chapter_id>|<type>|<difficulty>|<content>|<answers_payload>[|<image_name>] */
        if (nFields != 6 && nFields != 7) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS"); return; }
        const char *img = (nFields == 7) ? fields[6] : "";
        manager_handle_create_question(db_get_connection(), client, fields[1], fields[2], fields[3], fields[4], fields[5], img, resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "UPDATE_QUESTION")) {
        /* Cú pháp: UPDATE_QUESTION|<question_id>|<chapter_id>|<type>|<difficulty>|<content>|<answers_payload>[|<image_name>] */
        if (nFields != 7 && nFields != 8) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS"); return; }
        const char *img = (nFields == 8) ? fields[7] : "";
        manager_handle_update_question(db_get_connection(), client, fields[1], fields[2], fields[3], fields[4], fields[5], fields[6], img, resp, resp_size);
        return;
    }
    /* ---- Nhóm lệnh Quản lý Đề thi & Mở Ca thi (exam_manager.c) ---- */
    if (!strcmp(cmd, "LIST_EXAMS")) {
        /* Cú pháp: LIST_EXAMS|<course_id> (0 để lấy tất cả môn phụ trách) */
        if (nFields != 2 || !*fields[1]) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS"); return; }
        manager_handle_list_exams(db_get_connection(), client, fields[1], resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "CREATE_EXAM")) {
        /* Cú pháp cũ (6 trường): CREATE_EXAM|<course_id>|<title>|<duration>|<q_count>|<status>
         * Cú pháp mới (13 trường): CREATE_EXAM|<course_id>|<title>|<duration>|<q_count>|<status>|<mode>|<chapter_ids>|<easy>|<medium>|<hard>|<very_hard>|<balance> */
        if (nFields == 6) {
            manager_handle_create_exam(db_get_connection(), client, fields[1], fields[2], fields[3], fields[4], fields[5], resp, resp_size);
        } else if (nFields == 13) {
            manager_handle_create_exam_ex(db_get_connection(), client, fields[1], fields[2], fields[3], fields[4], fields[5],
                                          fields[6], fields[7], fields[8], fields[9], fields[10], fields[11], fields[12],
                                          resp, resp_size);
        } else {
            snprintf(resp, resp_size, "ERR|INVALID_PARAMS");
        }
        return;
    }
    if (!strcmp(cmd, "LIST_MY_SESSIONS")) {
        /* Cú pháp: LIST_MY_SESSIONS|<room_id> (0 để lấy tất cả phòng GV quản lý) */
        if (nFields != 2 || !*fields[1]) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS"); return; }
        manager_handle_list_sessions(db_get_connection(), client, fields[1], resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "CREATE_SESSION")) {
        /* Cú pháp: CREATE_SESSION|<room_id>|<exam_id>|<session_name>|<start_time>|<end_time> */
        if (nFields != 6) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS"); return; }
        manager_handle_create_session(db_get_connection(), client, fields[1], fields[2], fields[3], fields[4], fields[5], resp, resp_size);
        return;
    }
    if (!strcmp(cmd, "UPDATE_SESSION_STATUS")) {
        /* Cú pháp: UPDATE_SESSION_STATUS|<session_id>|<new_status> */
        if (nFields != 3 || !*fields[1] || !*fields[2]) { snprintf(resp, resp_size, "ERR|INVALID_PARAMS"); return; }
        manager_handle_update_session_status(db_get_connection(), client, fields[1], fields[2], resp, resp_size);
        return;
    }
    snprintf(resp, resp_size, "ERR|UNKNOWN_COMMAND"); /* Không để client chờ đến timeout. */
}