import os
import tempfile
import unittest
from pathlib import Path


class TeamLinkApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        os.environ["TEAM_LINK_DATA_DIR"] = self.temp_dir.name
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
        import main
        test_db = Path(self.temp_dir.name) / "test.sqlite3"
        main.storage = main.Storage(test_db)
        main.task_storage = main.TaskStorage(test_db)
        main.project_memory = main.ProjectMemory(test_db)
        main.planner = main.Planner(test_db)
        main.coordinator = main.Coordinator()
        self.app = main.app.test_client()

    def tearDown(self):
        import sys
        sys.modules.pop("main", None)
        sys.path = [p for p in sys.path if p.endswith("/app") is False]
        os.environ.pop("TEAM_LINK_DATA_DIR", None)
        self.temp_dir.cleanup()

    def test_health(self):
        response = self.app.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "online")

    def test_captain_changes_without_changing_roles(self):
        response = self.app.post("/api/captain", json={"agent": "chatgpt_2"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["captain"], "chatgpt_2")
        self.assertEqual(response.json["agents"]["chatgpt_1"]["role"], "Arquitecto")
        self.assertEqual(response.json["agents"]["chatgpt_2"]["role"], "Analista")

    def test_invalid_captain_rejected(self):
        response = self.app.post("/api/captain", json={"agent": "unknown"})
        self.assertEqual(response.status_code, 400)

    def test_conversation_and_message_persist(self):
        created = self.app.post("/api/conversations", json={"title": "Prueba", "captain": "chatgpt_2", "mode": "debate"})
        self.assertEqual(created.status_code, 201)
        conversation_id = created.json["conversation"]["id"]
        message = self.app.post(f"/api/conversations/{conversation_id}/messages", json={"speaker": "user", "content": "Hola equipo"})
        self.assertEqual(message.status_code, 201)
        fetched = self.app.get(f"/api/conversations/{conversation_id}")
        self.assertEqual(fetched.json["conversation"]["messages"][0]["content"], "Hola equipo")


    def create_test_conversation(self):
        response = self.app.post(
            "/api/conversations",
            json={"title": "Proyecto memoria"},
        )
        self.assertEqual(response.status_code, 201)
        return response.json["conversation"]["id"]

    def sample_project(self):
        return {
            "project_name": "CHATGPT TEAM LINK",
            "objective": "Coordinar dos agentes de ChatGPT.",
            "requirements": ["Memoria SQLite", "Trabajo supervisado"],
            "deliverable": "Aplicación funcional",
            "acceptance_criteria": ["Las pruebas pasan", "La memoria persiste"],
        }

    def test_project_memory_api_save_and_read(self):
        conversation_id = self.create_test_conversation()
        url = f"/api/conversations/{conversation_id}/project"

        saved = self.app.put(url, json=self.sample_project())
        self.assertEqual(saved.status_code, 200)
        self.assertTrue(saved.json["success"])
        self.assertEqual(
            saved.json["project"]["project_name"], "CHATGPT TEAM LINK"
        )

        fetched = self.app.get(url)
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(
            fetched.json["project"]["requirements"],
            ["Memoria SQLite", "Trabajo supervisado"],
        )

    def test_project_memory_api_rejects_invalid_data(self):
        conversation_id = self.create_test_conversation()
        response = self.app.put(
            f"/api/conversations/{conversation_id}/project",
            json={"project_name": "", "objective": "Objetivo"},
        )
        self.assertEqual(response.status_code, 400)

    def test_project_memory_api_updates_status(self):
        conversation_id = self.create_test_conversation()
        url = f"/api/conversations/{conversation_id}/project"

        self.app.put(url, json=self.sample_project())
        response = self.app.patch(
            f"{url}/status", json={"status": "paused"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["project"]["status"], "paused")

    def test_project_events_api_records_and_lists_events(self):
        conversation_id = self.create_test_conversation()
        url = f"/api/conversations/{conversation_id}/events"

        created = self.app.post(
            url,
            json={
                "event_type": "project_started",
                "actor": "chatgpt_1",
                "payload": {"phase": "memory"},
            },
        )
        self.assertEqual(created.status_code, 201)

        listed = self.app.get(url)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.json["events"]), 1)
        self.assertEqual(
            listed.json["events"][0]["payload"]["phase"], "memory"
        )

    def test_project_memory_api_rejects_unknown_conversation(self):
        response = self.app.get("/api/conversations/99999/project")
        self.assertEqual(response.status_code, 404)



if __name__ == "__main__":
    unittest.main()
