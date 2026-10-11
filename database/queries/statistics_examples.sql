-- Ví dụ: điểm và thời gian nộp trung bình theo phiên thi.
SELECT a.session_id,
       COUNT(*) AS submitted_count,
       AVG(a.score) AS average_score,
       AVG(EXTRACT(EPOCH FROM (a.submitted_at - a.started_at)) / 60.0) AS average_minutes
FROM attempts a
WHERE a.status IN ('SUBMITTED', 'TIMED_OUT')
GROUP BY a.session_id;

-- Ví dụ: số lượt vi phạm theo phiên thi.
SELECT a.session_id, COUNT(v.id) AS violation_events
FROM attempts a
LEFT JOIN violations v ON v.attempt_id = a.id
GROUP BY a.session_id;
