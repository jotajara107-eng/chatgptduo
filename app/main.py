"""Local web application for CHATGPT TEAM LINK."""

import os
import time
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from coordinator import Coordinator
from storage import Storage
from task_storage import TaskStorage
from project_memory import ProjectMemory
from planner import Planner

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("TEAM_LINK_DATA_DIR", ROOT / "database"))
DB_PATH = DATA_DIR / "team_link.sqlite3"
VALID_MODES = {"sequential", "debate", "team"}
VALID_SPEAKERS = {"user", "chatgpt_1", "chatgpt_2", "system"}
VALID_AGENTS = {"chatgpt_1", "chatgpt_2"}

coordinator = Coordinator()
agent_presence = {}
storage = Storage(DB_PATH)
task_storage = TaskStorage(DB_PATH)
project_memory = ProjectMemory(DB_PATH)
planner = Planner(DB_PATH)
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

    if agent_id not in VALID_AGENTS:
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
        coordinator.set_captain(data.get("agent", ""))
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
    if captain_id not in VALID_AGENTS:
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


@app.get("/api/conversations/<int:conversation_id>/project")
def get_project_memory(conversation_id: int):
    if storage.get_conversation(conversation_id) is None:
        return error("Conversación no encontrada", 404)
    return jsonify({"project": project_memory.get_project(conversation_id)})


@app.put("/api/conversations/<int:conversation_id>/project")
def save_project_memory(conversation_id: int):
    if storage.get_conversation(conversation_id) is None:
        return error("Conversación no encontrada", 404)

    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return error("El contenido debe ser un objeto JSON")

    try:
        project = project_memory.save_project(
            conversation_id,
            data.get("project_name", ""),
            data.get("objective", ""),
            data.get("requirements", []),
            data.get("deliverable", ""),
            data.get("acceptance_criteria", []),
        )
    except ValueError as exc:
        return error(str(exc))
    except Exception:
        app.logger.exception("No se pudo guardar la memoria del proyecto")
        return error("No se pudo guardar la memoria del proyecto", 500)

    return jsonify({"success": True, "project": project})


@app.patch("/api/conversations/<int:conversation_id>/project/status")
def update_project_status(conversation_id: int):
    if storage.get_conversation(conversation_id) is None:
        return error("Conversación no encontrada", 404)

    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return error("El contenido debe ser un objeto JSON")

    try:
        project = project_memory.set_status(
            conversation_id, data.get("status", "")
        )
    except ValueError as exc:
        return error(str(exc))

    if project is None:
        return error("La memoria del proyecto no existe", 404)

    return jsonify({"success": True, "project": project})


@app.get("/api/conversations/<int:conversation_id>/events")
def list_project_events(conversation_id: int):
    if storage.get_conversation(conversation_id) is None:
        return error("Conversación no encontrada", 404)

    try:
        limit = int(request.args.get("limit", "100"))
        events = project_memory.list_events(conversation_id, limit)
    except ValueError as exc:
        return error(str(exc))

    return jsonify({"events": events})


@app.post("/api/conversations/<int:conversation_id>/events")
def create_project_event(conversation_id: int):
    if storage.get_conversation(conversation_id) is None:
        return error("Conversación no encontrada", 404)

    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return error("El contenido debe ser un objeto JSON")

    try:
        event = project_memory.add_event(
            conversation_id,
            data.get("event_type", ""),
            data.get("actor", ""),
            data.get("payload", {}),
        )
    except ValueError as exc:
        return error(str(exc))
    except Exception:
        app.logger.exception("No se pudo registrar el evento")
        return error("No se pudo registrar el evento", 500)

    return jsonify({"success": True, "event": event}), 201


@app.post("/api/conversations/<int:conversation_id>/tasks")
def create_task(conversation_id: int):
    if storage.get_conversation(conversation_id) is None:
        return error("Conversación no encontrada", 404)
    data = request.get_json(silent=True) or {}
    try:
        task = task_storage.create_task(
            conversation_id,
            data.get("assigned_to", ""),
            data.get("instruction", ""),
        )
    except ValueError as exc:
        return error(str(exc))
    except Exception as exc:
        # Keep database implementation details out of the HTTP response.
        app.logger.exception("No se pudo crear la tarea")
        return error("No se pudo crear la tarea", 500)
    return jsonify({"success": True, "task": task}), 201


