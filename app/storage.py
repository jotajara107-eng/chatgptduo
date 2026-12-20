"""SQLite persistence for conversations and messages."""

import sqlite3
from pathlib import Path
from typing import Any


class Storage:
    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self) -> None:
        with self.connect() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    captain TEXT NOT NULL DEFAULT 'chatgpt_1',
                    mode TEXT NOT NULL DEFAULT 'sequential',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                    speaker TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE INDEX IF NOT EXISTS idx_messages_conversation
                    ON messages(conversation_id, id);
                """
            )

    def create_conversation(self, title: str, captain: str, mode: str) -> dict[str, Any]:
        with self.connect() as db:
            cursor = db.execute(
                "INSERT INTO conversations (title, captain, mode) VALUES (?, ?, ?)",
                (title, captain, mode),
            )
            row = db.execute(
                "SELECT * FROM conversations WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return dict(row)

    def list_conversations(self) -> list[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT c.*, (SELECT content FROM messages m WHERE m.conversation_id=c.id "
                "ORDER BY m.id DESC LIMIT 1) AS last_message "
                "FROM conversations c ORDER BY c.updated_at DESC, c.id DESC"
            ).fetchall()
            return [dict(row) for row in rows]

    def get_conversation(self, conversation_id: int) -> dict[str, Any] | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            if row is None:
                return None
            result = dict(row)
            messages = db.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY id",
                (conversation_id,),
            ).fetchall()
            result["messages"] = [dict(message) for message in messages]
            return result

    def add_message(self, conversation_id: int, speaker: str, content: str) -> dict[str, Any]:
        with self.connect() as db:
            cursor = db.execute(
                "INSERT INTO messages (conversation_id, speaker, content) VALUES (?, ?, ?)",
                (conversation_id, speaker, content),
            )
            db.execute(
                "UPDATE conversations SET updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (conversation_id,),
            )
            row = db.execute(
                "SELECT * FROM messages WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return dict(row)
