"""Local web application for CHATGPT TEAM LINK."""

import os
import time
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from coordinator import Coordinator
from storage import Storage

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("TEAM_LINK_DATA_DIR", ROOT / "database"))
DB_PATH = DATA_DIR / "team_link.sqlite3"
VALID_MODES = {"sequential", "debate", "team"}
VALID_SPEAKERS = {"user", "chatgpt_1", "chatgpt_2", "system"}

coordinator = Coordinator()
agent_presence = {}
storage = Storage(DB_PATH)
app = Flask(
    __name__,
    template_folder=str(ROOT / "interface"),
    static_folder=str(ROOT / "interface"),
    static_url_path="/static",
)
app.config["JSON_SORT_KEYS"] = False


def error(message: str, status: int = 400):
    return jsonify({"success": False, "error": message}), status


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/api/health")
def health():
    return jsonify({"status": "online", "application": "CHATGPT TEAM LINK", "version": "0.1.0"})


@app.get("/api/team")
def team():
    payload = coordinator.team_payload()
    now = time.time()
    for agent_id, agent in payload["agents"].items():
        presence = agent_presence.get(agent_id)
        agent["connected"] = bool(
            presence and now - presence["last_seen"] < 90
        )
        if presence:
            agent["profile"] = presence.get("profile", "")
    return jsonify(payload)


@app.post("/api/agents/heartbeat")
def agent_heartbeat():
    if request.remote_addr not in {"127.0.0.1", "::1"}:
        return error("Solo se permiten conexiones locales", 403)

    data = request.get_json(silent=True) or {}
    agent_id = data.get("agent")
    host = data.get("host", "")

    if agent_id not in {"chatgpt_1", "chatgpt_2"}:
        return error("Agente no válido")

    if host not in {"chatgpt.com", "chat.openai.com"}:
        return error("La pestaña no pertenece a ChatGPT")

    agent_presence[agent_id] = {
        "last_seen": time.time(),
        "profile": agent_id,
        "host": host,
    }
    return jsonify({"success": True, "agent": agent_id})


@app.post("/api/captain")
def set_captain():
    data = request.get_json(silent=True) or {}
    try:
        selected = coordinator.set_captain(data.get("agent", ""))
    except ValueError as exc:
        return error(str(exc))
    return jsonify({"success": True, **coordinator.team_payload()})


@app.get("/api/conversations")
def list_conversations():
    return jsonify({"conversations": storage.list_conversations()})


@app.post("/api/conversations")
def create_conversation():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title") or "Nueva conversación").strip()[:100]
    captain_id = data.get("captain", coordinator.captain)
    mode = data.get("mode", "sequential")
    if captain_id not in {"chatgpt_1", "chatgpt_2"}:
        return error("Capitán no válido")
    if mode not in VALID_MODES:
        return error("Modo de trabajo no válido")
    conversation = storage.create_conversation(title or "Nueva conversación", captain_id, mode)
    return jsonify({"success": True, "conversation": conversation}), 201


@app.get("/api/conversations/<int:conversation_id>")
def get_conversation(conversation_id: int):
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        return error("Conversación no encontrada", 404)
    return jsonify({"conversation": conversation})


@app.post("/api/conversations/<int:conversation_id>/messages")
def add_message(conversation_id: int):
    if storage.get_conversation(conversation_id) is None:
        return error("Conversación no encontrada", 404)
    data = request.get_json(silent=True) or {}
    speaker = data.get("speaker", "user")
    content = str(data.get("content", "")).strip()
    if speaker not in VALID_SPEAKERS:
        return error("Emisor no válido")
    if not content:
        return error("El mensaje no puede estar vacío")
    if len(content) > 20000:
        return error("El mensaje supera el límite de 20.000 caracteres")
    message = storage.add_message(conversation_id, speaker, content)
    return jsonify({"success": True, "message": message}), 201


if __name__ == "__main__":
    print("CHATGPT TEAM LINK disponible en http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=False)
