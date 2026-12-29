"""A2A Part representing a single content element of a Message or Artifact."""

from __future__ import annotations

import json
from typing import Any


class Part:
    """Single content variant (e.g. ``text`` or ``data``) within an A2A message.

    ``kind`` is the A2A 0.3.0 discriminator. Unknown JSON properties are ignored
    when parsing; only non-None fields are serialized to JSON.
    """

    def __init__(
        self,
        kind: str | None = None,
        text: str | None = None,
        data: Any = None,
    ) -> None:
        self.kind = kind
        self.text = text
        self.data = data

    @property
    def type(self) -> str | None:
        """Alias for ``kind``."""
        return self.kind

    @type.setter
    def type(self, value: str | None) -> None:
        self.kind = value

    @classmethod
    def text(cls, text: str) -> Part:
        """Create a text part."""
        return cls(kind="text", text=text)

    @classmethod
    def data(cls, data: Any) -> Part:
        """Create a data part."""
        return cls(kind="data", data=data)

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {}
        if self.kind is not None:
            result["kind"] = self.kind
        if self.text is not None:
            result["text"] = self.text
        if self.data is not None:
            result["data"] = self.data
        return result

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), separators=(",", ":"), ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Part:
        return cls(kind=data.get("kind"), text=data.get("text"), data=data.get("data"))
