from datetime import datetime
import sqlite3 as sq

db = "hope_bot.db"

def get_connection():
    return sq.connect(db)
    
def _ensure_column(cursor, table: str, column: str, col_type: str):
    cursor.execute(f"PRAGMA table_info({table})")
    existing = {row[1] for row in cursor.fetchall()}
    if column not in existing:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
    
def init_db():
    conn = get_connection()
    try:
        
        cursor = conn.cursor()
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL UNIQUE,
        name TEXT,
        last_checked INTEGER,
        last_ai_ts INTEGER DEFAULT 0,
        ai_day TEXT DEFAULT '',
        ai_count_today INTEGER DEFAULT 0)
        """)
        _ensure_column(cursor,  "users", "last_ai_ts", "INTEGER DEFAULT 0"),
        _ensure_column(cursor, "users", "ai_day",  "TEXT DEFAULT ''"),
        _ensure_column(cursor, "users", "ai_count_today", "INTEGER DEFAULT 0")
        print("Database created successfully.")
    
        conn.commit()
    finally:
        conn.close()
        
def current_day_key():
        return datetime.now().strftime("%Y-%m-%d")
        
def check_ai_quota(user_id: str, cooldown_seconds: int, daily_cap: int):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT last_ai_ts, ai_day, ai_count_today FROM users WHERE user_id = ?",
            (user_id,),
        )
        row = cursor.fetchone()
        if not row:
            return False, "not_registered"

        last_ai_ts, ai_day, ai_count_today = row
        last_ai_ts = last_ai_ts or 0
        ai_day = ai_day or ""
        ai_count_today = ai_count_today or 0
        today = current_day_key()

        if ai_day != today:
            ai_count_today = 0

        if ai_count_today >= daily_cap:
            return False, "daily_cap"

        elapsed = int(datetime.now().timestamp()) - last_ai_ts
        if elapsed < cooldown_seconds:
            return False, f"cooldown:{cooldown_seconds - elapsed}"

        return True, "ok"
    finally:
        conn.close()
            
def record_ai_usage(user_id: str):
        new_ts = int(datetime.now().timestamp())
        today = current_day_key()
        conn = get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute ("SELECT ai_day, ai_count_today FROM users WHERE user_id = ?", (user_id, ))
            row = cursor.fetchone()
            if not row:
                return
            ai_day, ai_count_today = row
            next_count = 1 if ai_day != today else (ai_count_today or 0) + 1
            cursor.execute("""
            UPDATE users SET last_ai_ts = ?, ai_day = ?, ai_count_today = ? WHERE user_id = ?
            """, (new_ts,  today,next_count,  user_id), )
            conn.commit()
        finally:
            conn.close()
        
def user_exists(user_id: str):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM users WHERE user_id = ? LIMIT 1", (user_id,))
        return cursor.fetchone() is not None
    finally:
        conn.close()
    
def save_or_update_user(user_id: str, name: str | None, last_checked: int):
    is_new = not user_exists(user_id)
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO users(user_id, name, last_checked) VALUES (?,?,?)
        ON CONFLICT(user_id) DO UPDATE SET
        name = excluded.name,
        last_checked = excluded.last_checked
        """,
        (user_id, name, last_checked))
        conn.commit()
    finally:
        conn.close()
    
def get_due_users(cutoff_timestamp: int):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
        SELECT user_id, name, last_checked FROM users WHERE last_checked IS NULL or last_checked <= ?
        """,
        (cutoff_timestamp, ),)
        return cursor.fetchall()
    finally:
        conn.close()