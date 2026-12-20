"""Persistent project context and event history for CHATGPT TEAM LINK."""

import json
import sqlite3
from pathlib import Path
from typing import Any


PROJECT_STATUSES = {"active", "paused", "completed"}


class ProjectMemory:
    """Stores project goals, requirements, deliverables and team events."""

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

    @staticmethod
    def _text(value: Any, field: str, limit: int) -> str:
        value = str(value or "").strip()
        if not value:
            raise ValueError(f"{field} no puede estar vacío")
        if len(value) > limit:
            raise ValueError(f"{field} supera el límite de {limit} caracteres")
        return value

    @staticmethod
    def _string_list(value: Any, field: str) -> list[str]:
        if not isinstance(value, list) or not value:
            raise ValueError(f"{field} debe ser una lista no vacía")
        result = []
        for item in value:
            if not isinstance(item, str) or not item.strip():
                raise ValueError(f"{field} contiene un elemento no válido")
            item = item.strip()
            if len(item) > 4000:
                raise ValueError(f"Un elemento de {field} supera 4.000 caracteres")
            result.append(item)
        if len(result) > 100:
            raise ValueError(f"{field} no puede contener más de 100 elementos")
        return result

    def initialize(self) -> None:
        with self.connect() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS project_memory (
                    conversation_id INTEGER PRIMARY KEY
                        REFERENCES conversations(id) ON DELETE CASCADE,
                    project_name TEXT NOT NULL,
                    objective TEXT NOT NULL,
                    requirements_json TEXT NOT NULL,
                    deliverable TEXT NOT NULL,
                    acceptance_criteria_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active'
                        CHECK(status IN ('active', 'paused', 'completed')),
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS project_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL
                        REFERENCES conversations(id) ON DELETE CASCADE,
                    event_type TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE INDEX IF NOT EXISTS idx_project_events_conversation
                    ON project_events(conversation_id, id);
                """
            )

    def save_project(
        self,
        conversation_id: int,
        project_name: str,
        objective: str,
        requirements: list[str],
        deliverable: str,
        acceptance_criteria: list[str],
    ) -> dict[str, Any]:
        project_name = self._text(project_name, "Nombre del proyecto", 200)
        objective = self._text(objective, "Objetivo", 10000)
        deliverable = self._text(deliverable, "Resultado esperado", 10000)
        requirements = self._string_list(requirements, "Requisitos")
        acceptance_criteria = self._string_list(
            acceptance_criteria, "Criterios de aceptación"
        )

        with self.connect() as db:
            db.execute(
                """
                INSERT INTO project_memory (
                    conversation_id, project_name, objective,
                    requirements_json, deliverable, acceptance_criteria_json
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(conversation_id) DO UPDATE SET
                    project_name = excluded.project_name,
                    objective = excluded.objective,
                    requirements_json = excluded.requirements_json,
                    deliverable = excluded.deliverable,
                    acceptance_criteria_json = excluded.acceptance_criteria_json,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    conversation_id,
                    project_name,
                    objective,
                    json.dumps(requirements, ensure_ascii=False),
                    deliverable,
                    json.dumps(acceptance_criteria, ensure_ascii=False),
                ),
            )
        return self.get_project(conversation_id)

    def get_project(self, conversation_id: int) -> dict[str, Any] | None:
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM project_memory WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
        if row is None:
            return None
        result = dict(row)
        result["requirements"] = json.loads(result.pop("requirements_json"))
        result["acceptance_criteria"] = json.loads(
            result.pop("acceptance_criteria_json")
        )
        return result

    def set_status(self, conversation_id: int, status: str) -> dict[str, Any] | None:
        if status not in PROJECT_STATUSES:
            raise ValueError("Estado del proyecto no válido")
        with self.connect() as db:
            cursor = db.execute(
                """
                UPDATE project_memory
                   SET status = ?, updated_at = CURRENT_TIMESTAMP
                 WHERE conversation_id = ?
                """,
                (status, conversation_id),
            )
            if cursor.rowcount != 1:
                return None
        return self.get_project(conversation_id)

    def add_event(
        self,
        conversation_id: int,
        event_type: str,
        actor: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        event_type = self._text(event_type, "Tipo de evento", 100)
        actor = self._text(actor, "Actor", 100)
        if not isinstance(payload, dict):
            raise ValueError("El contenido del evento debe ser un objeto")
        try:
            payload_json = json.dumps(payload, ensure_ascii=False)
        except (TypeError, ValueError) as exc:
            raise ValueError("El contenido del evento no es JSON válido") from exc
        if len(payload_json) > 50000:
            raise ValueError("El evento supera el límite de 50.000 caracteres")

        with self.connect() as db:
            cursor = db.execute(
                """
                INSERT INTO project_events
                    (conversation_id, event_type, actor, payload_json)
                VALUES (?, ?, ?, ?)
                """,
                (conversation_id, event_type, actor, payload_json),
            )
            row = db.execute(
                "SELECT * FROM project_events WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
        result = dict(row)
        result["payload"] = json.loads(result.pop("payload_json"))
        return result

    def list_events(
        self, conversation_id: int, limit: int = 100
    ) -> list[dict[str, Any]]:
        if not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("El límite debe estar entre 1 y 500")
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT * FROM project_events
                 WHERE conversation_id = ?
                 ORDER BY id DESC LIMIT ?
                """,
                (conversation_id, limit),
            ).fetchall()
        events = []
        for row in reversed(rows):
            event = dict(row)
            event["payload"] = json.loads(event.pop("payload_json"))
            events.append(event)
        return events
