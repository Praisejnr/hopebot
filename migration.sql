ALTER TABLE users ADD COLUMN followup_count INTEGER DEFAULT 0;

ALTER TABLE users ADD COLUMN next_followup INTEGER;

ALTER TABLE users ADD COLUMN followup_status TEXT DEFAULT 'active';

CREATE INDEX IF NOT EXISTS idx_users_next_followup
ON users(followup_status, next_followup);