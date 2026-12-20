"""Persistent project planning and dependency management."""

import sqlite3
from pathlib import Path
from typing import Any

VALID_AGENTS = {"chatgpt_1", "chatgpt_2"}


class Planner:
    """Validates plans and releases tasks when their dependencies are complete.

    The Captain (LLM) designs the plan. This module only validates,
    persists and coordinates its execution.
    """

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
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS plans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL
                        REFERENCES conversations(id) ON DELETE CASCADE,
                    title TEXT NOT NULL,
                    objective TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active'
                        CHECK(status IN ('active', 'completed')),
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS plan_tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    plan_id INTEGER NOT NULL
                        REFERENCES plans(id) ON DELETE CASCADE,
                    task_key TEXT NOT NULL,
                    assigned_to TEXT NOT NULL
                        CHECK(assigned_to IN ('chatgpt_1', 'chatgpt_2')),
                    instruction TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK(status IN ('pending', 'queued', 'completed')),
                    queue_task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(plan_id, task_key)
                );

                CREATE TABLE IF NOT EXISTS plan_dependencies (
                    task_id INTEGER NOT NULL
                        REFERENCES plan_tasks(id) ON DELETE CASCADE,
                    depends_on_task_id INTEGER NOT NULL
                        REFERENCES plan_tasks(id) ON DELETE CASCADE,
                    PRIMARY KEY(task_id, depends_on_task_id),
                    CHECK(task_id != depends_on_task_id)
                );

                CREATE TABLE IF NOT EXISTS plan_failures (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    plan_id INTEGER NOT NULL
                        REFERENCES plans(id) ON DELETE CASCADE,
                    plan_task_id INTEGER NOT NULL
                        REFERENCES plan_tasks(id) ON DELETE CASCADE,
                    queue_task_id INTEGER NOT NULL UNIQUE
                        REFERENCES tasks(id) ON DELETE CASCADE,
                    reason TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE INDEX IF NOT EXISTS idx_plan_tasks_plan_status
                    ON plan_tasks(plan_id, status);
                CREATE INDEX IF NOT EXISTS idx_plan_dependencies_parent
                    ON plan_dependencies(depends_on_task_id);
                """
            )

            indexes = db.execute(
                "PRAGMA index_list('plan_failures')"
            ).fetchall()

            legacy_unique = False
            for index in indexes:
                if not index["unique"]:
                    continue
                columns = db.execute(
                    'PRAGMA index_info("' + index["name"] + '")'
                ).fetchall()
                if [column["name"] for column in columns] == ["plan_id"]:
                    legacy_unique = True
                    break

            if legacy_unique:
                db.execute(
                    "ALTER TABLE plan_failures RENAME TO plan_failures_legacy"
                )
                db.execute("""
                    CREATE TABLE plan_failures (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        plan_id INTEGER NOT NULL
                            REFERENCES plans(id) ON DELETE CASCADE,
                        plan_task_id INTEGER NOT NULL
                            REFERENCES plan_tasks(id) ON DELETE CASCADE,
                        queue_task_id INTEGER NOT NULL UNIQUE
                            REFERENCES tasks(id) ON DELETE CASCADE,
                        reason TEXT NOT NULL,
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                db.execute("""
                    INSERT INTO plan_failures
                        (id, plan_id, plan_task_id, queue_task_id,
                         reason, created_at)
                    SELECT id, plan_id, plan_task_id, queue_task_id,
                           reason, created_at
                    FROM plan_failures_legacy
                """)
                db.execute("DROP TABLE plan_failures_legacy")

            db.execute("""
                CREATE INDEX IF NOT EXISTS idx_plan_failures_plan
                ON plan_failures(plan_id)
            """)

    @staticmethod
    def _validate_plan(title: Any, objective: Any, tasks: Any):
        title = str(title or "").strip()
        objective = str(objective or "").strip()

        if not title or len(title) > 200:
            raise ValueError("El título debe tener entre 1 y 200 caracteres")
        if not objective or len(objective) > 10000:
            raise ValueError("El objetivo debe tener entre 1 y 10.000 caracteres")
        if not isinstance(tasks, list) or not tasks:
            raise ValueError("El plan debe contener al menos una tarea")
        if len(tasks) > 100:
            raise ValueError("Un plan no puede superar las 100 tareas")

        normalized = {}
        for item in tasks:
            if not isinstance(item, dict):
                raise ValueError("Cada tarea debe ser un objeto")
            key = str(item.get("key") or "").strip()
            agent = item.get("assigned_to")
            instruction = str(item.get("instruction") or "").strip()
            dependencies = item.get("depends_on", [])

            if not key or len(key) > 80:
                raise ValueError("Cada tarea necesita una clave de hasta 80 caracteres")
            if key in normalized:
                raise ValueError(f"Clave de tarea duplicada: {key}")
            if agent not in VALID_AGENTS:
                raise ValueError(f"Agente no válido en la tarea {key}")
            if not instruction or len(instruction) > 20000:
                raise ValueError(f"Instrucción no válida en la tarea {key}")
            if not isinstance(dependencies, list):
                raise ValueError(f"Las dependencias de {key} deben ser una lista")
            if len(dependencies) > 100:
                raise ValueError(f"Demasiadas dependencias en {key}")

            deps = []
            for dep in dependencies:
                if not isinstance(dep, str) or not dep.strip():
                    raise ValueError(f"Dependencia no válida en {key}")
                dep = dep.strip()
                if dep in deps:
                    raise ValueError(f"Dependencia duplicada en {key}: {dep}")
                deps.append(dep)

            normalized[key] = {
                "key": key,
                "assigned_to": agent,
                "instruction": instruction,
                "depends_on": deps,
            }

        for key, item in normalized.items():
            for dep in item["depends_on"]:
                if dep not in normalized:
                    raise ValueError(
                        f"La tarea {key} depende de una tarea inexistente: {dep}"
                    )
                if dep == key:
                    raise ValueError(f"La tarea {key} no puede depender de sí misma")

        # Detect cycles before writing anything to the database.
        visiting = set()
        visited = set()

        def visit(key):
            if key in visiting:
                raise ValueError("El plan contiene dependencias circulares")
            if key in visited:
                return
            visiting.add(key)
            for dep in normalized[key]["depends_on"]:
                visit(dep)
            visiting.remove(key)
            visited.add(key)

        for key in normalized:
            visit(key)

        return title, objective, normalized

    def create_plan(
        self,
        conversation_id: int,
        title: str,
        objective: str,
        tasks: list[dict[str, Any]],
    ) -> dict[str, Any]:
        title, objective, tasks = self._validate_plan(
            title, objective, tasks
        )

        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")

            cursor = db.execute(
                "INSERT INTO plans (conversation_id, title, objective) "
                "VALUES (?, ?, ?)",
                (conversation_id, title, objective),
            )
            plan_id = cursor.lastrowid
            task_ids = {}

            for key, item in tasks.items():
                cursor = db.execute(
                    """
                    INSERT INTO plan_tasks
                        (plan_id, task_key, assigned_to, instruction)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        plan_id,
                        key,
                        item["assigned_to"],
                        item["instruction"],
                    ),
                )
                task_ids[key] = cursor.lastrowid

            for key, item in tasks.items():
                for dependency in item["depends_on"]:
                    db.execute(
                        """
                        INSERT INTO plan_dependencies
                            (task_id, depends_on_task_id)
                        VALUES (?, ?)
                        """,
                        (task_ids[key], task_ids[dependency]),
                    )

            # Only tasks without dependencies enter the operational queue.
            for key, item in tasks.items():
                if not item["depends_on"]:
                    queue_cursor = db.execute(
                        """
                        INSERT INTO tasks
                            (conversation_id, assigned_to, instruction)
                        VALUES (?, ?, ?)
                        """,
                        (
                            conversation_id,
                            item["assigned_to"],
                            item["instruction"],
                        ),
                    )
                    db.execute(
                        """
                        UPDATE plan_tasks
                           SET status = 'queued', queue_task_id = ?,
                               updated_at = CURRENT_TIMESTAMP
                         WHERE id = ?
                        """,
                        (queue_cursor.lastrowid, task_ids[key]),
                    )

        return self.get_plan(plan_id)

    def get_plan(self, plan_id: int) -> dict[str, Any] | None:
        with self.connect() as db:
            plan = db.execute(
                "SELECT * FROM plans WHERE id = ?", (plan_id,)
            ).fetchone()
            if plan is None:
                return None

            result = dict(plan)

            failures = db.execute(
                """
                SELECT pf.id, pf.queue_task_id, pf.reason, pf.created_at,
                       pt.task_key
                  FROM plan_failures pf
                  JOIN plan_tasks pt ON pt.id = pf.plan_task_id
                 WHERE pf.plan_id = ?
                 ORDER BY pf.id
                """,
                (plan_id,),
            ).fetchall()

            result["failures"] = [dict(item) for item in failures]
            result["failure"] = dict(failures[0]) if failures else None

            if failures:
                result["status"] = "failed"

            rows = db.execute(
                "SELECT * FROM plan_tasks WHERE plan_id = ? ORDER BY id",
                (plan_id,),
            ).fetchall()

            result["tasks"] = []
            for row in rows:
                task = dict(row)
                dependencies = db.execute(
                    """
                    SELECT parent.task_key
                      FROM plan_dependencies d
                      JOIN plan_tasks parent
                        ON parent.id = d.depends_on_task_id
                     WHERE d.task_id = ?
                     ORDER BY parent.id
                    """,
                    (task["id"],),
                ).fetchall()
                task["depends_on"] = [d["task_key"] for d in dependencies]
                result["tasks"].append(task)

            return result

    def sync_completed_task(self, queue_task_id: int) -> list[dict[str, Any]]:
        """Complete a plan task and enqueue any tasks now unblocked."""
        released = []

        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")

            current = db.execute(
                """
                SELECT pt.*, p.conversation_id, p.id AS parent_plan_id
                  FROM plan_tasks pt
                  JOIN plans p ON p.id = pt.plan_id
                 WHERE pt.queue_task_id = ?
                """,
                (queue_task_id,),
            ).fetchone()

            if current is None:
                return []

            if current["status"] != "queued":
                return []

            db.execute(
                """
                UPDATE plan_tasks
                   SET status = 'completed', updated_at = CURRENT_TIMESTAMP
                 WHERE id = ?
                """,
                (current["id"],),
            )

            failed_plan = db.execute(
                "SELECT 1 FROM plan_failures WHERE plan_id = ? LIMIT 1",
                (current["parent_plan_id"],),
            ).fetchone()
            if failed_plan is not None:
                return []

            candidates = db.execute(
                """
                SELECT pt.*
                  FROM plan_tasks pt
                 WHERE pt.plan_id = ? AND pt.status = 'pending'
                 ORDER BY pt.id
                """,
                (current["parent_plan_id"],),
            ).fetchall()

            for candidate in candidates:
                unfinished = db.execute(
                    """
                    SELECT COUNT(*) AS remaining
                      FROM plan_dependencies d
                      JOIN plan_tasks parent
                        ON parent.id = d.depends_on_task_id
                     WHERE d.task_id = ? AND parent.status != 'completed'
                    """,
                    (candidate["id"],),
                ).fetchone()["remaining"]

                if unfinished:
                    continue

                queue_cursor = db.execute(
                    """
                    INSERT INTO tasks
                        (conversation_id, assigned_to, instruction)
                    VALUES (?, ?, ?)
                    """,
                    (
                        current["conversation_id"],
                        candidate["assigned_to"],
                        candidate["instruction"],
                    ),
                )
                queue_id = queue_cursor.lastrowid

                db.execute(
                    """
                    UPDATE plan_tasks
                       SET status = 'queued', queue_task_id = ?,
                           updated_at = CURRENT_TIMESTAMP
                     WHERE id = ?
                    """,
                    (queue_id, candidate["id"]),
                )
                released.append({
                    "task_key": candidate["task_key"],
                    "queue_task_id": queue_id,
                    "assigned_to": candidate["assigned_to"],
                })

            remaining = db.execute(
                """
                SELECT COUNT(*) AS remaining
                  FROM plan_tasks
                 WHERE plan_id = ? AND status != 'completed'
                """,
                (current["parent_plan_id"],),
            ).fetchone()["remaining"]

            if remaining == 0:
                db.execute(
                    """
                    UPDATE plans
                       SET status = 'completed', updated_at = CURRENT_TIMESTAMP
                     WHERE id = ?
                    """,
                    (current["parent_plan_id"],),
                )

        return released


    def sync_failed_task(
        self, queue_task_id: int, reason: str
    ) -> dict[str, Any] | None:
        """Record a plan failure and prevent dependent tasks from being released."""
        reason = str(reason or "").strip()
        if not reason:
            raise ValueError("El motivo del fallo no puede estar vacío")
        if len(reason) > 10000:
            raise ValueError("El motivo del fallo supera los 10.000 caracteres")

        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")

            current = db.execute(
                """
                SELECT pt.id AS plan_task_id, pt.task_key, pt.status,
                       p.id AS plan_id
                  FROM plan_tasks pt
                  JOIN plans p ON p.id = pt.plan_id
                 WHERE pt.queue_task_id = ?
                """,
                (queue_task_id,),
            ).fetchone()

            if current is None:
                return None

            existing = db.execute(
                "SELECT * FROM plan_failures WHERE queue_task_id = ?",
                (queue_task_id,),
            ).fetchone()

            if existing is not None:
                return {
                    "plan_id": current["plan_id"],
                    "status": "failed",
                    "task_key": current["task_key"],
                    "reason": existing["reason"],
                }

            if current["status"] != "queued":
                return None

            db.execute(
                """
                INSERT INTO plan_failures
                    (plan_id, plan_task_id, queue_task_id, reason)
                VALUES (?, ?, ?, ?)
                """,
                (
                    current["plan_id"],
                    current["plan_task_id"],
                    queue_task_id,
                    reason,
                ),
            )

            return {
                "plan_id": current["plan_id"],
                "status": "failed",
                "task_key": current["task_key"],
                "reason": reason,
            }
