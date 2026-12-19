CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL UNIQUE,
    name TEXT,
    last_checked INTEGER,
    last_ai_ts INTEGER DEFAULT 0,
    ai_day TEXT DEFAULT '',
    ai_count_today INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_users_last_checked
ON users(last_checked);