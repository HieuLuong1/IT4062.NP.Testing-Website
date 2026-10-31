# ==============================================================================
# File: client/ui/teacher_view.py
# Mục đích: Giao diện dành cho Giảng viên (Chức năng 5, 6, 7, 8, 13, 14).
# ==============================================================================
#
# LUỒNG PHỐI HỢP:
#   Giảng viên thao tác tạo câu hỏi / đề thi / phòng thi / xem thống kê -> Gửi lệnh
#   qua `network.py` tới `exam_manager.c` và `exam_session.c` -> Hiển thị dữ liệu.
#
# GỢI Ý CÁC THÀNH PHẦN GIAO DIỆN (Có thể chia làm 4 Tab chính):
# 1. Tab Ngân hàng câu hỏi (Chức năng 7 & 14):
#    - Danh sách câu hỏi kèm bộ lọc theo môn học, dạng câu hỏi và 4 mức độ khó
#      (Dễ, Trung bình, Khó, Cực khó).
#    - Form Thêm / Sửa câu hỏi hỗ trợ 3 dạng:
#      + Chọn 1 đáp án đúng
#      + Chọn nhiều đáp án đúng
#      + Điền từ / số ngắn
#    - Tuỳ chọn tạo câu hỏi có tham số động (VD: chứa biến `{a}`, `{b}`).
# 2. Tab Quản lý Đề thi (Chức năng 8 & 14):
#    - Tạo đề thi mới (chọn câu hỏi thủ công hoặc sinh tự động theo số lượng từng mức độ khó).
#    - Tuỳ chọn "Tạo đề kế thừa từ kíp trước" (chọn đề Kíp 1 và nhập tỷ lệ % câu giữ lại).
#    - Khi sửa đáp án đúng của câu hỏi trong đề đã thi, có nút/tự động kích hoạt
#      chấm lại điểm (Auto-regrade) cho các bài đã nộp.
# 3. Tab Quản lý Phòng thi (Chức năng 5 & 6):
#    - Tạo phòng thi mới: Chọn đề thi, nhập thời gian làm bài (phút), chọn chế độ
#      **Thi thật (Official)** hoặc **Luyện tập (Practice)** -> Nhận **Mã phòng 6 ký tự**.
#    - Bảng danh sách các phòng thi: hiển thị Mã phòng 6 ký tự, trạng thái phòng,
#      các nút "Mở phòng / Bắt đầu thi", "Đóng phòng".
# 4. Tab Thống kê kết quả thi (Chức năng 13):
#    - Chọn 1 phòng thi để xem bảng điểm xếp hạng của học sinh.
#    - Hiển thị các chỉ số tổng quan: Điểm TB, Trung vị, Cao nhất, Thấp nhất và
#      biểu đồ phổ điểm (có thể vẽ bằng `matplotlib` nhúng vào PyQt6).
#    - Bảng phân tích từng câu hỏi: Tỷ lệ % học sinh trả lời đúng/sai và thời gian
#      suy nghĩ trung bình của từng câu.
# ==============================================================================