@app.get("/api/conversations/<int:conversation_id>/tasks")
def list_conversation_tasks(conversation_id: int):
    if storage.get_conversation(conversation_id) is None:
        return error("Conversación no encontrada", 404)
    return jsonify({
        "tasks": task_storage.list_conversation_tasks(conversation_id)
    })


@app.get("/api/agents/<agent_id>/tasks")
def list_agent_tasks(agent_id: str):
    status = request.args.get("status")
    try:
        tasks = task_storage.list_agent_tasks(agent_id, status)
    except ValueError as exc:
        return error(str(exc))
    return jsonify({"agent": agent_id, "tasks": tasks})


@app.post("/api/tasks/<int:task_id>/claim")
def claim_task(task_id: int):
    data = request.get_json(silent=True) or {}
    agent_id = data.get("agent", "")
    try:
        task = task_storage.claim_task(task_id, agent_id)
    except ValueError as exc:
        return error(str(exc))
    if task is None:
        if task_storage.get_task(task_id) is None:
            return error("Tarea no encontrada", 404)
        return error("La tarea no está pendiente o no está asignada a este agente", 409)
    return jsonify({"success": True, "task": task})


@app.post("/api/tasks/<int:task_id>/complete")
def complete_task(task_id: int):
    data = request.get_json(silent=True) or {}
    agent_id = data.get("agent", "")
    try:
        task = task_storage.complete_task(
            task_id, agent_id, data.get("result", "")
        )
    except ValueError as exc:
        return error(str(exc))
    if task is None:
        if task_storage.get_task(task_id) is None:
            return error("Tarea no encontrada", 404)
        return error("La tarea no está reclamada por este agente o ya terminó", 409)
    try:
        released = planner.sync_completed_task(task_id)
    except Exception:
        app.logger.exception("Error sincronizando las dependencias del plan")
        return error("Tarea completada, pero falló la sincronización del plan", 500)

    return jsonify({
        "success": True,
        "task": task,
        "released_tasks": released,
    })


@app.post("/api/tasks/<int:task_id>/fail")
def fail_task(task_id: int):
    data = request.get_json(silent=True) or {}
    agent_id = data.get("agent", "")
    try:
        task = task_storage.fail_task(
            task_id, agent_id, data.get("error", "")
        )
    except ValueError as exc:
        return error(str(exc))
    if task is None:
        if task_storage.get_task(task_id) is None:
            return error("Tarea no encontrada", 404)
        return error("La tarea no está reclamada por este agente o ya terminó", 409)
    try:
        plan_failure = planner.sync_failed_task(
            task_id, task.get("error", "")
        )
    except Exception:
        app.logger.exception("Error registrando el fallo del plan")
        return error("Tarea fallida, pero no se pudo sincronizar el plan", 500)

    return jsonify({
        "success": True,
        "task": task,
        "plan_failure": plan_failure,
    })


@app.post("/api/conversations/<int:conversation_id>/plans")
def create_plan(conversation_id: int):
    if storage.get_conversation(conversation_id) is None:
        return error("Conversación no encontrada", 404)

    data = request.get_json(silent=True) or {}
    try:
        plan = planner.create_plan(
            conversation_id,
            data.get("title", ""),
            data.get("objective", ""),
            data.get("tasks", []),
        )
    except ValueError as exc:
        return error(str(exc))
    except Exception:
        app.logger.exception("No se pudo crear el plan")
        return error("No se pudo crear el plan", 500)

    return jsonify({"success": True, "plan": plan}), 201


@app.get("/api/plans/<int:plan_id>")
def get_plan(plan_id: int):
    plan = planner.get_plan(plan_id)
    if plan is None:
        return error("Plan no encontrado", 404)
    return jsonify({"plan": plan})


if __name__ == "__main__":
    print("CHATGPT TEAM LINK disponible en http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=False)
