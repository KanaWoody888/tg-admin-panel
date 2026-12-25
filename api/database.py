"""Работа с базой SQLite.

На Vercel писать можно только в /tmp, поэтому база живёт там.
Внимание: /tmp на Vercel очищается — данные не сохраняются надолго.
"""

import datetime
import os
import sqlite3

DB_PATH = os.environ.get("DB_PATH", "/tmp/bot.db")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id    INTEGER PRIMARY KEY,
                username   TEXT,
                first_name TEXT,
                joined_at  TEXT,
                is_banned  INTEGER DEFAULT 0
            )
        """)


def is_banned(user_id: int) -> bool:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT is_banned FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()
        return bool(row and row["is_banned"])
    finally:
        conn.close()


def set_ban(user_id: int, banned: bool) -> bool:
    """Банит или разбанивает пользователя. Возвращает True, если он найден."""
    conn = get_conn()
    try:
        cur = conn.execute(
            "UPDATE users SET is_banned = ? WHERE user_id = ?",
            (int(banned), user_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def get_stats() -> dict:
    today = datetime.date.today().isoformat()
    conn = get_conn()
    try:
        total = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        banned = conn.execute(
            "SELECT COUNT(*) FROM users WHERE is_banned = 1"
        ).fetchone()[0]
        today_cnt = conn.execute(
            "SELECT COUNT(*) FROM users WHERE substr(joined_at, 1, 10) = ?", (today,)
        ).fetchone()[0]
    finally:
        conn.close()
    return {"total": total, "banned": banned, "today": today_cnt}


def get_users_page(page: int, per_page: int) -> tuple[int, list[dict]]:
    conn = get_conn()
    try:
        total = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        rows = conn.execute(
            "SELECT * FROM users ORDER BY joined_at DESC LIMIT ? OFFSET ?",
            (per_page, page * per_page),
        ).fetchall()
    finally:
        conn.close()
    return total, [dict(r) for r in rows]


def get_user(user_id: int) -> dict | None:
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def all_user_ids() -> list[int]:
    conn = get_conn()
    try:
        rows = conn.execute("SELECT user_id FROM users WHERE is_banned = 0").fetchall()
        return [r["user_id"] for r in rows]
    finally:
        conn.close()
