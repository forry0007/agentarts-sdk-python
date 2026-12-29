"""A2A Agent Card data model for the ``/.well-known/agent-card.json`` endpoint."""

from __future__ import annotations

import json
from typing import Any


class AgentCard:
    """Agent Card following A2A protocol spec 0.3.0.

    Null fields are omitted when serialized to JSON.
    """

    class Provider:
        """Provider / organization descriptor."""

        def __init__(self, organization: str | None = None, url: str | None = None) -> None:
            self.organization = organization
            self.url = url

        def to_dict(self) -> dict[str, Any]:
            result: dict[str, Any] = {}
            if self.organization is not None:
                result["organization"] = self.organization
            if self.url is not None:
                result["url"] = self.url
            return result

        @classmethod
        def from_dict(cls, data: dict[str, Any] | None) -> AgentCard.Provider | None:
            if data is None:
                return None
            return cls(organization=data.get("organization"), url=data.get("url"))

    class Capabilities:
        """Capability declarations."""

        def __init__(self, streaming: bool = False, push_notifications: bool = False) -> None:
            self.streaming = streaming
            self.push_notifications = push_notifications

        @property
        def pushNotifications(self) -> bool:
            """Alias for ``push_notifications``."""
            return self.push_notifications

        @pushNotifications.setter
        def pushNotifications(self, value: bool) -> None:
            self.push_notifications = value

        def to_dict(self) -> dict[str, Any]:
            return {
                "streaming": self.streaming,
                "pushNotifications": self.push_notifications,
            }

        @classmethod
        def from_dict(cls, data: dict[str, Any] | None) -> AgentCard.Capabilities | None:
            if data is None:
                return None
            return cls(
                streaming=bool(data.get("streaming", False)),
                push_notifications=bool(data.get("pushNotifications", False)),
            )

    class AgentSkill:
        """Skill descriptor advertised by an agent."""

        def __init__(
            self,
            id: str | None = None,
            name: str | None = None,
            description: str | None = None,
            tags: list[str] | None = None,
            examples: list[str] | None = None,
            input_modes: list[str] | None = None,
            output_modes: list[str] | None = None,
        ) -> None:
            self.id = id
            self.name = name
            self.description = description
            self.tags = tags
            self.examples = examples
            self.input_modes = input_modes
            self.output_modes = output_modes

        @property
        def inputModes(self) -> list[str] | None:
            """Alias for ``input_modes``."""
            return self.input_modes

        @inputModes.setter
        def inputModes(self, value: list[str] | None) -> None:
            self.input_modes = value

        @property
        def outputModes(self) -> list[str] | None:
            """Alias for ``output_modes``."""
            return self.output_modes

        @outputModes.setter
        def outputModes(self, value: list[str] | None) -> None:
            self.output_modes = value

        def to_dict(self) -> dict[str, Any]:
            result: dict[str, Any] = {}
            if self.id is not None:
                result["id"] = self.id
            if self.name is not None:
                result["name"] = self.name
            if self.description is not None:
                result["description"] = self.description
            if self.tags is not None:
                result["tags"] = self.tags
            if self.examples is not None:
                result["examples"] = self.examples
            if self.input_modes is not None:
                result["inputModes"] = self.input_modes
            if self.output_modes is not None:
                result["outputModes"] = self.output_modes
            return result

        @classmethod
        def from_dict(cls, data: dict[str, Any]) -> AgentCard.AgentSkill:
            return cls(
                id=data.get("id"),
                name=data.get("name"),
                description=data.get("description"),
                tags=data.get("tags"),
                examples=data.get("examples"),
                input_modes=data.get("inputModes"),
                output_modes=data.get("outputModes"),
            )

    def __init__(
        self,
        name: str | None = None,
        description: str | None = None,
        url: str | None = None,
        version: str | None = None,
        protocol_version: str | None = "0.3.0",
        preferred_transport: str | None = None,
        provider: Provider | None = None,
        capabilities: Capabilities | None = None,
        default_input_modes: list[str] | None = None,
        default_output_modes: list[str] | None = None,
        skills: list[AgentSkill] | None = None,
        security_schemes: dict[str, Any] | None = None,
        security: list[dict[str, list[str]]] | None = None,
    ) -> None:
        self.name = name
        self.description = description
        self.url = url
        self.version = version
        self.protocol_version = protocol_version
        self.preferred_transport = preferred_transport
        self.provider = provider
        self.capabilities = capabilities
        self.default_input_modes = default_input_modes
        self.default_output_modes = default_output_modes
        self.skills = skills
        self.security_schemes = security_schemes if security_schemes is not None else {}
        self.security = security if security is not None else []

    @property
    def protocolVersion(self) -> str | None:
        """Alias for ``protocol_version``."""
        return self.protocol_version

    @protocolVersion.setter
    def protocolVersion(self, value: str | None) -> None:
        self.protocol_version = value

    @property
    def preferredTransport(self) -> str | None:
        """Alias for ``preferred_transport``."""
        return self.preferred_transport

    @preferredTransport.setter
    def preferredTransport(self, value: str | None) -> None:
        self.preferred_transport = value

    @property
    def defaultInputModes(self) -> list[str] | None:
        """Alias for ``default_input_modes``."""
        return self.default_input_modes

    @defaultInputModes.setter
    def defaultInputModes(self, value: list[str] | None) -> None:
        self.default_input_modes = value

    @property
    def defaultOutputModes(self) -> list[str] | None:
        """Alias for ``default_output_modes``."""
        return self.default_output_modes

    @defaultOutputModes.setter
    def defaultOutputModes(self, value: list[str] | None) -> None:
        self.default_output_modes = value

    @property
    def securitySchemes(self) -> dict[str, Any]:
        """Alias for ``security_schemes``."""
        return self.security_schemes

    @securitySchemes.setter
    def securitySchemes(self, value: dict[str, Any]) -> None:
        self.security_schemes = value

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {}
        if self.name is not None:
            result["name"] = self.name
        if self.description is not None:
            result["description"] = self.description
        if self.url is not None:
            result["url"] = self.url
        if self.version is not None:
            result["version"] = self.version
        if self.protocol_version is not None:
            result["protocolVersion"] = self.protocol_version
        if self.preferred_transport is not None:
            result["preferredTransport"] = self.preferred_transport
        if self.provider is not None:
            result["provider"] = self.provider.to_dict()
        if self.capabilities is not None:
            result["capabilities"] = self.capabilities.to_dict()
        if self.default_input_modes is not None:
            result["defaultInputModes"] = self.default_input_modes
        if self.default_output_modes is not None:
            result["defaultOutputModes"] = self.default_output_modes
        if self.skills is not None:
            result["skills"] = [skill.to_dict() for skill in self.skills]
        if self.security_schemes is not None:
            result["securitySchemes"] = self.security_schemes
        if self.security is not None:
            result["security"] = self.security
        return result

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), separators=(",", ":"), ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AgentCard:
        skills = data.get("skills")
        return cls(
            name=data.get("name"),
            description=data.get("description"),
            url=data.get("url"),
            version=data.get("version"),
            protocol_version=data.get("protocolVersion"),
            preferred_transport=data.get("preferredTransport"),
            provider=AgentCard.Provider.from_dict(data.get("provider")),
            capabilities=AgentCard.Capabilities.from_dict(data.get("capabilities")),
            default_input_modes=data.get("defaultInputModes"),
            default_output_modes=data.get("defaultOutputModes"),
            skills=[AgentCard.AgentSkill.from_dict(s) for s in skills]
            if isinstance(skills, list)
            else None,
            security_schemes=data.get("securitySchemes"),
            security=data.get("security"),
        )
