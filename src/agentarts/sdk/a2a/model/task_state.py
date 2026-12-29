"""A2A TaskState enum (A2A 0.3.0)."""

from __future__ import annotations

from enum import Enum
from typing import Any


class TaskState(Enum):
    """Lifecycle states of an A2A task.

    ``value`` is the lowercase A2A 0.3.0 protocol state (marked ``@JsonValue`` in Java,
    so it is used for JSON serialization), while ``name`` is the enum identifier.
    """

    TASK_STATE_SUBMITTED = ("submitted", 1)
    TASK_STATE_ACCEPTED = ("accepted", 2)
    TASK_STATE_WORKING = ("working", 3)
    TASK_STATE_COMPLETED = ("completed", 4)
    TASK_STATE_CANCELED = ("canceled", 5)
    TASK_STATE_FAILED = ("failed", 6)
    TASK_STATE_INPUT_REQUIRED = ("input-required", 6)

    def __init__(self, value: str, number: int) -> None:
        self._value_ = value
        self.number = number

    def get_number(self) -> int:
        """Return the protobuf numeric code."""
        return self.number

    def get_value(self) -> str:
        """Return the A2A 0.3.0 protocol state string."""
        return self.value

    def is_terminal(self) -> bool:
        """Return True for states that cannot transition further."""
        return self in (
            TaskState.TASK_STATE_COMPLETED,
            TaskState.TASK_STATE_CANCELED,
            TaskState.TASK_STATE_FAILED,
        )

    @classmethod
    def from_code(cls, code: int) -> TaskState | None:
        """Resolve a state from its protobuf numeric code."""
        return next((state for state in cls if state.number == code), None)

    @classmethod
    def from_value(cls, value: str | None) -> TaskState | None:
        """Resolve a state from its protocol string value (case-insensitive)."""
        target = (value or "").lower()
        return next((state for state in cls if state.value.lower() == target), None)

    @classmethod
    def from_json(cls, value: Any) -> TaskState | None:
        """Resolve a state from an enum name, numeric code, or protocol value."""
        if value is None or isinstance(value, bool):
            return None
        if isinstance(value, int):
            return cls.from_code(value)
        text = str(value)
        try:
            return cls[text]
        except KeyError:
            pass
        try:
            return cls.from_code(int(text))
        except ValueError:
            return cls.from_value(text)
