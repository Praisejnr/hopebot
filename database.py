from datetime import datetime, timezone


FOLLOWUP_INTERVALS = [
    24 * 60 * 60,       # 24 hours
    48 * 60 * 60,       # 48 hours
    72 * 60 * 60,       # 72 hours
    7 * 24 * 60 * 60    # 7 days
]


def current_timestamp():
    return int(datetime.now(timezone.utc).timestamp())


def current_day_key():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


async def user_exists(db, user_id):
    result = await db.prepare("""
        SELECT 1 FROM users WHERE user_id = ? LIMIT 1
    """).bind(str(user_id)).first()

    return result is not None


async def save_or_update_user(db, user_id, name, last_checked):

    next_followup = last_checked + FOLLOWUP_INTERVALS[0]

    await db.prepare("""
        INSERT INTO users (
            user_id,
            name,
            last_checked,
            followup_count,
            next_followup,
            followup_status
        )
        VALUES (?, ?, ?, 0, ?, 'active')

        ON CONFLICT(user_id) DO UPDATE SET
            name = excluded.name,
            last_checked = excluded.last_checked,
            followup_count = 0,
            next_followup = excluded.next_followup,
            followup_status = 'active'
    """).bind(
        str(user_id),
        name,
        last_checked,
        next_followup
    ).run()


async def check_ai_quota(db, user_id, cooldown_seconds, daily_cap):

    row = await db.prepare("""
        SELECT last_ai_ts, ai_day, ai_count_today
        FROM users WHERE user_id = ?
    """).bind(str(user_id)).first()

    if not row:
        return False, "not_registered"

    last_ai_ts = row.get("last_ai_ts") or 0
    ai_day = row.get("ai_day") or ""
    ai_count_today = row.get("ai_count_today") or 0

    today = current_day_key()

    if ai_day != today:
        ai_count_today = 0

    if ai_count_today >= daily_cap:
        return False, "daily_cap"

    elapsed = current_timestamp() - last_ai_ts

    if elapsed < cooldown_seconds:
        return False, f"cooldown:{cooldown_seconds - elapsed}"

    return True, "ok"


async def record_ai_usage(db, user_id):

    now = current_timestamp()
    today = current_day_key()

    await db.prepare("""
        UPDATE users
        SET
            last_ai_ts = ?,
            ai_day = ?,
            ai_count_today = CASE
                WHEN ai_day = ? THEN ai_count_today + 1
                ELSE 1
            END
        WHERE user_id = ?
    """).bind(
        now,
        today,
        today,
        str(user_id)
    ).run()


async def get_due_users(db, now):

    result = await db.prepare("""
        SELECT
            user_id,
            name,
            last_checked,
            followup_count,
            next_followup
        FROM users
        WHERE followup_status = 'active'
        AND next_followup IS NOT NULL
        AND next_followup <= ?
        AND followup_count < 4
    """).bind(now).all()

    return result.results


async def record_followup_sent(db, user_id, current_count, next_timestamp):

    new_count = current_count + 1

    if new_count >= 4:

        await db.prepare("""
            UPDATE users
            SET
                followup_count = 4,
                next_followup = NULL,
                followup_status = 'paused'
            WHERE user_id = ?
            AND followup_count = ?
        """).bind(
            str(user_id),
            current_count
        ).run()

    else:

        await db.prepare("""
            UPDATE users
            SET
                followup_count = ?,
                next_followup = ?
            WHERE user_id = ?
            AND followup_count = ?
        """).bind(
            new_count,
            next_timestamp,
            str(user_id),
            current_count
        ).run()