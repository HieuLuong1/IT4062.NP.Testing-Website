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
 * @brief Lấy danh sách tất cả môn học trong hệ thống kèm cờ phân công và số lượng chương/câu hỏi.
 * @param db        Kết nối SQLite dùng chung.
 * @param client    Phiên kết nối của Giảng viên.
 * @param resp      Buffer đầu ra: OK|COURSES|<course_id>~<course_name>~<is_assigned>~<chap_cnt>~<q_cnt>;...
 * @param resp_size Dung lượng tối đa của buffer resp.
 */
void manager_handle_list_courses(sqlite3 *db, ClientSession *client, char *resp, size_t resp_size);

/**
 * @brief Tạo môn học mới và tự động gán Giảng viên tạo vào danh sách phụ trách môn đó.
 * @param db          Kết nối SQLite dùng chung.
 * @param client      Phiên kết nối của Giảng viên.
 * @param course_name Tên môn học mới.
 * @param resp        Buffer đầu ra: OK|CREATE_COURSE|<new_course_id> hoặc ERR|...
 * @param resp_size   Dung lượng tối đa của buffer resp.
 */
void manager_handle_create_course(sqlite3 *db, ClientSession *client, const char *course_name, char *resp, size_t resp_size);

/**
 * @brief Nhận phụ trách ("1") hoặc bỏ phụ trách ("0") một môn học trong bảng teacher_courses.
 */
void manager_handle_toggle_teacher_course(sqlite3 *db, ClientSession *client, const char *course_id_str, const char *assign_str, char *resp, size_t resp_size);

/**
 * @brief Tạo chương học mới cho một môn mà Giảng viên đang phụ trách.
 */
void manager_handle_create_chapter(sqlite3 *db, ClientSession *client, const char *course_id_str, const char *title, char *resp, size_t resp_size);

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
void manager_handle_create_question(sqlite3 *db, ClientSession *client, const char *chapter_id_str, const char *q_type, const char *difficulty, const char *content, const char *answers_payload, const char *image_name, char *resp, size_t resp_size);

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
void manager_handle_update_question(sqlite3 *db, ClientSession *client, const char *question_id_str, const char *chapter_id_str, const char *q_type, const char *difficulty, const char *content, const char *answers_payload, const char *image_name, char *resp, size_t resp_size);

/**
 * @brief Xóa một câu hỏi do chính Giảng viên tạo (từ chối nếu câu hỏi đã dùng trong bài thi).
 * @param db              Kết nối SQLite dùng chung.
 * @param client          Phiên kết nối của Giảng viên (phải trùng questions.created_by).
 * @param question_id_str Chuỗi ID câu hỏi cần xóa.
 * @param resp            Buffer đầu ra: OK|DELETE_QUESTION|<question_id> hoặc ERR|QUESTION_IN_USE|...
 * @param resp_size       Dung lượng tối đa của buffer resp.
 */
void manager_handle_delete_question(sqlite3 *db, ClientSession *client, const char *question_id_str, char *resp, size_t resp_size);

/**
 * @brief Lấy danh sách đề thi của các môn mà giáo viên phụ trách.
 * @param db Kết nối cơ sở dữ liệu SQLite.
 * @param client Phiên kết nối của giáo viên đang đăng nhập.
 * @param course_id_str ID môn học cần lọc ("0" để lấy tất cả môn được phân công).
 * @param resp Bộ đệm chứa chuỗi phản hồi trả về client (`OK|EXAMS|...`).
 * @param resp_size Kích thước tối đa của bộ đệm `resp`.
 */
void manager_handle_list_exams(sqlite3 *db, ClientSession *client, const char *course_id_str, char *resp, size_t resp_size);

/**
 * @brief Tạo một đề thi mới gắn với môn học giáo viên phụ trách.
 * @param db Kết nối cơ sở dữ liệu SQLite.
 * @param client Phiên kết nối của giáo viên tạo đề.
 * @param course_id_str ID môn học của đề thi.
 * @param title Tiêu đề đề thi.
 * @param duration_str Thời lượng làm bài tính theo phút (> 0).
 * @param q_count_str Số lượng câu hỏi của đề thi (> 0).
 * @param status Trạng thái khởi tạo (`draft` hoặc `published`).
 * @param resp Bộ đệm chứa chuỗi phản hồi (`OK|CREATE_EXAM|<exam_id>`).
 * @param resp_size Kích thước tối đa của bộ đệm `resp`.
 */
