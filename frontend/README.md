# Frontend React

Frontend chạy trong trình duyệt. React giúp chia giao diện thành các component và quản lý trạng thái trang.

- `src/app/`: lắp ráp ứng dụng và điều hướng trang.
- `src/pages/`: trang lớn theo màn hình.
- `src/features/`: component và logic riêng của từng chức năng.
- `src/shared/api/`: gọi REST API của Spring Boot.
- `src/shared/realtime/`: kết nối WebSocket đến Spring Boot Gateway và tạo thông điệp theo giao thức thi.
- `src/shared/auth/`: trạng thái đăng nhập để hiển thị giao diện; quyền thật vẫn phải kiểm tra ở backend.

Frontend không kết nối TCP trực tiếp đến C. Khi thi, đường đi là `React → WebSocket → Spring Boot Gateway → TCP → C`.

Chạy bằng `npm install` rồi `npm run dev`. Các trang và luồng nghiệp vụ trong bộ khung chưa hoàn thiện.
