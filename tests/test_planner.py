
import sys
import tempfile
import unittest
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP_DIR))

from storage import Storage
from task_storage import TaskStorage
from planner import Planner


class PlannerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "planner.sqlite3"
        self.storage = Storage(self.db)
        self.queue = TaskStorage(self.db)
        self.planner = Planner(self.db)
        conversation = self.storage.create_conversation(
            "Prueba planificador", "chatgpt_1", "sequential"
        )
        self.conversation_id = conversation["id"]

    def tearDown(self):
        self.temp.cleanup()

    def create_sample_plan(self):
        return self.planner.create_plan(
            self.conversation_id,
            "Plan de prueba",
            "Verificar paralelismo y dependencias",
            [
                {
                    "key": "A",
                    "assigned_to": "chatgpt_1",
                    "instruction": "Ejecutar tarea A",
                    "depends_on": [],
                },
                {
                    "key": "B",
                    "assigned_to": "chatgpt_2",
                    "instruction": "Ejecutar tarea B",
                    "depends_on": [],
                },
                {
                    "key": "C",
                    "assigned_to": "chatgpt_1",
                    "instruction": "Ejecutar tarea C",
                    "depends_on": ["A", "B"],
                },
            ],
        )

    def test_only_independent_tasks_are_queued_initially(self):
        plan = self.create_sample_plan()
        queued = [
            task for task in plan["tasks"]
            if task["queue_task_id"] is not None
        ]
        self.assertEqual(len(queued), 2)
        self.assertEqual({task["task_key"] for task in queued}, {"A", "B"})

    def test_dependent_task_waits_for_both_dependencies(self):
        plan = self.create_sample_plan()
        tasks = {task["task_key"]: task for task in plan["tasks"]}

        task_a = tasks["A"]
        claimed = self.queue.claim_task(
            task_a["queue_task_id"], "chatgpt_1"
        )
        self.assertIsNotNone(claimed)
        self.queue.complete_task(
            task_a["queue_task_id"], "chatgpt_1", "A terminada"
        )
        released = self.planner.sync_completed_task(task_a["queue_task_id"])

        self.assertEqual(released, [])

        task_b = tasks["B"]
        claimed = self.queue.claim_task(
            task_b["queue_task_id"], "chatgpt_2"
        )
        self.assertIsNotNone(claimed)
        self.queue.complete_task(
            task_b["queue_task_id"], "chatgpt_2", "B terminada"
        )
        released = self.planner.sync_completed_task(task_b["queue_task_id"])

        self.assertEqual(len(released), 1)
        self.assertEqual(released[0]["task_key"], "C")

        refreshed = self.planner.get_plan(plan["id"])
        task_c = next(t for t in refreshed["tasks"] if t["task_key"] == "C")
        self.assertIsNotNone(task_c["queue_task_id"])

    def test_plan_persists(self):
        plan = self.create_sample_plan()
        reopened = Planner(self.db)
        recovered = reopened.get_plan(plan["id"])
        self.assertIsNotNone(recovered)
        self.assertEqual(recovered["title"], "Plan de prueba")

    def test_circular_dependencies_are_rejected(self):
        with self.assertRaises(ValueError):
            self.planner.create_plan(
                self.conversation_id,
                "Plan circular",
                "Debe rechazarse",
                [
                    {
                        "key": "A",
                        "assigned_to": "chatgpt_1",
                        "instruction": "Tarea A",
                        "depends_on": ["B"],
                    },
                    {
                        "key": "B",
                        "assigned_to": "chatgpt_2",
                        "instruction": "Tarea B",
                        "depends_on": ["A"],
                    },
                ],
            )



    def test_failed_task_marks_plan_failed_and_blocks_dependents(self):
        plan = self.create_sample_plan()
        tasks = {t["task_key"]: t for t in plan["tasks"]}
        task_a = tasks["A"]

        self.queue.claim_task(task_a["queue_task_id"], "chatgpt_1")
        failed = self.queue.fail_task(
            task_a["queue_task_id"], "chatgpt_1", "Error de prueba"
        )
        self.assertIsNotNone(failed)

        failure = self.planner.sync_failed_task(
            task_a["queue_task_id"], failed["error"]
        )
        self.assertEqual(failure["status"], "failed")

        refreshed = self.planner.get_plan(plan["id"])
        self.assertEqual(refreshed["status"], "failed")
        self.assertEqual(refreshed["failure"]["task_key"], "A")
        self.assertEqual(refreshed["failure"]["reason"], "Error de prueba")

        task_b = tasks["B"]
        self.queue.claim_task(task_b["queue_task_id"], "chatgpt_2")
        self.queue.complete_task(
            task_b["queue_task_id"], "chatgpt_2", "B terminada"
        )
        released = self.planner.sync_completed_task(
            task_b["queue_task_id"]
        )
        self.assertEqual(released, [])

        refreshed = self.planner.get_plan(plan["id"])
        task_c = next(t for t in refreshed["tasks"] if t["task_key"] == "C")
        self.assertIsNone(task_c["queue_task_id"])

    def test_repeated_failure_sync_is_idempotent(self):
        plan = self.create_sample_plan()
        task_a = next(t for t in plan["tasks"] if t["task_key"] == "A")

        self.queue.claim_task(task_a["queue_task_id"], "chatgpt_1")
        failed = self.queue.fail_task(
            task_a["queue_task_id"], "chatgpt_1", "Fallo repetido"
        )

        first = self.planner.sync_failed_task(
            task_a["queue_task_id"], failed["error"]
        )
        second = self.planner.sync_failed_task(
            task_a["queue_task_id"], failed["error"]
        )

        self.assertEqual(first["plan_id"], second["plan_id"])
        self.assertEqual(
            self.planner.get_plan(plan["id"])["status"], "failed"
        )

    def test_repeated_completion_sync_does_not_duplicate_tasks(self):
        plan = self.create_sample_plan()
        task_a = next(t for t in plan["tasks"] if t["task_key"] == "A")

        self.queue.claim_task(task_a["queue_task_id"], "chatgpt_1")
        self.queue.complete_task(
            task_a["queue_task_id"], "chatgpt_1", "A terminada"
        )

        first = self.planner.sync_completed_task(task_a["queue_task_id"])
        second = self.planner.sync_completed_task(task_a["queue_task_id"])

        self.assertEqual(first, [])
        self.assertEqual(second, [])


    def test_multiple_independent_failures_are_preserved(self):
        plan = self.create_sample_plan()
        tasks = {t["task_key"]: t for t in plan["tasks"]}

        for key, agent in (("A", "chatgpt_1"), ("B", "chatgpt_2")):
            queue_id = tasks[key]["queue_task_id"]
            self.queue.claim_task(queue_id, agent)
            failed = self.queue.fail_task(queue_id, agent, f"Fallo de {key}")
            self.assertIsNotNone(failed)
            self.planner.sync_failed_task(queue_id, failed["error"])

        refreshed = self.planner.get_plan(plan["id"])
        self.assertEqual(refreshed["status"], "failed")
        self.assertEqual(len(refreshed["failures"]), 2)
        self.assertEqual(
            {item["task_key"] for item in refreshed["failures"]},
            {"A", "B"},
        )

    def test_running_task_completion_is_recorded_after_plan_failure(self):
        plan = self.create_sample_plan()
        tasks = {t["task_key"]: t for t in plan["tasks"]}

        self.queue.claim_task(tasks["A"]["queue_task_id"], "chatgpt_1")
        self.queue.claim_task(tasks["B"]["queue_task_id"], "chatgpt_2")

        failed = self.queue.fail_task(
            tasks["A"]["queue_task_id"], "chatgpt_1", "Fallo de A"
        )
        self.planner.sync_failed_task(
            tasks["A"]["queue_task_id"], failed["error"]
        )

        completed = self.queue.complete_task(
            tasks["B"]["queue_task_id"],
            "chatgpt_2",
            "B terminó correctamente",
        )
        self.assertIsNotNone(completed)

        released = self.planner.sync_completed_task(
            tasks["B"]["queue_task_id"]
        )
        self.assertEqual(released, [])

        refreshed = self.planner.get_plan(plan["id"])
        task_b = next(t for t in refreshed["tasks"] if t["task_key"] == "B")
        task_c = next(t for t in refreshed["tasks"] if t["task_key"] == "C")

        self.assertEqual(task_b["status"], "completed")
        self.assertEqual(task_c["status"], "pending")
        self.assertIsNone(task_c["queue_task_id"])
        self.assertEqual(refreshed["status"], "failed")

if __name__ == "__main__":
    unittest.main()
