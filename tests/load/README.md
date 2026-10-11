# Kiểm thử nhiều client

Thư mục này dành cho công cụ/kịch bản mô phỏng nhiều sinh viên kết nối và gửi thông điệp cùng lúc. Khi triển khai, cần kiểm tra số kết nối đồng thời, message lớn, client ngắt đột ngột và phản hồi khi backend chậm.

Sau khi chạy C server, có thể kiểm tra nhanh nhiều kết nối đồng thời bằng Python chuẩn:

```bash
python tests/load/tcp_smoke.py
```

Đây chỉ là smoke test nhỏ, không thay thế kiểm thử tải thực sự.
