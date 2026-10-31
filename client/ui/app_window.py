# ==============================================================================
# File: client/ui/app_window.py
# Mục đích: Cửa sổ chính (QMainWindow) điều hướng giữa các màn hình theo vai trò.
# ==============================================================================
#
# LUỒNG PHỐI HỢP (UI FLOW):
#   [Khởi chạy App]
#         |
#         v
#   [auth_view.py] --(Đăng nhập thành công)--> Kiểm tra Role trả về từ Server:
#                                                |-- Role == ADMIN   --> Mở [admin_view.py]
#                                                |-- Role == TEACHER --> Mở [teacher_view.py]
#                                                |-- Role == STUDENT --> Mở [student_view.py]
#
# GỢI Ý TRIỂN KHAI:
# - Sử dụng `QStackedWidget` làm widget trung tâm của cửa sổ chính để chuyển đổi
#   mượt mà giữa các màn hình (Auth, Admin, Giảng viên, Sinh viên) trên cùng 1 cửa sổ.
# - Giữ tham chiếu tới đối tượng kết nối mạng (`network.py`) và truyền vào cho
#   các màn hình con để gửi lệnh và lắng nghe sự kiện Server Push.
# ==============================================================================
