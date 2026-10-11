export function HomePage() {
  return (
    <section className="panel">
      <p className="eyebrow">IT4062 · Lập trình mạng</p>
      <h1>Hệ thống thi trắc nghiệm trực tuyến</h1>
      <p>React xây dựng giao diện; Spring Boot xử lý nghiệp vụ và làm cầu nối WebSocket–TCP; C TCP Server thực hành socket, giao thức thông điệp và xử lý nhiều kết nối.</p>
      <div className="grid">
        <article><h2>Giáo viên</h2><p>Ngân hàng câu hỏi, đề thi, phòng thi và thống kê.</p></article>
        <article><h2>Học sinh</h2><p>Tham gia phòng, làm bài, lưu đáp án và xem kết quả.</p></article>
        <article><h2>Admin</h2><p>Quản lý tài khoản, vai trò và nhật ký hoạt động.</p></article>
      </div>
      <p className="note">Đây là khung giao diện; nghiệp vụ, xác thực và luồng thi cần được nhóm triển khai.</p>
    </section>
  );
}
