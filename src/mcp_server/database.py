import aiosqlite
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).parent.parent.parent / "data" / "notes.db"


async def _get_db() -> aiosqlite.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = await aiosqlite.connect(str(DB_PATH))
    db.row_factory = aiosqlite.Row
    await db.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    await db.execute("""
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            remind_at TEXT NOT NULL,
            cron_expr TEXT,
            created_at TEXT NOT NULL,
            is_active INTEGER DEFAULT 1
        )
    """)
    await db.commit()
    return db


async def save_note(title: str, content: str) -> dict:
    now = datetime.now().isoformat()
    db = await _get_db()
    try:
        cursor = await db.execute(
            "INSERT INTO notes (title, content, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (title, content, now, now),
        )
        await db.commit()
        return {"id": cursor.lastrowid, "title": title, "message": "Note saved successfully."}
    finally:
        await db.close()


async def list_notes(limit: int = 20) -> list[dict]:
    db = await _get_db()
    try:
        cursor = await db.execute(
            "SELECT id, title, content, created_at FROM notes ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
        rows = await cursor.fetchall()
        return [{"id": r["id"], "title": r["title"], "content": r["content"][:100], "created_at": r["created_at"]} for r in rows]
    finally:
        await db.close()


async def search_notes(keyword: str) -> list[dict]:
    db = await _get_db()
    try:
        cursor = await db.execute(
            "SELECT id, title, content, created_at FROM notes WHERE title LIKE ? OR content LIKE ? ORDER BY created_at DESC",
            (f"%{keyword}%", f"%{keyword}%"),
        )
        rows = await cursor.fetchall()
        return [{"id": r["id"], "title": r["title"], "content": r["content"][:100], "created_at": r["created_at"]} for r in rows]
    finally:
        await db.close()


async def get_note(note_id: int) -> dict | None:
    db = await _get_db()
    try:
        cursor = await db.execute("SELECT * FROM notes WHERE id = ?", (note_id,))
        row = await cursor.fetchone()
        if row is None:
            return None
        return {"id": row["id"], "title": row["title"], "content": row["content"], "created_at": row["created_at"], "updated_at": row["updated_at"]}
    finally:
        await db.close()


async def delete_note(note_id: int) -> bool:
    db = await _get_db()
    try:
        cursor = await db.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        await db.commit()
        return cursor.rowcount > 0
    finally:
        await db.close()


# ── Reminders ──


async def save_reminder(user_id: int, message: str, remind_at: str, cron_expr: str | None = None) -> dict:
    now = datetime.now().isoformat()
    db = await _get_db()
    try:
        cursor = await db.execute(
            "INSERT INTO reminders (user_id, message, remind_at, cron_expr, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, message, remind_at, cron_expr, now),
        )
        await db.commit()
        return {"id": cursor.lastrowid, "message": message, "remind_at": remind_at}
    finally:
        await db.close()


async def list_reminders(user_id: int, active_only: bool = True) -> list[dict]:
    db = await _get_db()
    try:
        query = "SELECT id, message, remind_at, cron_expr, created_at FROM reminders WHERE user_id = ?"
        params: list = [user_id]
        if active_only:
            query += " AND is_active = 1"
        query += " ORDER BY remind_at ASC"
        cursor = await db.execute(query, params)
        rows = await cursor.fetchall()
        return [
            {"id": r["id"], "message": r["message"], "remind_at": r["remind_at"], "cron_expr": r["cron_expr"]}
            for r in rows
        ]
    finally:
        await db.close()


async def delete_reminder(reminder_id: int) -> bool:
    db = await _get_db()
    try:
        cursor = await db.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
        await db.commit()
        return cursor.rowcount > 0
    finally:
        await db.close()


async def deactivate_reminder(reminder_id: int) -> bool:
    db = await _get_db()
    try:
        cursor = await db.execute(
            "UPDATE reminders SET is_active = 0 WHERE id = ?", (reminder_id,),
        )
        await db.commit()
        return cursor.rowcount > 0
    finally:
        await db.close()


async def get_all_active_reminders() -> list[dict]:
    db = await _get_db()
    try:
        cursor = await db.execute(
            "SELECT id, user_id, message, remind_at, cron_expr FROM reminders WHERE is_active = 1"
        )
        rows = await cursor.fetchall()
        return [
            {"id": r["id"], "user_id": r["user_id"], "message": r["message"], "remind_at": r["remind_at"], "cron_expr": r["cron_expr"]}
            for r in rows
        ]
    finally:
        await db.close()
