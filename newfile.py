from datetime import datetime
from pathlib import Path
import sqlite3 as sq

# Looks for hope_bot.db in the same folder as this script
db_path = Path(__file__).resolve().parent / "hope_bot.db"

print(f"Checking path: {db_path}")
print(f"File exists: {db_path.exists()}")

if db_path.exists():
    conn = sq.connect(db_path)
    try:
        cursor = conn.cursor()

        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='users'"
        )
        table = cursor.fetchone()
        print(f"'users' table exists: {table is not None}")

        if table:
            cursor.execute("SELECT id, user_id, name, last_checked FROM users")
            rows = cursor.fetchall()
            print(f"Total saved users: {len(rows)}")

            for row_id, user_id, name, last_checked in rows:
                formatted_time = (
                    datetime.fromtimestamp(last_checked).strftime("%Y-%m-%d %H:%M:%S")
                    if last_checked
                    else "Never"
                )
                print(
                    f"  [{row_id}] user_id={user_id} | name={name} | last_checked={formatted_time}"
                )
    finally:
        conn.close()
