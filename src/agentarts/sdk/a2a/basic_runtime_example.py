"""Basic Runtime Example with A2A support (port of Java ``BasicRuntimeExample``).

Run::

    python -m agentarts.sdk.a2a.basic_runtime_example [port]

Endpoints::

    GET  /ping                          - health check
    POST /invocations                   - sync JSON or SSE streaming
    GET  /.well-known/agent-card.json   - A2A Agent Card
    POST /a2a                           - A2A JSON-RPC / SSE
"""

from __future__ import annotations

import asyncio
import sys
from collections.abc import AsyncGenerator, Sequence
from typing import Any

from agentarts.sdk.runtime import AgentArtsRuntimeApp, PingStatus, RequestContext

from .adapter import A2aAdapter
from .model import AgentCard, AgentCardBuilder, Artifact, Part


class BasicRuntimeExample:
    """Standalone AgentArts runtime with an A2A adapter mounted on ``/a2a``."""

    AGENT_NAME = "my-a2a-agent"
    AGENT_URL = "http://localhost:9000/"

    @staticmethod
    def _java_hash_code(value: str) -> int:
        """Java ``String.hashCode()`` equivalent for stable user identifiers."""
        code = 0
        for ch in value:
            code = (31 * code + ord(ch)) & 0xFFFFFFFF
        if code >= 0x80000000:
            code -= 0x100000000
        return code

    @classmethod
    def create_agent_card(cls) -> AgentCard:
        """Create the A2A 0.3.0 Agent Card."""
        return (
            AgentCardBuilder.create()
            .name(cls.AGENT_NAME)
            .description("Python A2A agent on Huawei Cloud AgentArts")
            .url(cls.AGENT_URL)
            .version("1.0.0")
            .protocol_version("0.3.0")
            .capabilities(True, False)
            .default_input_modes("text", "text/plain", "application/json")
            .default_output_modes("text", "text/plain", "application/json")
            .add_skill("chat", "Chat", "General conversation")
            .provider("Huawei Cloud", "https://www.huaweicloud.com")
            .build()
        )

    @classmethod
    def create_adapter(cls) -> A2aAdapter:
        """Create the A2A adapter with authentication and echo execution logic."""

        def authenticate(headers: Any) -> str:
            api_key = headers.get("X-API-Key")
            if api_key is None or api_key != "secret":
                return "anonymous"
            return f"user-{cls._java_hash_code(api_key)}"

        def execute(message: Any, ctx: Any, publish: Any) -> None:
            text = "".join(part.text for part in message.parts if part.text is not None)
            artifact = Artifact(parts=[Part.text(f"Echo! {text}")])
            publish(artifact)

        return (
            A2aAdapter.builder()
            .agent_card(cls.create_agent_card())
            .authenticate(authenticate)
            .execute(execute)
            .path("/a2a")
            .max_tasks(1000)
            .build_adapter()
        )

    @classmethod
    def create_app(cls) -> AgentArtsRuntimeApp:
        """Build the runtime app with A2A adapter, entrypoint and ping handler."""
        app = AgentArtsRuntimeApp()
        app.set_a2a_adapter(cls.create_adapter())

        @app.entrypoint
        async def entrypoint(payload: dict, context: RequestContext) -> Any:
            message = payload.get("message", "")
            stream = bool(payload.get("stream"))
            session_id = context.session_id or ""

            if stream:

                async def chunks() -> AsyncGenerator[dict[str, Any], None]:
                    for i in range(5):
                        await asyncio.sleep(0.2)
                        yield {
                            "chunk": i,
                            "text": f"{message} (chunk {i})",
                            "sessionId": session_id,
                        }

                return chunks()

            return {
                "reply": f"Echo: {message}",
                "sessionId": session_id,
                "requestId": context.request_id or "",
            }

        @app.ping
        def ping() -> PingStatus:
            return PingStatus.HEALTHY

        return app

    @classmethod
    def main(cls, args: Sequence[str] | None = None) -> None:
        """Start the runtime server (default port 8080, override via first argument)."""
        argv = list(args) if args is not None else sys.argv[1:]
        port = int(argv[0]) if argv else 8080
        app = cls.create_app()
        print(f"Starting BasicRuntimeExample on port {port}...")
        print(f"  Health check:  GET  http://localhost:{port}/ping")
        print(f"  Invocation:    POST http://localhost:{port}/invocations")
        print(f"  A2A Card:      GET  http://localhost:{port}/.well-known/agent-card.json")
        print(f"  A2A JSON-RPC:  POST http://localhost:{port}/a2a")
        app.run(port=port)


if __name__ == "__main__":
    BasicRuntimeExample.main()
