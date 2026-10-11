import { Link, Route, Routes } from 'react-router-dom';
import { HomePage } from '../pages/HomePage.jsx';
import { LoginPage } from '../pages/auth/LoginPage.jsx';
import { QuestionBankPage } from '../pages/questions/QuestionBankPage.jsx';
import { ExamsPage } from '../pages/exams/ExamsPage.jsx';
import { RoomsPage } from '../pages/rooms/RoomsPage.jsx';
import { ExamPage } from '../pages/exam-session/ExamPage.jsx';
import { StatisticsPage } from '../pages/statistics/StatisticsPage.jsx';

export default function App() {
  return <div className="app-shell">
    <header className="topbar"><Link to="/" className="brand">SOICTest</Link><nav>
      <Link to="/questions">Ngân hàng câu hỏi</Link><Link to="/exams">Đề thi</Link><Link to="/rooms">Phòng thi</Link><Link to="/statistics">Thống kê</Link><Link to="/login">Đăng nhập</Link>
    </nav></header>
    <main><Routes>
      <Route path="/" element={<HomePage />} /><Route path="/login" element={<LoginPage />} />
      <Route path="/questions" element={<QuestionBankPage />} /><Route path="/exams" element={<ExamsPage />} />
      <Route path="/rooms" element={<RoomsPage />} /><Route path="/exam/:attemptId" element={<ExamPage />} />
      <Route path="/statistics" element={<StatisticsPage />} />
    </Routes></main>
    <footer>SOICTest · Bộ khung học phần IT4062</footer>
  </div>;
}
