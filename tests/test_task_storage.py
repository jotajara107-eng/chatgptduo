import os
import tempfile
import unittest
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / "app"
import sys
sys.path.insert(0, str(APP_DIR))

from storage import Storage
from task_storage import TaskStorage


class TaskStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "tasks.sqlite3"
        self.conversations = Storage(self.db_path)
        self.tasks = TaskStorage(self.db_path)
        self.conversation = self.conversations.create_conversation(
            "Prueba de tareas", "chatgpt_1", "team"
        )
        self.conversation_id = self.conversation["id"]

    def tearDown(self):
        self.temp_dir.cleanup()

    def create_task(self, agent="chatgpt_1", instruction="Analiza este punto"):
        return self.tasks.create_task(self.conversation_id, agent, instruction)

    def test_create_and_list_task(self):
        task = self.create_task()
        self.assertEqual(task["status"], "pending")
        self.assertEqual(task["assigned_to"], "chatgpt_1")
        self.assertEqual(len(self.tasks.list_conversation_tasks(self.conversation_id)), 1)

    def test_agent_only_sees_assigned_tasks(self):
        self.create_task("chatgpt_1", "Tarea uno")
        self.create_task("chatgpt_2", "Tarea dos")
        self.assertEqual(len(self.tasks.list_agent_tasks("chatgpt_1")), 1)
        self.assertEqual(len(self.tasks.list_agent_tasks("chatgpt_2")), 1)

    def test_wrong_agent_cannot_claim(self):
        task = self.create_task("chatgpt_1")
        self.assertIsNone(self.tasks.claim_task(task["id"], "chatgpt_2"))
        self.assertEqual(self.tasks.get_task(task["id"])["status"], "pending")

    def test_task_can_only_be_claimed_once(self):
        task = self.create_task()
        claimed = self.tasks.claim_task(task["id"], "chatgpt_1")
        self.assertEqual(claimed["status"], "in_progress")
        self.assertIsNone(self.tasks.claim_task(task["id"], "chatgpt_1"))

    def test_only_claiming_agent_can_complete(self):
        task = self.create_task()
        self.tasks.claim_task(task["id"], "chatgpt_1")
        self.assertIsNone(
            self.tasks.complete_task(task["id"], "chatgpt_2", "Resultado")
        )
        completed = self.tasks.complete_task(task["id"], "chatgpt_1", "Resultado")
        self.assertEqual(completed["status"], "completed")
        self.assertEqual(completed["result"], "Resultado")

    def test_claimed_task_can_be_marked_failed(self):
        task = self.create_task()
        self.tasks.claim_task(task["id"], "chatgpt_1")
        failed = self.tasks.fail_task(task["id"], "chatgpt_1", "No se pudo procesar")
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(failed["error"], "No se pudo procesar")

    def test_unknown_conversation_is_rejected_by_foreign_key(self):
        with self.assertRaises(Exception):
            self.tasks.create_task(99999, "chatgpt_1", "Tarea imposible")

    def test_invalid_agent_and_empty_instruction_are_rejected(self):
        with self.assertRaises(ValueError):
            self.create_task("otro")
        with self.assertRaises(ValueError):
            self.create_task(instruction="   ")


if __name__ == "__main__":
    unittest.main()
