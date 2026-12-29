"""Fluent builder for ``AgentCard``."""

from __future__ import annotations

from typing import Any

from .agent_card import AgentCard


class AgentCardBuilder:
    """Builds an A2A 0.3 agent card for ``/.well-known/agent-card.json``.

    Example::

        card = (
            AgentCardBuilder.create()
            .name("my-a2a-agent")
            .description("Python A2A agent on Huawei Cloud AgentArts")
            .url("http://localhost:9000/")
            .version("1.0.0")
            .protocol_version("0.3.0")
            .capabilities(True, False)
            .default_input_modes("text")
            .default_output_modes("text")
            .add_skill("chat", "Chat", "General conversation")
            .provider("Huawei Cloud", "https://www.huaweicloud.com")
            .build()
        )
    """

    def __init__(self) -> None:
        self._name: str | None = None
        self._description: str | None = None
        self._url: str | None = None
        self._version: str | None = None
        self._protocol_version: str | None = "0.3.0"
        self._preferred_transport: str | None = "JSONRPC"
        self._streaming: bool = False
        self._push_notifications: bool = False
        self._state_transition_history: bool = False
        self._default_input_modes: list[str] = []
        self._default_output_modes: list[str] = []
        self._skills: list[AgentCard.AgentSkill] = []
        self._provider: AgentCard.Provider | None = None
        self._security_schemes: dict[str, Any] = {}
        self._security: list[dict[str, list[str]]] = []

    @classmethod
    def create(cls) -> AgentCardBuilder:
        """Create a new builder instance."""
        return cls()

    def name(self, name: str | None) -> AgentCardBuilder:
        self._name = name
        return self

    def description(self, description: str | None) -> AgentCardBuilder:
        self._description = description
        return self

    def url(self, url: str | None) -> AgentCardBuilder:
        self._url = url
        return self

    def version(self, version: str | None) -> AgentCardBuilder:
        self._version = version
        return self

    def protocol_version(self, protocol_version: str | None) -> AgentCardBuilder:
        self._protocol_version = protocol_version
        return self

    def preferred_transport(self, preferred_transport: str | None) -> AgentCardBuilder:
        self._preferred_transport = preferred_transport
        return self

    def capabilities(
        self,
        streaming: bool,
        push_notifications: bool,
        state_transition_history: bool = False,
    ) -> AgentCardBuilder:
        self._streaming = streaming
        self._push_notifications = push_notifications
        self._state_transition_history = state_transition_history
        return self

    def default_input_modes(self, *modes: str) -> AgentCardBuilder:
        self._default_input_modes = list(modes)
        return self

    def default_output_modes(self, *modes: str) -> AgentCardBuilder:
        self._default_output_modes = list(modes)
        return self

    def add_skill(
        self,
        skill: AgentCard.AgentSkill | str | None,
        name: str | None = None,
        description: str | None = None,
    ) -> AgentCardBuilder:
        """Add a pre-built AgentSkill, or create one from ``id``, ``name``, ``description``.

        ``None`` is ignored, matching the Java ``addSkill(AgentSkill)`` overload.
        """
        if isinstance(skill, AgentCard.AgentSkill):
            self._skills.append(skill)
        elif skill is not None:
            self._skills.append(AgentCard.AgentSkill(id=skill, name=name, description=description))
        return self

    def skills(self, skills: list[AgentCard.AgentSkill] | None) -> AgentCardBuilder:
        self._skills = list(skills) if skills is not None else []
        return self

    def provider(self, organization: str | None, url: str | None) -> AgentCardBuilder:
        self._provider = AgentCard.Provider(organization=organization, url=url)
        return self

    def security_scheme(self, name: str, scheme: Any) -> AgentCardBuilder:
        self._security_schemes[name] = scheme
        return self

    def security_requirement(self, scheme_name: str, *scopes: str) -> AgentCardBuilder:
        self._security.append({scheme_name: list(scopes)})
        return self

    def build(self) -> AgentCard:
        """Build an AgentCard with defensive copies of all collection fields."""
        return AgentCard(
            name=self._name,
            description=self._description,
            url=self._url,
            version=self._version,
            protocol_version=self._protocol_version,
            preferred_transport=self._preferred_transport,
            provider=self._provider,
            capabilities=AgentCard.Capabilities(
                streaming=self._streaming,
                push_notifications=self._push_notifications,
            ),
            default_input_modes=list(self._default_input_modes),
            default_output_modes=list(self._default_output_modes),
            skills=list(self._skills),
            security_schemes=dict(self._security_schemes),
            security=list(self._security),
        )
