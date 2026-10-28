-- Giữ nguyên V1-V4 đã merge. Chuyển token cũ thành SHA-256 bằng hàm sẵn có PostgreSQL.
-- Không cần pgcrypto, không xóa tài khoản/phiên và token cũ còn hạn vẫn dùng được.
ALTER TABLE user_sessions ADD COLUMN token_hash VARCHAR(64);
UPDATE user_sessions SET token_hash = encode(sha256(convert_to(session_token, 'UTF8')), 'hex');
ALTER TABLE user_sessions ALTER COLUMN token_hash SET NOT NULL;
ALTER TABLE user_sessions ADD CONSTRAINT uq_user_sessions_token_hash UNIQUE (token_hash);
-- Xóa secret gốc và index liên quan cùng cột cũ. Ứng dụng tra token_hash từ đây.
ALTER TABLE user_sessions DROP COLUMN session_token;
