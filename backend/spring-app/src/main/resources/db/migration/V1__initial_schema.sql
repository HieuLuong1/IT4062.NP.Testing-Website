CREATE TABLE users (
    id BIGSERIAL PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE, 
    fullname VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('ADMIN', 'TEACHER', 'STUDENT')),
    is_locked BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE teachers (
    teacherid BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    major VARCHAR(100),
    department VARCHAR(100)
);

CREATE TABLE students (
    studentid BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    major VARCHAR(100),
    year_of_study INTEGER
);

CREATE TABLE courses (
    id BIGSERIAL PRIMARY KEY,
    code VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL
);

CREATE TABLE teacher_courses (
    teacher_id BIGINT NOT NULL REFERENCES teachers(teacherid) ON DELETE CASCADE,
    course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    PRIMARY KEY (teacher_id, course_id)
);

CREATE TABLE questions (
    id BIGSERIAL PRIMARY KEY,
    questiontype VARCHAR(20) NOT NULL CHECK (questiontype IN ('MULTIPLE_CHOICE', 'TRUE_FALSE', 'SHORT_ANSWER')),
    content TEXT NOT NULL,
    difficulty INT NOT NULL CHECK (difficulty >= 1 AND difficulty <= 4),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    belong_to_course BIGINT REFERENCES courses(id) ON DELETE SET NULL, 
    created_by_teacher BIGINT REFERENCES teachers(teacherid) ON DELETE SET NULL
);

CREATE TABLE question_options (
    id BIGSERIAL PRIMARY KEY UNIQUE,
    question_id BIGINT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    is_correct BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE question_short_answers (
    id BIGSERIAL PRIMARY KEY UNIQUE,
    question_id BIGINT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    answer_text TEXT NOT NULL
);

CREATE TABLE exam_rooms (
    id BIGSERIAL PRIMARY KEY,
    room_code CHAR(6) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    term_name VARCHAR(100),
    mode VARCHAR(20) NOT NULL CHECK (mode IN ('REAL','PRACTICE')),
    visibility VARCHAR(20) NOT NULL CHECK (visibility IN ('PRIVATE','PUBLIC')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    belong_to_course BIGINT REFERENCES courses(id) ON DELETE SET NULL
);

CREATE TABLE teacher_manage_rooms (
    teacher_id BIGINT NOT NULL REFERENCES teachers(teacherid) ON DELETE CASCADE,
    room_id BIGINT NOT NULL REFERENCES exam_rooms(id) ON DELETE CASCADE,
    PRIMARY KEY (teacher_id, room_id)
);

CREATE TABLE user_join_rooms (
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    room_id BIGINT NOT NULL REFERENCES exam_rooms(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, room_id)
);

CREATE TABLE exams (
    id BIGSERIAL PRIMARY KEY,
    status BIGINT NOT NULL CHECK (status IN (0, 1, 2)), -- 0: Draft, 1: Published, 2: Archived
    title VARCHAR(255) NOT NULL,
    created_by BIGINT REFERENCES teachers(teacherid) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes > 0),
    question_count INTEGER NOT NULL CHECK (question_count >= 0)
);

CREATE TABLE sessions_in_rooms (
    id BIGSERIAL NOT NULL PRIMARY KEY, 
    start_time TIMESTAMPTZ NOT NULL,
    end_time TIMESTAMPTZ NOT NULL,
    session_name VARCHAR(255) NOT NULL,
    status BIGINT NOT NULL CHECK (status IN (0, 1, 2)), -- 0: Scheduled, 1: Active, 2: Completed
    belong_to_room BIGINT NOT NULL REFERENCES exam_rooms(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    have_exam BIGINT REFERENCES exams(id) ON DELETE SET NULL
);

CREATE TABLE exam_questions (
    exam_id BIGINT NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
    question_id BIGINT NOT NULL REFERENCES questions(id),
    PRIMARY KEY (exam_id, question_id)
);

CREATE TABLE attempts (
    id BIGSERIAL PRIMARY KEY,
    start_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    end_at TIMESTAMPTZ,
    score NUMERIC(5, 2),
    status BIGINT NOT NULL CHECK (status IN (0, 1, 2)), -- 0: In Progress, 1: Completed, 2: Abandoned
    violation_count BIGINT NOT NULL DEFAULT 0,
    user_work BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    belong_to_session BIGINT NOT NULL REFERENCES sessions_in_rooms(id) ON DELETE CASCADE
);

CREATE TABLE special_event (
    id BIGSERIAL PRIMARY KEY,
    occured_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    event_type VARCHAR(100) NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    belong_to_attempt BIGINT NOT NULL REFERENCES attempts(id) ON DELETE CASCADE
);

CREATE TABLE attempt_question (
    id BIGSERIAL NOT NULL PRIMARY KEY, 
    attempt_id BIGINT NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
    question_id BIGINT NOT NULL REFERENCES questions(id),
    UNIQUE(attempt_id, question_id)
);

CREATE TABLE answers (
    id BIGSERIAL PRIMARY KEY,
    answer_text TEXT,
    score NUMERIC(5, 2),
    is_correct BOOLEAN,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    belong_to_attempt_question BIGINT NOT NULL REFERENCES attempt_question(id) ON DELETE CASCADE
);

CREATE TABLE answer_options (
    answer_id BIGINT NOT NULL REFERENCES answers(id) ON DELETE CASCADE,
    option_id BIGINT NOT NULL REFERENCES question_options(id) ON DELETE CASCADE,
    PRIMARY KEY (answer_id, option_id)
);

CREATE TABLE activity_logs (
    id BIGSERIAL PRIMARY KEY,
    actor_user_id BIGINT REFERENCES users(id),
    action VARCHAR(100) NOT NULL,
    target_type VARCHAR(100),
    target_id VARCHAR(100),
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

