"""A2A 0.3.0 protocol runtime adapter for Huawei Cloud AgentArts SDK.

Port of the Java ``agentarts-sdk-a2a`` module. Provides the Agent Card discovery
endpoint, JSON-RPC methods (``message/send``, ``message/stream``, ``tasks/get``,
``tasks/cancel``), SSE streaming, authentication/CORS, and an in-memory task store.

Example::

    from starlette.applications import Starlette
    from agentarts.sdk.a2a import A2aAdapter, AgentCardBuilder, Part

    card = AgentCardBuilder.create().name("my-agent").url("http://localhost:9000/").build()
    adapter = (
        A2aAdapter.builder()
        .agent_card(card)
        .execute(lambda msg, ctx, publish: None)
        .build_adapter()
    )
    app = Starlette()
    adapter.mount(app)
"""

from .adapter import (
    A2aAdapter,
    A2aAdapterBuilder,
    AuthenticateHandler,
    ExecuteHandler,
    ExecutionContext,
)
from .model import (
    A2ATask,
    AgentCard,
    AgentCardBuilder,
    Artifact,
    InMemoryTaskStore,
    Message,
    Part,
    TaskState,
    TaskStatus,
    utc_now_iso,
)

__all__ = [
    "A2ATask",
    "A2aAdapter",
    "A2aAdapterBuilder",
    "AgentCard",
    "AgentCardBuilder",
    "Artifact",
    "AuthenticateHandler",
    "ExecuteHandler",
    "ExecutionContext",
    "InMemoryTaskStore",
    "Message",
    "Part",
    "TaskState",
    "TaskStatus",
    "utc_now_iso",
]
