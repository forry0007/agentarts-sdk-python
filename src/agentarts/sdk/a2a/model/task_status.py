"""A2A TaskStatus describing the current state of an A2ATask."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from .task_state import TaskState


def utc_now_iso() -> str:
    """Return the current UTC instant in ISO-8601 format (Java ``Instant.now()``)."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class TaskStatus:
    """Current lifecycle state, transition timestamp, and optional internal message.

    ``message`` is ignored during JSON serialization (``@JsonIgnore`` in Java);
    only ``state`` and ``timestamp`` are written to JSON.
    """

    def __init__(
        self,
        state: TaskState | None = None,
        message: str | None = None,
        timestamp: str | None = None,
    ) -> None:
        self.state = state
        if timestamp is not None:
            self.timestamp: str | None = timestamp
        elif state is not None:
            self.timestamp = utc_now_iso()
        else:
            self.timestamp = None
        self.message = message

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {}
        if self.state is not None:
            result["state"] = self.state.value
        if self.timestamp is not None:
            result["timestamp"] = self.timestamp
        return result

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), separators=(",", ":"), ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> TaskStatus:
        return cls(
            state=TaskState.from_json(data.get("state")),
            message=data.get("message"),
            timestamp=data.get("timestamp"),
        )
