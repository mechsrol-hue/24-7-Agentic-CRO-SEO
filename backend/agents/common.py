import json
from typing import Callable


class SimpleAgentExecutor:
    """Small stand-in for an LLM agent executor used in local/mock mode."""

    def __init__(self, name: str, handler: Callable[[str], str]):
        self.name = name
        self._handler = handler

    def invoke(self, payload: dict) -> dict:
        user_input = payload.get("input", "")
        return {"output": self._handler(user_input)}


def to_pretty_json(payload: dict) -> str:
    return json.dumps(payload, indent=2)
