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
        main.storage = main.Storage(Path(self.temp_dir.name) / "test.sqlite3")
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


if __name__ == "__main__":
    unittest.main()
