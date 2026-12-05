"""Database layer for tg-autoreply using aiosqlite."""

import aiosqlite
import asyncio
import time
from pathlib import Path
from typing import Optional
from contextlib import asynccontextmanager

from .config import get_config


DB_PATH = Path(__file__).parent.parent / "data" / "bot.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS messages (
    chat_id INTEGER NOT NULL,
    msg_id INTEGER NOT NULL,
    from_me INTEGER NOT NULL,
    text TEXT,
    ts INTEGER NOT NULL,
    PRIMARY KEY (chat_id, msg_id)
);

CREATE INDEX IF NOT EXISTS idx_messages_chat_ts ON messages(chat_id, ts DESC);

CREATE TABLE IF NOT EXISTS chats (
    chat_id INTEGER PRIMARY KEY,
    title TEXT,
    username TEXT,
    mode TEXT DEFAULT 'review',
    blocked INTEGER DEFAULT 0,
    bot_replies_in_a_row INTEGER DEFAULT 0,
    updated_ts INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS drafts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    in_msg_id INTEGER NOT NULL,
    reply TEXT NOT NULL,
    created_ts INTEGER NOT NULL,
    status TEXT DEFAULT 'pending',
    dm_msg_id INTEGER,
    FOREIGN KEY (chat_id) REFERENCES chats(chat_id)
);

CREATE INDEX IF NOT EXISTS idx_drafts_chat_status ON drafts(chat_id, status);

CREATE TABLE IF NOT EXISTS scheduled_sends (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    send_at INTEGER NOT NULL,
    status TEXT DEFAULT 'pending',
    business_connection_id TEXT,
    created_ts INTEGER NOT NULL,
    FOREIGN KEY (chat_id) REFERENCES chats(chat_id)
);

CREATE INDEX IF NOT EXISTS idx_scheduled_sends_send_at ON scheduled_sends(send_at, status);

CREATE TABLE IF NOT EXISTS state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


