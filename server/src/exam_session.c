/*
 * =============================================================================
 * File: server/src/exam_session.c
 * Mục đích: Xử lý Phiên làm bài trực tuyến, Đồng bộ thời gian, Chống gian lận,
 *           Chấm điểm và Thống kê kết quả thi.
 * =============================================================================
 *
 * LUỒNG PHỐI HỢP (DATA FLOW):
 *   Đầu vào:
 *     1. Các lệnh từ Sinh viên trong lúc thi (Vào phòng, Chọn đáp án, Chuyển cửa sổ, Nộp bài).
 *     2. Nhịp kiểm tra thời gian định kỳ (Timer Tick mỗi giây) gọi từ vòng lặp main.c.
 *   Xử lý :
 *     - Lưu vết bài làm tức thì vào SQLite (đảm bảo rớt mạng vào lại không mất bài).
 *     - Kiểm tra các điều kiện thời gian (luật 2/3 giờ) và số lần vi phạm (luật 3 lần).
 *   Đầu ra :
 *     - Gửi đề thi, xác nhận lưu đáp án, kết quả điểm (hoặc thống kê) về Client.
 *     - Gửi bản tin Server Push (cảnh báo vi phạm, hết giờ tự động thu bài).
 *
 * GỢI Ý CÁC TÍNH NĂNG CẦN XỬ LÝ:
 * 1. Tham gia phòng thi & Bắt đầu làm bài (Chức năng 9 & 10):
 *    - Sinh viên nhập mã phòng 6 ký tự -> Kiểm tra phòng có tồn tại và đang mở không.
 *    - Khởi tạo bản ghi lượt làm bài (Attempt). Nếu sinh viên bị mất mạng kết nối lại
 *      khi chưa hết giờ, trả lại danh sách câu hỏi kèm các đáp án đã chọn trước đó
 *      và số giây còn lại.
 * 2. Lưu & Chỉnh sửa đáp án tức thì (Chức năng 11):
 *    - Mỗi khi sinh viên chọn hoặc thay đổi đáp án trên giao diện, Client gửi ngay
 *      bản tin về Server để cập nhật vào DB ( kèm thời gian thao tác nếu cần thống kê).
 * 3. Chống gian lận - Phát hiện chuyển cửa sổ (Chức năng 10 & 14):
 *    - Khi nhận bản tin báo mất tiêu điểm cửa sổ (Focus Lost / Alt+Tab) từ Client:
 *      + Tăng biến đếm số lần vi phạm của lượt thi đó và ghi Log.
 *      + Nếu vi phạm <= 3 lần: gửi thông báo nhắc nhở số lần còn lại.
 *      + Nếu vi phạm > 3 lần (lần thứ 4): **Cưỡng chế kết thúc bài thi ngay lập tức,
 *        hủy kết quả (0 điểm)** và gửi bản tin khóa màn hình làm bài về Client.
 * 4. Nộp bài & Kiểm tra điều kiện 2/3 thời gian (Chức năng 12):
 *    - Khi sinh viên bấm Nộp bài:
 *      + Nếu phòng ở chế độ **Thi thật (OFFICIAL)**: kiểm tra thời gian đã làm bài;
 *        chỉ cho phép nộp nếu đã trôi qua tối thiểu **2/3 tổng thời gian** của bài thi.
 *      + Nếu phòng ở chế độ **Luyện tập (PRACTICE)**: cho phép nộp bất cứ lúc nào.
 *    - Khi hết giờ làm bài (kiểm tra trong hàm Timer Tick gọi từ main.c):
 *      + Tự động chấm điểm dựa trên các đáp án đã lưu gần nhất và gửi bản tin
 *        `PUSH` thông báo hết giờ kèm điểm số về cho sinh viên.
 *    - Quy tắc hiển thị kết quả cho Sinh viên:
 *      + Chế độ **Thi thật**: Chỉ trả về tổng điểm đạt được, **KHÔNG** trả về đáp án
 *        đúng/sai chi tiết của từng câu.
 *      + Chế độ **Luyện tập**: Trả về tổng điểm kèm chi tiết đúng/sai từng câu.
 * 5. Thống kê bài làm của học sinh - Dành cho Giảng viên (Chức năng 13):
 *    - Tổng hợp bảng điểm và xếp hạng thí sinh trong phòng thi.
 *    - Tính các chỉ số phổ điểm: Điểm trung bình, Trung vị (Median), Cao nhất, Thấp nhất.
 *    - Thống kê theo từng câu hỏi: Tỷ lệ % trả lời đúng/sai và thời gian suy nghĩ
 *      trung bình của học sinh cho mỗi câu.
 * =============================================================================
 */

#include "../include/server.h"
