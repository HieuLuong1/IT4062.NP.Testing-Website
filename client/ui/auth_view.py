# ==============================================================================
# File: client/ui/auth_view.py
# Mục đích: Giao diện Đăng nhập & Đăng ký tài khoản (Chức năng 1 & 2).
# ==============================================================================
#
# LUỒNG PHỐI HỢP:
#   Người dùng nhập thông tin -> Kiểm tra hợp lệ sơ bộ trên UI -> Gửi lệnh qua
#   `network.py` -> Nhận phản hồi từ C Server -> Nếu đăng nhập thành công thì báo
#   cho `app_window.py` chuyển sang màn hình tương ứng với vai trò (Role).
#
# GỢI Ý CÁC THÀNH PHẦN GIAO DIỆN:
# 1. Khu vực Đăng nhập:
#    - Ô nhập Email, Mật khẩu và nút "Đăng nhập".
#    - Hiển thị thông báo rõ ràng nếu tài khoản đang "Chờ Admin phê duyệt" (PENDING)
#      hoặc đang đăng nhập ở một thiết bị khác.
# 2. Khu vực Đăng ký tài khoản:
#    - Ô nhập Họ tên, Email, Mật khẩu, Chọn vai trò (Sinh viên / Giảng viên).
#    - Kiểm tra nhanh đuôi email ĐHBK Hà Nội trước khi gửi lên Server:
#      + Sinh viên  : `@sis.hust.edu.vn`
#      + Giảng viên : `@hust.edu.vn`
#    - Thông báo sau khi đăng ký thành công: tài khoản cần chờ Admin duyệt.
# ==============================================================================

