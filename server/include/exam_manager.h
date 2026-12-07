/**
 * =============================================================================
 * File: server/include/exam_manager.h
 * Mục đích: Khai báo API nghiệp vụ Quản lý Ngân hàng câu hỏi cho Giảng viên.
 *
 * Luồng phối hợp giữa các module:
 *   PyQt6 Client -> net_io.c (đọc trọn 1 dòng '\n')
 *     -> protocol.c (tách trường theo '|', kiểm tra đăng nhập)
 *     -> exam_manager.c (kiểm tra quyền GV, xử lý SQLite, ghi chuỗi kết quả vào resp)
 *     -> net_io.c (gửi resp kèm '\n' về Client)
 *
 * Quy ước định dạng chuỗi giao thức nhiều cấp:
 *   - '|' : ngăn cách các trường chính của lệnh (command, params, status)
 *   - ';' : ngăn cách từng bản ghi/phương án trong danh sách
 *   - '~' : ngăn cách từng cột/thuộc tính bên trong 1 bản ghi
 * =============================================================================
 */
#ifndef SOICTEST_EXAM_MANAGER_H
#define SOICTEST_EXAM_MANAGER_H

#include "server.h"

/**
 * @brief Lấy danh sách Môn học & Chương mà Giảng viên được phân công giảng dạy.
 * @param db        Kết nối SQLite dùng chung từ db_get_connection() (không đóng tại đây).
 * @param client    Phiên kết nối của client hiện tại (chứa user_id, role, trạng thái login).
 * @param resp      Buffer đầu ra để ghi chuỗi phản hồi:
 *                  - Thành công: OK|MY_CHAPTERS|<course_id>~<course_name>~<chapter_id>~<chapter_title>;...
 *                  - Thất bại  : ERR|<MA_LOI>|<Thong bao>
 * @param resp_size Dung lượng tối đa của buffer resp (thường là BUFFER_SIZE = 65536).
 */
void manager_handle_list_chapters(sqlite3 *db, ClientSession *client, char *resp, size_t resp_size);

/**
 * @brief Lọc và tìm kiếm câu hỏi trong các môn Giảng viên phụ trách.
 * @param db            Kết nối SQLite dùng chung.
 * @param client        Phiên kết nối của Giảng viên.
 * @param course_id_str Chuỗi ID môn học ("0" nếu lấy tất cả các môn được dạy).
 * @param q_type        Dạng câu hỏi ("all", "single_choice", "multiple_choice", "short_answer").
 * @param difficulty    Mức độ khó ("all", "easy", "medium", "hard", "very_hard").
 * @param keyword       Từ khóa tìm theo nội dung câu hỏi ("" nếu không lọc).
 * @param resp          Buffer đầu ra:
 *                      - Thành công: OK|QUESTIONS|<qid>~<course>~<chapter>~<type>~<diff>~<is_owner>~<author>~<content>;...
 *                      - Thất bại  : ERR|<MA_LOI>|<Thong bao>
 * @param resp_size     Dung lượng tối đa của buffer resp.
 */
void manager_handle_list_questions(sqlite3 *db, ClientSession *client, const char *course_id_str, const char *q_type, const char *difficulty, const char *keyword, char *resp, size_t resp_size);

/**
 * @brief Lấy chi tiết nội dung và danh sách phương án/đáp án của 1 câu hỏi (dùng khi mở form Sửa).
 * @param db              Kết nối SQLite dùng chung.
 * @param client          Phiên kết nối của Giảng viên.
 * @param question_id_str Chuỗi ID câu hỏi cần xem chi tiết.
 * @param resp            Buffer đầu ra:
 *                        - Thành công: OK|QUESTION|<qid>|<chapter_id>|<type>|<diff>|<content>|<answers_payload>
 *                          + Trắc nghiệm : answers_payload có dạng "1~Dap an A;0~Dap an B;..."
 *                          + Điền từ ngắn: answers_payload có dạng "Dap an 1;Dap an 2"
 *                        - Thất bại  : ERR|<MA_LOI>|<Thong bao>
 * @param resp_size       Dung lượng tối đa của buffer resp.
 */
void manager_handle_get_question(sqlite3 *db, ClientSession *client, const char *question_id_str, char *resp, size_t resp_size);

/**
 * @brief Thêm mới một câu hỏi và toàn bộ đáp án của nó vào CSDL (trong 1 Transaction).
 * @param db              Kết nối SQLite dùng chung.
 * @param client          Phiên kết nối của Giảng viên (user_id sẽ được lưu làm created_by).
 * @param chapter_id_str  Chuỗi ID chương học chứa câu hỏi.
 * @param q_type          Dạng câu hỏi ("single_choice" | "multiple_choice" | "short_answer").
 * @param difficulty      Độ khó ("easy" | "medium" | "hard" | "very_hard").
 * @param content         Nội dung câu hỏi (tối thiểu 3 ký tự, không chứa '|', ';', '~').
 * @param answers_payload Chuỗi đóng gói đáp án ("1~A;0~B" hoặc "ans1;ans2").
 * @param resp            Buffer đầu ra: OK|CREATE_QUESTION|<new_question_id> hoặc ERR|...
 * @param resp_size       Dung lượng tối đa của buffer resp.
 */
void manager_handle_create_question(sqlite3 *db, ClientSession *client, const char *chapter_id_str, const char *q_type, const char *difficulty, const char *content, const char *answers_payload, char *resp, size_t resp_size);

/**
 * @brief Cập nhật nội dung, phân loại và thay mới bộ đáp án cho câu hỏi của chính Giảng viên tạo.
 * @param db              Kết nối SQLite dùng chung.
 * @param client          Phiên kết nối của Giảng viên (phải trùng questions.created_by).
 * @param question_id_str Chuỗi ID câu hỏi cần sửa.
 * @param chapter_id_str  Chuỗi ID chương mới.
 * @param q_type          Dạng câu hỏi mới.
 * @param difficulty      Độ khó mới.
 * @param content         Nội dung câu hỏi mới.
 * @param answers_payload Chuỗi đóng gói bộ đáp án mới.
 * @param resp            Buffer đầu ra: OK|UPDATE_QUESTION|<question_id> hoặc ERR|...
 * @param resp_size       Dung lượng tối đa của buffer resp.
 */
void manager_handle_update_question(sqlite3 *db, ClientSession *client, const char *question_id_str, const char *chapter_id_str, const char *q_type, const char *difficulty, const char *content, const char *answers_payload, char *resp, size_t resp_size);

/**
 * @brief Xóa một câu hỏi do chính Giảng viên tạo (từ chối nếu câu hỏi đã dùng trong bài thi).
 * @param db              Kết nối SQLite dùng chung.
 * @param client          Phiên kết nối của Giảng viên (phải trùng questions.created_by).
 * @param question_id_str Chuỗi ID câu hỏi cần xóa.
 * @param resp            Buffer đầu ra: OK|DELETE_QUESTION|<question_id> hoặc ERR|QUESTION_IN_USE|...
 * @param resp_size       Dung lượng tối đa của buffer resp.
 */
void manager_handle_delete_question(sqlite3 *db, ClientSession *client, const char *question_id_str, char *resp, size_t resp_size);

#endif /* SOICTEST_EXAM_MANAGER_H */
