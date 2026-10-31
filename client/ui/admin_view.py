# ==============================================================================
# File: client/ui/admin_view.py
# Mục đích: Giao diện dành cho Quản trị viên (Chức năng 3 & 4).
# ==============================================================================
#
# LUỒNG PHỐI HỢP:
#   Admin bấm xem danh sách / bấm nút Duyệt -> Gửi lệnh qua `network.py` tới
#   module `auth.c` trên Server -> Cập nhật lại bảng hiển thị trên giao diện.
#
# GỢI Ý CÁC THÀNH PHẦN GIAO DIỆN (Có thể chia làm 2 Tab):
# 1. Tab Quản lý & Phê duyệt tài khoản (Chức năng 3):
#    - Bảng danh sách người dùng (Email, Họ tên, Vai trò, Trạng thái: Chờ duyệt /
#      Đang hoạt động / Đã khóa).
#    - Bộ lọc nhanh các tài khoản đang ở trạng thái "Chờ duyệt" (PENDING).
#    - Các nút thao tác: "Phê duyệt", "Từ chối / Khóa tài khoản", "Mở khóa".
# 2. Tab Theo dõi Log hệ thống (Chức năng 4):
#    - Bảng hiển thị nhật ký sự kiện từ Server (Thời gian, Người thực hiện,
#      Loại sự kiện, Chi tiết).
#    - Nút "Làm mới (Refresh)" và bộ lọc theo loại sự kiện (Đăng nhập, Phòng thi,
#      Cảnh báo gian lận...).
# ==============================================================================