void manager_handle_create_exam(sqlite3 *db, ClientSession *client, const char *course_id_str, const char *title, const char *duration_str, const char *q_count_str, const char *status, char *resp, size_t resp_size);

/**
 * @brief Phiên bản mở rộng của tạo đề thi: hỗ trợ chế độ Thi thật/Luyện tập, phạm vi chương và phân bổ độ khó.
 * @param mode             "official" (bắt buộc duration > 0) hoặc "practice" (bỏ áp dụng thời lượng).
 * @param chapter_ids_str  Chuỗi rỗng (lấy cả môn) hoặc danh sách chapter_id phân cách bởi dấu phẩy (VD: "1,2").
 * @param easy_str         Số câu mức Dễ (0 nếu không cố định).
 * @param medium_str       Số câu mức Trung bình (0 nếu không cố định).
 * @param hard_str         Số câu mức Khó (0 nếu không cố định).
 * @param very_hard_str    Số câu mức Cực khó (0 nếu không cố định).
 * @param balance_str      "1" để chia đều phần câu hỏi giữa các chương đã chọn, "0" để bốc ngẫu nhiên tự do.
 */
void manager_handle_create_exam_ex(sqlite3 *db, ClientSession *client, const char *course_id_str, const char *title,
                                   const char *duration_str, const char *q_count_str, const char *status,
                                   const char *mode, const char *chapter_ids_str,
                                   const char *easy_str, const char *medium_str, const char *hard_str,
                                   const char *very_hard_str, const char *balance_str,
                                   char *resp, size_t resp_size);

/**
 * @brief Lấy danh sách các ca thi thuộc phòng thi do giáo viên quản lý.
 * @param db Kết nối cơ sở dữ liệu SQLite.
 * @param client Phiên kết nối của giáo viên đang đăng nhập.
 * @param room_id_str ID phòng thi cần lọc ("0" để lấy toàn bộ phòng do giáo viên quản lý).
 * @param resp Bộ đệm chứa chuỗi phản hồi (`OK|SESSIONS|...`).
 * @param resp_size Kích thước tối đa của bộ đệm `resp`.
 */
void manager_handle_list_sessions(sqlite3 *db, ClientSession *client, const char *room_id_str, char *resp, size_t resp_size);

/**
 * @brief Tạo mới một ca thi (mặc định trạng thái `scheduled`) trong phòng thi.
 * @param db Kết nối cơ sở dữ liệu SQLite.
 * @param client Phiên kết nối của giáo viên quản lý phòng thi.
 * @param room_id_str ID phòng thi tổ chức ca thi.
 * @param exam_id_str ID đề thi (phải ở trạng thái `published`).
 * @param session_name Tên ca thi hiển thị cho giáo viên và sinh viên.
 * @param start_time Thời gian bắt đầu (`YYYY-MM-DD HH:MM:SS`).
 * @param end_time Thời gian kết thúc (`YYYY-MM-DD HH:MM:SS`, lớn hơn `start_time`).
 * @param resp Bộ đệm chứa chuỗi phản hồi (`OK|CREATE_SESSION|<session_id>`).
 * @param resp_size Kích thước tối đa của bộ đệm `resp`.
 */
void manager_handle_create_session(sqlite3 *db, ClientSession *client, const char *room_id_str, const char *exam_id_str, const char *session_name, const char *start_time, const char *end_time, char *resp, size_t resp_size);

/**
 * @brief Cập nhật trạng thái ca thi (ví dụ mở ca `running`, kết thúc `completed`, hoặc hủy `cancelled`).
 * @param db Kết nối cơ sở dữ liệu SQLite.
 * @param client Phiên kết nối của giáo viên quản lý phòng thi chứa ca thi.
 * @param session_id_str ID ca thi cần đổi trạng thái.
 * @param new_status Trạng thái đích (`running`, `completed`, hoặc `cancelled`).
 * @param resp Bộ đệm chứa chuỗi phản hồi (`OK|UPDATE_SESSION_STATUS|<session_id>|<new_status>`).
 * @param resp_size Kích thước tối đa của bộ đệm `resp`.
 */
void manager_handle_update_session_status(sqlite3 *db, ClientSession *client, const char *session_id_str, const char *new_status, char *resp, size_t resp_size);

#endif /* SOICTEST_EXAM_MANAGER_H */
