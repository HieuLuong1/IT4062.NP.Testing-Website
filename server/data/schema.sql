PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    fullname TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('admin', 'teacher', 'student')),
    status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'approved', 'rejected', 'blocked')),
    created_at TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS teachers (
    teacher_id INTEGER PRIMARY KEY,
    school TEXT,
    major TEXT,
    FOREIGN KEY (teacher_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS students (
    student_id INTEGER PRIMARY KEY,
    school TEXT,
    major TEXT,
    FOREIGN KEY (student_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS courses (
    course_id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS teacher_courses (
    teacher_id INTEGER NOT NULL,
    course_id INTEGER NOT NULL,
    PRIMARY KEY (teacher_id, course_id),
    FOREIGN KEY (teacher_id) REFERENCES teachers(teacher_id) ON DELETE CASCADE,
    FOREIGN KEY (course_id) REFERENCES courses(course_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chapters (
    chapter_id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    FOREIGN KEY (course_id) REFERENCES courses(course_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS questions (
    question_id INTEGER PRIMARY KEY AUTOINCREMENT,
    chapter_id INTEGER NOT NULL,
    created_by INTEGER NOT NULL,
    content TEXT NOT NULL,
    image_name TEXT DEFAULT NULL, -- bổ sung Hiếu
    question_type TEXT NOT NULL CHECK(question_type IN ('single_choice', 'multiple_choice', 'short_answer')),
    difficulty TEXT NOT NULL CHECK(difficulty IN ('easy', 'medium', 'hard', 'very_hard')),
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (chapter_id) REFERENCES chapters(chapter_id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES teachers(teacher_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS question_options (
    option_id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL,
    content TEXT NOT NULL,
    is_correct INTEGER NOT NULL DEFAULT 0 CHECK(is_correct IN (0, 1)),
    FOREIGN KEY (question_id) REFERENCES questions(question_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS question_short_answers (
    short_ans_id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL,
    answer_text TEXT NOT NULL,
    FOREIGN KEY (question_id) REFERENCES questions(question_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS exams (
    exam_id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER NOT NULL,
    created_by INTEGER NOT NULL,
    title TEXT NOT NULL,
    duration_minute INTEGER NOT NULL CHECK(duration_minute >= 0),
    question_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft', 'published', 'archived')),
    mode TEXT NOT NULL DEFAULT 'official' CHECK(mode IN ('official', 'practice')),
    chapter_ids TEXT NOT NULL DEFAULT '',
    easy_count INTEGER NOT NULL DEFAULT 0 CHECK(easy_count >= 0),
    medium_count INTEGER NOT NULL DEFAULT 0 CHECK(medium_count >= 0),
    hard_count INTEGER NOT NULL DEFAULT 0 CHECK(hard_count >= 0),
    very_hard_count INTEGER NOT NULL DEFAULT 0 CHECK(very_hard_count >= 0),
    balance_chapters INTEGER NOT NULL DEFAULT 0 CHECK(balance_chapters IN (0, 1)),
    FOREIGN KEY (course_id) REFERENCES courses(course_id) ON DELETE RESTRICT,
    FOREIGN KEY (created_by) REFERENCES teachers(teacher_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS exam_rooms (
    room_id INTEGER PRIMARY KEY AUTOINCREMENT,
    room_code TEXT NOT NULL UNIQUE,
    room_name TEXT NOT NULL,
    type TEXT NOT NULL DEFAULT 'official' CHECK(type IN ('official', 'practice')),
    visibility TEXT NOT NULL DEFAULT 'public' CHECK(visibility IN ('public', 'private')),
    managed_by INTEGER NOT NULL,
    FOREIGN KEY (managed_by) REFERENCES teachers(teacher_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS room_students (
    room_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active', 'banned')),
    PRIMARY KEY (room_id, student_id),
    FOREIGN KEY (room_id) REFERENCES exam_rooms(room_id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS sessions (
    session_id INTEGER PRIMARY KEY AUTOINCREMENT,
    room_id INTEGER NOT NULL,
    exam_id INTEGER NOT NULL,
    session_name TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'scheduled' CHECK(status IN ('scheduled', 'running', 'completed', 'cancelled')),
    FOREIGN KEY (room_id) REFERENCES exam_rooms(room_id) ON DELETE CASCADE,
    FOREIGN KEY (exam_id) REFERENCES exams(exam_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS attempts (
    attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    start_at TEXT DEFAULT (datetime('now', 'localtime')),
    submit_at TEXT,
    score REAL DEFAULT 0.0,
    violation_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'in_progress' CHECK(status IN ('in_progress', 'submitted', 'cancelled_cheat')),
    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS attempt_questions (
    attempt_question_id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    FOREIGN KEY (attempt_id) REFERENCES attempts(attempt_id) ON DELETE CASCADE,
    FOREIGN KEY (question_id) REFERENCES questions(question_id) ON DELETE RESTRICT,
    UNIQUE(attempt_id, question_id)
);

CREATE TABLE IF NOT EXISTS answers (
    answer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_question_id INTEGER NOT NULL,
    selected_option_id INTEGER,
    answer_text TEXT,
    is_correct INTEGER DEFAULT 0 CHECK(is_correct IN (0, 1)),
    score REAL DEFAULT 0.0,
    updated_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (attempt_question_id) REFERENCES attempt_questions(attempt_question_id) ON DELETE CASCADE,
    FOREIGN KEY (selected_option_id) REFERENCES question_options(option_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS special_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER,
    attempt_id INTEGER,
    title TEXT NOT NULL,
    details TEXT,
    time TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE,
    FOREIGN KEY (attempt_id) REFERENCES attempts(attempt_id) ON DELETE CASCADE
);

ALTER TABLE attempts ADD COLUMN grade_hash TEXT;