class Database:
    """Async database wrapper."""
    
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._pool: Optional[aiosqlite.Connection] = None
        self._lock = asyncio.Lock()
    
    async def connect(self) -> None:
        """Initialize database connection and schema."""
        async with self._lock:
            if self._pool is not None:
                return
            self._pool = await aiosqlite.connect(self.db_path)
            self._pool.row_factory = aiosqlite.Row
            await self._pool.executescript(SCHEMA)
            await self._pool.commit()
            await self._purge_old_messages()
    
    async def close(self) -> None:
        """Close database connection."""
        async with self._lock:
            if self._pool is not None:
                await self._pool.close()
                self._pool = None
    
    @asynccontextmanager
    async def transaction(self):
        """Transaction context manager."""
        if self._pool is None:
            await self.connect()
        async with self._pool.execute("BEGIN") as _:
            try:
                yield self._pool
                await self._pool.commit()
            except Exception:
                await self._pool.rollback()
                raise
    
    async def execute(self, query: str, params: tuple = ()) -> aiosqlite.Cursor:
        """Execute a query."""
        if self._pool is None:
            await self.connect()
        return await self._pool.execute(query, params)
    
    async def fetchone(self, query: str, params: tuple = ()) -> Optional[aiosqlite.Row]:
        """Fetch one row."""
        cursor = await self.execute(query, params)
        return await cursor.fetchone()
    
    async def fetchall(self, query: str, params: tuple = ()) -> list[aiosqlite.Row]:
        """Fetch all rows."""
        cursor = await self.execute(query, params)
        return await cursor.fetchall()
    # --- Messages ---

    async def save_message(self, chat_id: int, msg_id: int, from_me: bool, text: Optional[str], ts: int) -> None:
        """Save a message to history."""
        await self.execute(
            "INSERT OR REPLACE INTO messages (chat_id, msg_id, from_me, text, ts) VALUES (?, ?, ?, ?, ?)",
            (chat_id, msg_id, int(from_me), text, ts)
        )
        await self._pool.commit()

    async def get_history(self, chat_id: int, limit: int) -> list[dict]:
        """Get recent message history for a chat."""
        rows = await self.fetchall(
            "SELECT from_me, text, ts FROM messages WHERE chat_id = ? ORDER BY ts DESC LIMIT ?",
            (chat_id, limit)
        )
        return [{"from_me": bool(r["from_me"]), "text": r["text"], "ts": r["ts"]} for r in reversed(rows)]

    async def get_last_my_message_ts(self, chat_id: int) -> Optional[int]:
        """Get timestamp of the last message from me in a chat."""
        row = await self.fetchone(
            "SELECT ts FROM messages WHERE chat_id = ? AND from_me = 1 ORDER BY ts DESC LIMIT 1",
            (chat_id,)
        )
        return row["ts"] if row else None

    async def _purge_old_messages(self) -> None:
        """Delete messages older than retention period."""
        config = get_config()
        cutoff = int(time.time()) - config.history_retention_days * 86400
        await self.execute("DELETE FROM messages WHERE ts < ?", (cutoff,))
        await self._pool.commit()

    # --- Chats ---

    async def upsert_chat(self, chat_id: int, title: Optional[str] = None, username: Optional[str] = None) -> None:
        """Insert or update chat info."""
        now = int(time.time())
        await self.execute(
            """INSERT INTO chats (chat_id, title, username, updated_ts) 
               VALUES (?, ?, ?, ?)
               ON CONFLICT(chat_id) DO UPDATE SET 
               title = COALESCE(?, title), username = COALESCE(?, username), updated_ts = ?""",
            (chat_id, title, username, now, title, username, now)
        )
        await self._pool.commit()

    async def get_chat(self, chat_id: int) -> Optional[dict]:
        """Get chat info."""
        row = await self.fetchone("SELECT * FROM chats WHERE chat_id = ?", (chat_id,))
        return dict(row) if row else None

    async def set_chat_mode(self, chat_id: int, mode: str) -> None:
        """Set chat mode (review/auto)."""
        await self.execute(
            "UPDATE chats SET mode = ?, updated_ts = ? WHERE chat_id = ?",
            (mode, int(time.time()), chat_id)
        )
        await self._pool.commit()

    async def set_chat_blocked(self, chat_id: int, blocked: bool) -> None:
        """Set chat blocked status."""
        await self.execute(
            "UPDATE chats SET blocked = ?, updated_ts = ? WHERE chat_id = ?",
            (int(blocked), int(time.time()), chat_id)
        )
        await self._pool.commit()

    async def increment_bot_replies(self, chat_id: int) -> int:
        """Increment bot replies counter and return new value."""
        await self.execute(
            "UPDATE chats SET bot_replies_in_a_row = bot_replies_in_a_row + 1, updated_ts = ? WHERE chat_id = ?",
            (int(time.time()), chat_id)
        )
        await self._pool.commit()
        row = await self.fetchone("SELECT bot_replies_in_a_row FROM chats WHERE chat_id = ?", (chat_id,))
        return row["bot_replies_in_a_row"] if row else 0

    async def reset_bot_replies(self, chat_id: int) -> None:
        """Reset bot replies counter."""
        await self.execute(
            "UPDATE chats SET bot_replies_in_a_row = 0, updated_ts = ? WHERE chat_id = ?",
            (int(time.time()), chat_id)
        )
        await self._pool.commit()

    async def get_recent_chats(self, limit: int = 20) -> list[dict]:
        """Get recent chats with their modes."""
        rows = await self.fetchall(
            "SELECT chat_id, title, username, mode, blocked, bot_replies_in_a_row FROM chats ORDER BY updated_ts DESC LIMIT ?",
            (limit,)
        )
        return [dict(r) for r in rows]

    # --- Drafts ---

    async def create_draft(self, chat_id: int, in_msg_id: int, reply: str, dm_msg_id: Optional[int] = None) -> int:
        """Create a new draft."""
        now = int(time.time())
        cursor = await self.execute(
            "INSERT INTO drafts (chat_id, in_msg_id, reply, created_ts, status, dm_msg_id) VALUES (?, ?, ?, ?, 'pending', ?)",
            (chat_id, in_msg_id, reply, now, dm_msg_id)
        )
        await self._pool.commit()
        return cursor.lastrowid

    async def get_draft(self, draft_id: int) -> Optional[dict]:
        """Get draft by ID."""
        row = await self.fetchone("SELECT * FROM drafts WHERE id = ?", (draft_id,))
        return dict(row) if row else None

    async def get_pending_draft_for_chat(self, chat_id: int) -> Optional[dict]:
        """Get pending draft for a chat."""
        row = await self.fetchone(
            "SELECT * FROM drafts WHERE chat_id = ? AND status = 'pending' ORDER BY created_ts DESC LIMIT 1",
            (chat_id,)
        )
        return dict(row) if row else None

    async def update_draft_status(self, draft_id: int, status: str) -> None:
        """Update draft status."""
        await self.execute("UPDATE drafts SET status = ? WHERE id = ?", (status, draft_id))
        await self._pool.commit()

    async def update_draft_reply(self, draft_id: int, reply: str) -> None:
        """Update draft reply text."""
        await self.execute("UPDATE drafts SET reply = ? WHERE id = ?", (reply, draft_id))
        await self._pool.commit()

    async def update_draft_dm_msg_id(self, draft_id: int, dm_msg_id: int) -> None:
        """Update draft DM message ID."""
        await self.execute("UPDATE drafts SET dm_msg_id = ? WHERE id = ?", (dm_msg_id, draft_id))
        await self._pool.commit()

    async def expire_old_drafts(self, timeout_minutes: int) -> list[int]:
        """Expire drafts older than timeout, return expired draft IDs."""
        cutoff = int(time.time()) - timeout_minutes * 60
        rows = await self.fetchall(
            "SELECT id FROM drafts WHERE status = 'pending' AND created_ts < ?",
            (cutoff,)
        )
        draft_ids = [r["id"] for r in rows]
        if draft_ids:
            placeholders = ",".join("?" * len(draft_ids))
            await self.execute(f"UPDATE drafts SET status = 'expired' WHERE id IN ({placeholders})", tuple(draft_ids))
            await self._pool.commit()
        return draft_ids

    # --- Scheduled Sends ---

    async def schedule_send(self, chat_id: int, text: str, send_at: int, business_connection_id: str) -> int:
        """Schedule a message send."""
        now = int(time.time())
        cursor = await self.execute(
            "INSERT INTO scheduled_sends (chat_id, text, send_at, status, business_connection_id, created_ts) VALUES (?, ?, ?, 'pending', ?, ?)",
            (chat_id, text, send_at, business_connection_id, now)
        )
        await self._pool.commit()
        return cursor.lastrowid

    async def defer_scheduled_send(self, send_id: int, send_at: int) -> None:
        """Move a pending send to a later timestamp, e.g. after quiet hours."""
        await self.execute(
            "UPDATE scheduled_sends SET send_at = ? WHERE id = ? AND status = 'pending'",
            (send_at, send_id)
        )
        await self._pool.commit()

    async def get_pending_scheduled_sends(self) -> list[dict]:
        """Get all pending scheduled sends that are due."""
        now = int(time.time())
        rows = await self.fetchall(
            "SELECT * FROM scheduled_sends WHERE status = 'pending' AND send_at <= ? ORDER BY send_at",
            (now,)
        )
        return [dict(r) for r in rows]

    async def get_all_pending_scheduled_sends(self) -> list[dict]:
        """Get all pending scheduled sends (for startup recovery)."""
        rows = await self.fetchall(
            "SELECT * FROM scheduled_sends WHERE status = 'pending' ORDER BY send_at"
        )
        return [dict(r) for r in rows]

    async def mark_scheduled_send_sent(self, send_id: int) -> None:
        """Mark scheduled send as sent."""
        await self.execute("UPDATE scheduled_sends SET status = 'sent' WHERE id = ?", (send_id,))
        await self._pool.commit()

    async def mark_scheduled_send_failed(self, send_id: int) -> None:
        """Mark scheduled send as failed."""
        await self.execute("UPDATE scheduled_sends SET status = 'failed' WHERE id = ?", (send_id,))
        await self._pool.commit()

    async def cancel_scheduled_sends_for_chat(self, chat_id: int) -> None:
        """Cancel all pending scheduled sends for a chat."""
        await self.execute(
            "UPDATE scheduled_sends SET status = 'cancelled' WHERE chat_id = ? AND status = 'pending'",
            (chat_id,)
        )
        await self._pool.commit()

    async def cleanup_old_scheduled_sends(self, max_age_hours: int = 1) -> None:
        """Remove old scheduled sends that are past due by more than max_age_hours."""
        cutoff = int(time.time()) - max_age_hours * 3600
        await self.execute(
            "DELETE FROM scheduled_sends WHERE status = 'pending' AND send_at < ?",
            (cutoff,)
        )
        await self._pool.commit()

    # --- State ---

    async def set_state(self, key: str, value: str) -> None:
        """Set a state value."""
        await self.execute(
            "INSERT OR REPLACE INTO state (key, value) VALUES (?, ?)",
            (key, value)
        )
        await self._pool.commit()

    async def get_state(self, key: str, default: Optional[str] = None) -> Optional[str]:
        """Get a state value."""
        row = await self.fetchone("SELECT value FROM state WHERE key = ?", (key,))
        return row["value"] if row else default


_db_instance: Optional[Database] = None


async def get_db() -> Database:
    """Get global database instance."""
    global _db_instance
    if _db_instance is None:
        _db_instance = Database()
        await _db_instance.connect()
    return _db_instance


async def close_db() -> None:
    """Close global database instance."""
    global _db_instance
    if _db_instance is not None:
        await _db_instance.close()
        _db_instance = None
