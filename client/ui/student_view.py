# ==============================================================================
# File: client/ui/student_view.py
# Mục đích: Giao diện dành cho Sinh viên: Tham gia phòng, Làm bài, Chống gian lận
#           và Xem điểm cá nhân (Chức năng 9, 10, 11, 12, 14).
# ==============================================================================
#
# LUỒNG PHỐI HỢP:
#   [Nhập Mã phòng 6 ký tự] -> [Phòng chờ] --(Server báo bắt đầu)--> [Màn hình Làm bài]
#     |-- Chọn/Sửa đáp án  --> Gửi lệnh lưu tức thì về Server (`exam_session.c`)
#     |-- Chuyển cửa sổ    --> Bắt sự kiện mất focus, gửi cảnh báo về Server
#     |-- Bấm Nộp bài / Hết giờ (Server Push) --> Chuyển sang [Màn hình Kết quả]
#
# GỢI Ý CÁC THÀNH PHẦN GIAO DIỆN:
# 1. Màn hình Nhập mã phòng & Phòng chờ (Chức năng 9):
#    - Ô nhập **Mã phòng thi gồm 6 ký tự** và nút "Tham gia".
#    - Màn hình phòng chờ hiển thị thông tin kỳ thi, chế độ (Thi thật / Luyện tập)
#      và tự động mở đề ngay khi nhận được tín hiệu bắt đầu từ Server.
# 2. Màn hình Làm bài thi & Chỉnh sửa đáp án (Chức năng 10 & 11):
#    - Đồng hồ đếm ngược thời gian làm bài.
#    - Khu vực hiển thị câu hỏi (hiển thị RadioButton cho câu chọn 1, CheckBox cho
#      câu chọn nhiều, hoặc ô nhập chữ/số cho câu điền từ).
#    - Bảng danh sách số thứ tự câu hỏi (đổi màu các câu đã làm để dễ theo dõi).
#    - Lưu đáp án tức thì: Mỗi khi sinh viên chọn hoặc đổi đáp án, gửi ngay bản tin
#      cập nhật về Server để nếu mất mạng vào lại vẫn giữ nguyên bài làm.
# 3. Kiểm soát Nộp bài & Chống gian lận (Chức năng 10, 12, 14):
#    - Nút "Nộp bài":
#      + Ở chế độ **Thi thật**, khóa nút Nộp bài (hoặc cảnh báo chưa đủ thời gian)
#        cho đến khi thời gian làm bài đã qua tối thiểu **2/3 tổng thời gian**.
#      + Ở chế độ **Luyện tập**, cho phép bấm nộp bất cứ lúc nào.
#    - Phát hiện chuyển cửa sổ (Anti-cheat):
#      + Bắt sự kiện cửa sổ mất tiêu điểm (`QEvent.Type.WindowDeactivate` khi thí sinh
#        bấm Alt+Tab hoặc click ra ngoài cửa sổ thi).
#      + Gửi bản tin báo cáo vi phạm về Server và hiển thị cảnh báo số lần vi phạm
#        (tối đa 3 lần; lần thứ 4 Server sẽ hủy bài 0 điểm và thu bài ngay lập tức).
# 4. Màn hình Xem kết quả sau khi nộp bài (Chức năng 12):
#    - Hiển thị tổng điểm đạt được và thời gian hoàn thành.
#    - Lưu ý phân biệt theo chế độ phòng thi:
#      + Chế độ **Thi thật**: Chỉ hiển thị tổng điểm, **KHÔNG** hiển thị đáp án đúng/sai
#        chi tiết của từng câu hỏi.
#      + Chế độ **Luyện tập**: Hiển thị tổng điểm kèm chi tiết câu nào đúng/sai để ôn tập.
# ==============================================================================

