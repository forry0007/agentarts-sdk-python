"""A2A Task entity representing a unit of work in the A2A protocol."""

from __future__ import annotations

import json
from typing import Any

from .artifact import Artifact
from .task_status import TaskStatus


class A2ATask:
    """Task returned by JSON-RPC methods and stored in ``InMemoryTaskStore``.

    Only non-None fields are serialized to JSON.
    """

    def __init__(
        self,
        task_id: str | None = None,
        context_id: str | None = None,
        status: TaskStatus | None = None,
        kind: str = "task",
    ) -> None:
        self.kind = kind
        self.id = task_id
        self.status = status
        self.context_id = context_id
        self.artifacts: list[Artifact] | None = None
        self.history: list[dict[str, Any]] | None = None
        self.metadata: dict[str, Any] | None = None

    @property
    def contextId(self) -> str | None:
        """Alias for ``context_id`` matching the Java/JS field name."""
        return self.context_id

    @contextId.setter
    def contextId(self, value: str | None) -> None:
        self.context_id = value

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {}
        if self.kind is not None:
            result["kind"] = self.kind
        if self.id is not None:
            result["id"] = self.id
        if self.status is not None:
            result["status"] = self.status.to_dict()
        if self.context_id is not None:
            result["contextId"] = self.context_id
        if self.artifacts is not None:
            result["artifacts"] = [artifact.to_dict() for artifact in self.artifacts]
        if self.history is not None:
            result["history"] = self.history
        if self.metadata is not None:
            result["metadata"] = self.metadata
        return result

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), separators=(",", ":"), ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> A2ATask:
        status = data.get("status")
        artifacts = data.get("artifacts")
        return cls(
            task_id=data.get("id"),
            context_id=data.get("contextId"),
            status=TaskStatus.from_dict(status) if isinstance(status, dict) else None,
            kind=data.get("kind", "task"),
        ).with_extra(
            artifacts=[Artifact.from_dict(item) for item in artifacts]
            if isinstance(artifacts, list)
            else None,
            history=data.get("history"),
            metadata=data.get("metadata"),
        )

    def with_extra(
        self,
        artifacts: list[Artifact] | None = None,
        history: list[dict[str, Any]] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> A2ATask:
        """Set optional fields and return self."""
        self.artifacts = artifacts
        self.history = history
        self.metadata = metadata
        return self
