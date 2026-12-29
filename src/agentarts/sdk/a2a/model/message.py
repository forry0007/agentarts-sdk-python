"""A2A Message representing a single turn between a user and an agent."""

from __future__ import annotations

import json
from typing import Any

from .part import Part


class Message:
    """A message with a sender role and an ordered list of Parts.

    Unknown JSON properties are ignored when parsing; only non-None fields are
    serialized to JSON.
    """

    def __init__(self, role: str | None = None, parts: list[Part] | None = None) -> None:
        self.role = role
        self.parts: list[Part] = parts if parts is not None else []

    @classmethod
    def user_text(cls, *texts: str) -> Message:
        """Create a user message with one text part per argument."""
        return cls(role="user", parts=[Part.text(text) for text in texts])

    @classmethod
    def agent_text(cls, *texts: str) -> Message:
        """Create an agent message with one text part per argument."""
        return cls(role="agent", parts=[Part.text(text) for text in texts])

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {}
        if self.role is not None:
            result["role"] = self.role
        if self.parts is not None:
            result["parts"] = [part.to_dict() for part in self.parts]
        return result

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), separators=(",", ":"), ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Message:
        parts = data.get("parts")
        return cls(
            role=data.get("role"),
            parts=[Part.from_dict(part) for part in parts] if isinstance(parts, list) else [],
        )
