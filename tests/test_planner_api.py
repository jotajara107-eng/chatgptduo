
import os
import sys
import tempfile
import unittest
from pathlib import Path


class PlannerApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        os.environ["TEAM_LINK_DATA_DIR"] = self.temp.name

        app_dir = str(Path(__file__).resolve().parents[1] / "app")
        sys.path.insert(0, app_dir)
        sys.modules.pop("main", None)

        import main
        self.main = main
        self.db = Path(self.temp.name) / "api_test.sqlite3"

        main.storage = main.Storage(self.db)
        main.task_storage = main.TaskStorage(self.db)
        main.project_memory = main.ProjectMemory(self.db)
        main.planner = main.Planner(self.db)
        main.coordinator = main.Coordinator()

        self.client = main.app.test_client()
        response = self.client.post(
            "/api/conversations",
            json={"title": "Proyecto API"}
        )
        self.assertEqual(response.status_code, 201)
        self.conversation_id = response.json["conversation"]["id"]

    def tearDown(self):
        sys.modules.pop("main", None)
        sys.path = [
            entry for entry in sys.path
            if entry != str(Path(__file__).resolve().parents[1] / "app")
        ]
        os.environ.pop("TEAM_LINK_DATA_DIR", None)
        self.temp.cleanup()

    def test_create_and_get_plan(self):
        response = self.client.post(
            f"/api/conversations/{self.conversation_id}/plans",
            json={
                "title": "Plan API",
                "objective": "Comprobar rutas",
                "tasks": [
                    {
                        "key": "A",
                        "assigned_to": "chatgpt_1",
                        "instruction": "Primera tarea",
                        "depends_on": [],
                    },
                    {
                        "key": "B",
                        "assigned_to": "chatgpt_2",
                        "instruction": "Segunda tarea",
                        "depends_on": ["A"],
                    },
                ],
            },
        )
        self.assertEqual(response.status_code, 201)
        plan_id = response.json["plan"]["id"]

        fetched = self.client.get(f"/api/plans/{plan_id}")
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json["plan"]["title"], "Plan API")

    def test_plan_for_missing_conversation_is_rejected(self):
        response = self.client.post(
            "/api/conversations/999999/plans",
            json={
                "title": "Plan inválido",
                "objective": "No existe conversación",
                "tasks": [
                    {
                        "key": "A",
                        "assigned_to": "chatgpt_1",
                        "instruction": "Tarea",
                        "depends_on": [],
                    }
                ],
            },
        )
        self.assertEqual(response.status_code, 404)



    def test_fail_task_updates_plan_through_api(self):
        created = self.client.post(
            f"/api/conversations/{self.conversation_id}/plans",
            json={
                "title": "Plan con fallo",
                "objective": "Comprobar propagación de errores",
                "tasks": [
                    {
                        "key": "A",
                        "assigned_to": "chatgpt_1",
                        "instruction": "Primera tarea",
                        "depends_on": [],
                    },
                    {
                        "key": "B",
                        "assigned_to": "chatgpt_2",
                        "instruction": "Depende de A",
                        "depends_on": ["A"],
                    },
                ],
            },
        )
        self.assertEqual(created.status_code, 201)

        plan = created.json["plan"]
        plan_id = plan["id"]
        task_a = next(t for t in plan["tasks"] if t["task_key"] == "A")
        queue_id = task_a["queue_task_id"]

        claimed = self.client.post(
            f"/api/tasks/{queue_id}/claim",
            json={"agent": "chatgpt_1"},
        )
        self.assertEqual(claimed.status_code, 200)

        failed = self.client.post(
            f"/api/tasks/{queue_id}/fail",
            json={
                "agent": "chatgpt_1",
                "error": "Fallo comunicado por API",
            },
        )
        self.assertEqual(failed.status_code, 200)
        self.assertEqual(failed.json["plan_failure"]["status"], "failed")

        fetched = self.client.get(f"/api/plans/{plan_id}")
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json["plan"]["status"], "failed")
        self.assertEqual(
            fetched.json["plan"]["failure"]["reason"],
            "Fallo comunicado por API",
        )

if __name__ == "__main__":
    unittest.main()
