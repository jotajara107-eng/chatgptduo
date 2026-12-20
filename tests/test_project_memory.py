"""Tests for persistent project memory."""

import tempfile
import unittest
from pathlib import Path

from app.project_memory import ProjectMemory
from app.storage import Storage


class ProjectMemoryTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.sqlite3"
        self.storage = Storage(self.db_path)
        self.memory = ProjectMemory(self.db_path)
        self.conversation = self.storage.create_conversation(
            "Proyecto de prueba", "chatgpt_1", "team"
        )
        self.project_id = self.conversation["id"]

    def tearDown(self):
        self.temp_dir.cleanup()

    def save_sample(self):
        return self.memory.save_project(
            self.project_id,
            "Proyecto de prueba",
            "Construir una aplicación coordinadora de agentes.",
            ["Usar SQLite", "Mantener dos agentes"],
            "Aplicación funcional y documentada",
            ["Las pruebas pasan", "Los dos agentes pueden recibir tareas"],
        )

    def test_save_and_read_project(self):
        project = self.save_sample()
        self.assertEqual(project["project_name"], "Proyecto de prueba")
        self.assertEqual(len(project["requirements"]), 2)
        self.assertEqual(len(project["acceptance_criteria"]), 2)
        self.assertEqual(project["status"], "active")

    def test_project_update_preserves_identity(self):
        self.save_sample()
        updated = self.memory.save_project(
            self.project_id,
            "Proyecto actualizado",
            "Nuevo objetivo",
            ["Nuevo requisito"],
            "Nuevo resultado",
            ["Nuevo criterio"],
        )
        self.assertEqual(updated["project_name"], "Proyecto actualizado")
        self.assertEqual(updated["objective"], "Nuevo objetivo")

    def test_events_are_persistent_and_ordered(self):
        self.memory.add_event(
            self.project_id, "project_created", "user", {"source": "test"}
        )
        self.memory.add_event(
            self.project_id, "task_assigned", "chatgpt_1", {"task_id": 7}
        )
        events = self.memory.list_events(self.project_id)
        self.assertEqual(len(events), 2)
        self.assertEqual(events[0]["event_type"], "project_created")
        self.assertEqual(events[1]["payload"]["task_id"], 7)

    def test_project_status_can_change(self):
        self.save_sample()
        project = self.memory.set_status(self.project_id, "paused")
        self.assertEqual(project["status"], "paused")

    def test_invalid_project_data_is_rejected(self):
        with self.assertRaises(ValueError):
            self.memory.save_project(
                self.project_id, "", "Objetivo", ["Requisito"],
                "Resultado", ["Criterio"]
            )

    def test_invalid_event_payload_is_rejected(self):
        with self.assertRaises(ValueError):
            self.memory.add_event(
                self.project_id, "test", "user", ["not", "an", "object"]
            )

    def test_unknown_conversation_is_rejected(self):
        with self.assertRaises(Exception):
            self.memory.save_project(
                99999, "Proyecto", "Objetivo", ["Requisito"],
                "Resultado", ["Criterio"]
            )


if __name__ == "__main__":
    unittest.main()
