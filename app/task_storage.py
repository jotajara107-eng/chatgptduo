"""Persistent SQLite queue for tasks assigned to team agents."""

import sqlite3
from pathlib import Path
from typing import Any

VALID_AGENTS = {"chatgpt_1", "chatgpt_2"}
VALID_STATUSES = {"pending", "in_progress", "completed", "failed"}


class TaskStorage:
    """Stores supervised agent tasks in the existing application database."""

    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.database_path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA busy_timeout = 10000")
        return db

    def initialize(self) -> None:
        with self.connect() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL
                        REFERENCES conversations(id) ON DELETE CASCADE,
                    assigned_to TEXT NOT NULL
                        CHECK (assigned_to IN ('chatgpt_1', 'chatgpt_2')),
                    instruction TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK (status IN ('pending', 'in_progress', 'completed', 'failed')),
                    result TEXT,
                    error TEXT,
                    claimed_by TEXT,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    claimed_at TEXT,
                    completed_at TEXT
                )
                """
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_tasks_agent_status "
                "ON tasks(assigned_to, status, id)"
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_tasks_conversation "
                "ON tasks(conversation_id, id)"
            )

    def create_task(
        self, conversation_id: int, assigned_to: str, instruction: str
    ) -> dict[str, Any]:
        if assigned_to not in VALID_AGENTS:
            raise ValueError("Agente asignado no válido")
        instruction = str(instruction).strip()
        if not instruction:
            raise ValueError("La instrucción no puede estar vacía")
        if len(instruction) > 20000:
            raise ValueError("La instrucción supera el límite de 20.000 caracteres")

        with self.connect() as db:
            cursor = db.execute(
                "INSERT INTO tasks (conversation_id, assigned_to, instruction) "
                "VALUES (?, ?, ?)",
                (conversation_id, assigned_to, instruction),
            )
            row = db.execute(
                "SELECT * FROM tasks WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return dict(row)

    def get_task(self, task_id: int) -> dict[str, Any] | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            return dict(row) if row is not None else None

    def list_conversation_tasks(self, conversation_id: int) -> list[dict[str, Any]]:
        with self.connect() as db:
            rows = db.execute(
                "SELECT * FROM tasks WHERE conversation_id = ? ORDER BY id",
                (conversation_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def list_agent_tasks(
        self, agent_id: str, status: str | None = None
    ) -> list[dict[str, Any]]:
        if agent_id not in VALID_AGENTS:
            raise ValueError("Agente no válido")
        if status is not None and status not in VALID_STATUSES:
            raise ValueError("Estado de tarea no válido")
        with self.connect() as db:
            if status is None:
                rows = db.execute(
                    "SELECT * FROM tasks WHERE assigned_to = ? ORDER BY id",
                    (agent_id,),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT * FROM tasks WHERE assigned_to = ? AND status = ? ORDER BY id",
                    (agent_id, status),
                ).fetchall()
            return [dict(row) for row in rows]

    def claim_task(self, task_id: int, agent_id: str) -> dict[str, Any] | None:
        """Atomically claim a pending task assigned to this agent."""
        if agent_id not in VALID_AGENTS:
            raise ValueError("Agente no válido")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            cursor = db.execute(
                """
                UPDATE tasks
                   SET status = 'in_progress',
                       claimed_by = ?,
                       claimed_at = CURRENT_TIMESTAMP,
                       updated_at = CURRENT_TIMESTAMP
                 WHERE id = ?
                   AND assigned_to = ?
                   AND status = 'pending'
                """,
                (agent_id, task_id, agent_id),
            )
            if cursor.rowcount != 1:
                return None
            row = db.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            return dict(row)

    def complete_task(
        self, task_id: int, agent_id: str, result: str
    ) -> dict[str, Any] | None:
        if agent_id not in VALID_AGENTS:
            raise ValueError("Agente no válido")
        result = str(result).strip()
        if not result:
            raise ValueError("El resultado no puede estar vacío")
        if len(result) > 50000:
            raise ValueError("El resultado supera el límite de 50.000 caracteres")
        with self.connect() as db:
            cursor = db.execute(
                """
                UPDATE tasks
                   SET status = 'completed',
                       result = ?,
                       error = NULL,
                       completed_at = CURRENT_TIMESTAMP,
                       updated_at = CURRENT_TIMESTAMP
                 WHERE id = ?
                   AND assigned_to = ?
                   AND claimed_by = ?
                   AND status = 'in_progress'
                """,
                (result, task_id, agent_id, agent_id),
            )
            if cursor.rowcount != 1:
                return None
            row = db.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            return dict(row)

    def fail_task(
        self, task_id: int, agent_id: str, error_message: str
    ) -> dict[str, Any] | None:
        if agent_id not in VALID_AGENTS:
            raise ValueError("Agente no válido")
        error_message = str(error_message).strip()
        if not error_message:
            raise ValueError("El motivo del fallo no puede estar vacío")
        if len(error_message) > 10000:
            raise ValueError("El motivo del fallo supera el límite de 10.000 caracteres")
        with self.connect() as db:
            cursor = db.execute(
                """
                UPDATE tasks
                   SET status = 'failed',
                       error = ?,
                       completed_at = CURRENT_TIMESTAMP,
                       updated_at = CURRENT_TIMESTAMP
                 WHERE id = ?
                   AND assigned_to = ?
                   AND claimed_by = ?
                   AND status = 'in_progress'
                """,
                (error_message, task_id, agent_id, agent_id),
            )
            if cursor.rowcount != 1:
                return None
            row = db.execute(
                "SELECT * FROM tasks WHERE id = ?", (task_id,)
            ).fetchone()
            return dict(row)
