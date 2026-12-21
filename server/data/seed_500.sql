WITH RECURSIVE cnt(x) AS (
    SELECT 100
    UNION ALL
    SELECT x + 1 FROM cnt WHERE x < 599
)
INSERT OR IGNORE INTO users (user_id, username, password_hash, fullname, role, status)
SELECT x, 'sv.bench' || x || '@sis.hust.edu.vn',
       'ef92b778bafe771e89245b89ecbc08a44a4e166c06659911881f383d4473e94f',
       'Bench ' || x, 'student', 'approved'
FROM cnt;

WITH RECURSIVE cnt(x) AS (
    SELECT 100
    UNION ALL
    SELECT x + 1 FROM cnt WHERE x < 599
)
INSERT OR IGNORE INTO students (student_id, school, major)
SELECT x, 'SOICT', 'CNTT' FROM cnt;

WITH RECURSIVE cnt(x) AS (
    SELECT 100
    UNION ALL
    SELECT x + 1 FROM cnt WHERE x < 599
)
INSERT OR IGNORE INTO room_students (room_id, student_id, status)
SELECT 1, x, 'active' FROM cnt;
