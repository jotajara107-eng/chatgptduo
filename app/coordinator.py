"""Team configuration and captain selection."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Agent:
    id: str
    name: str
    role: str


AGENTS = {
    "chatgpt_1": Agent("chatgpt_1", "ChatGPT 1", "Arquitecto"),
    "chatgpt_2": Agent("chatgpt_2", "ChatGPT 2", "Analista"),
}


class Coordinator:
    """In-memory coordinator for stable agent roles and per-task captain choice."""

    def __init__(self, initial_captain: str = "chatgpt_1") -> None:
        if initial_captain not in AGENTS:
            raise ValueError("Agente capitán no válido")
        self._captain = initial_captain

    @property
    def captain(self) -> str:
        return self._captain

    def set_captain(self, agent_id: str) -> str:
        if agent_id not in AGENTS:
            raise ValueError("Agente no válido")
        self._captain = agent_id
        return self._captain

    def team_payload(self) -> dict:
        return {
            "captain": self._captain,
            "agents": {
                agent_id: {
                    "id": agent.id,
                    "name": agent.name,
                    "role": agent.role,
                    "connected": False,
                }
                for agent_id, agent in AGENTS.items()
            },
        }
