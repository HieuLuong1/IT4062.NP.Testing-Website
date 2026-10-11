import { useParams } from 'react-router-dom';
import { useExamSocket } from '../../shared/realtime/useExamSocket.js';

export function ExamPage() {
  const { attemptId } = useParams();
  const { status, lastMessage, connect } = useExamSocket();
  return (
    <section className="panel">
      <h1>Phiên làm bài</h1>
      <p>Attempt: {attemptId}</p>
      <p>Kết nối WebSocket Gateway: <strong>{status}</strong></p>
      <button onClick={connect}>Kết nối đến Gateway</button>
      <pre>{lastMessage ? JSON.stringify(lastMessage, null, 2) : 'Chưa nhận thông điệp'}</pre>
      <p className="note">Gateway nằm trong Spring Boot và chuyển thông điệp qua TCP đến C server. Đây chỉ là demo kết nối; xác thực và xử lý bài thi chưa hoàn thiện.</p>
    </section>
  );
}
