CREATE TABLE users (
    id BIGSERIAL PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    email VARCHAR(255) UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('ADMIN', 'TEACHER', 'STUDENT')),
    is_locked BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE subjects (
    id BIGSERIAL PRIMARY KEY,
    code VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL
);

CREATE TABLE questions (
    id BIGSERIAL PRIMARY KEY,
    code VARCHAR(50) NOT NULL UNIQUE,
    subject_id BIGINT NOT NULL REFERENCES subjects(id),
    author_id BIGINT NOT NULL REFERENCES users(id),
    question_type VARCHAR(30) NOT NULL CHECK (question_type IN ('SINGLE_CHOICE','TRUE_FALSE','SHORT_ANSWER')),
    difficulty VARCHAR(30) NOT NULL CHECK (difficulty IN ('RECOGNIZE','UNDERSTAND','APPLY','ADVANCED')),
    content TEXT NOT NULL,
    correct_short_answer TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE question_options (
    id BIGSERIAL PRIMARY KEY,
    question_id BIGINT NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    option_key VARCHAR(10) NOT NULL,
    content TEXT NOT NULL,
    is_correct BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE(question_id, option_key)
);

CREATE TABLE exams (
    id BIGSERIAL PRIMARY KEY,
    code VARCHAR(50) NOT NULL UNIQUE,
    title VARCHAR(255) NOT NULL,
    subject_id BIGINT NOT NULL REFERENCES subjects(id),
    owner_teacher_id BIGINT NOT NULL REFERENCES users(id),
    question_count INTEGER NOT NULL CHECK (question_count > 0),
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes > 0),
    scheduled_start TIMESTAMPTZ,
    scheduled_end TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT','PUBLISHED','IN_PROGRESS','CLOSED')),
    source_exam_id BIGINT REFERENCES exams(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE exam_questions (
    exam_id BIGINT NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
    question_id BIGINT NOT NULL REFERENCES questions(id),
    position INTEGER NOT NULL,
    points NUMERIC(7,2) NOT NULL DEFAULT 1 CHECK (points >= 0),
    PRIMARY KEY (exam_id, question_id),
    UNIQUE (exam_id, position)
);

CREATE TABLE exam_rooms (
    id BIGSERIAL PRIMARY KEY,
    room_code CHAR(6) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    subject_id BIGINT NOT NULL REFERENCES subjects(id),
    term_name VARCHAR(100),
    mode VARCHAR(20) NOT NULL CHECK (mode IN ('REAL','PRACTICE')),
    visibility VARCHAR(20) NOT NULL CHECK (visibility IN ('PRIVATE','PUBLIC')),
    owner_teacher_id BIGINT NOT NULL REFERENCES users(id),
    room_password_hash VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE room_exam_sessions (
    id BIGSERIAL PRIMARY KEY,
    room_id BIGINT NOT NULL REFERENCES exam_rooms(id),
    exam_id BIGINT NOT NULL REFERENCES exams(id),
    session_name VARCHAR(100) NOT NULL,
    scheduled_start TIMESTAMPTZ NOT NULL,
    scheduled_end TIMESTAMPTZ NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'SCHEDULED' CHECK (status IN ('SCHEDULED','IN_PROGRESS','FINISHED','CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (scheduled_end > scheduled_start)
);

CREATE TABLE room_members (
    room_id BIGINT NOT NULL REFERENCES exam_rooms(id) ON DELETE CASCADE,
    student_id BIGINT NOT NULL REFERENCES users(id),
    invited_by BIGINT REFERENCES users(id),
    joined_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    PRIMARY KEY (room_id, student_id)
);

CREATE TABLE attempts (
    id BIGSERIAL PRIMARY KEY,
    session_id BIGINT NOT NULL REFERENCES room_exam_sessions(id),
    student_id BIGINT NOT NULL REFERENCES users(id),
    started_at TIMESTAMPTZ,
    deadline_at TIMESTAMPTZ,
    submitted_at TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL DEFAULT 'NOT_STARTED' CHECK (status IN ('NOT_STARTED','IN_PROGRESS','SUBMITTED','TIMED_OUT','CANCELLED')),
    score NUMERIC(8,2),
    violation_count INTEGER NOT NULL DEFAULT 0 CHECK (violation_count >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(session_id, student_id)
);

CREATE TABLE attempt_answers (
    attempt_id BIGINT NOT NULL REFERENCES attempts(id) ON DELETE CASCADE,
    question_id BIGINT NOT NULL REFERENCES questions(id),
    answer_json JSONB NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (attempt_id, question_id)
);

CREATE TABLE violations (
    id BIGSERIAL PRIMARY KEY,
    attempt_id BIGINT NOT NULL REFERENCES attempts(id),
    event_type VARCHAR(80) NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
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

CREATE INDEX idx_questions_subject_type_difficulty ON questions(subject_id, question_type, difficulty);
CREATE INDEX idx_exams_owner_status ON exams(owner_teacher_id, status);
CREATE INDEX idx_room_sessions_room_status ON room_exam_sessions(room_id, status);
CREATE INDEX idx_attempts_student ON attempts(student_id, created_at DESC);
CREATE INDEX idx_violations_attempt ON violations(attempt_id, recorded_at);
CREATE INDEX idx_activity_logs_created ON activity_logs(created_at DESC);
