"""Basic Agent Example - Simple agent using AgentArts SDK with A2A support."""

from agentarts.sdk import AgentArtsRuntimeApp
from agentarts.sdk.a2a import A2aAdapter, AgentCard, AgentCardBuilder, Artifact, Part

AGENT_NAME = "my-a2a-agent"
AGENT_URL = "http://localhost:9000/"


def _java_hash_code(value: str) -> int:
    """Java String.hashCode() equivalent for stable user identifiers."""
    code = 0
    for ch in value:
        code = (31 * code + ord(ch)) & 0xFFFFFFFF
    if code >= 0x80000000:
        code -= 0x100000000
    return code


def create_agent_card() -> AgentCard:
    """Create the A2A 0.3.0 Agent Card served at /.well-known/agent-card.json."""
    return (
        AgentCardBuilder.create()
        .name(AGENT_NAME)
        .description("Python A2A agent on Huawei Cloud AgentArts")
        .url(AGENT_URL)
        .version("1.0.0")
        .protocol_version("0.3.0")
        .capabilities(True, False)
        .default_input_modes("text", "text/plain", "application/json")
        .default_output_modes("text", "text/plain", "application/json")
        .add_skill("chat", "Chat", "General conversation")
        .provider("Huawei Cloud", "https://www.huaweicloud.com")
        .build()
    )


def create_adapter() -> A2aAdapter:
    """Build the A2A adapter with authentication and an echo execution handler."""

    def authenticate(headers):
        api_key = headers.get("X-API-Key")
        if api_key is None or api_key != "secret":
            return "anonymous"
        return f"user-{_java_hash_code(api_key)}"

    def execute(message, ctx, publish):
        text = "".join(part.text for part in message.parts if part.text is not None)
        reply = f"Echo! {text}"
        publish(Artifact(parts=[Part.text(reply)]))

    return (
        A2aAdapter.builder()
        .agent_card(create_agent_card())
        .authenticate(authenticate)
        .execute(execute)
        .path("/a2a")
        .max_tasks(1000)
        .build_adapter()
    )


app = AgentArtsRuntimeApp()
app.set_a2a_adapter(create_adapter())


@app.entrypoint
def handler(payload: dict):
    """
    Simple entrypoint that echoes back the message.

    This is a minimal example showing how to create an agent
    using AgentArts SDK Runtime App.

    Args:
        payload: The input payload containing 'message' field

    Returns:
        dict: Response with echoed message
    """
    message = payload.get("message", "")
    session_id = payload.get("session_id", "default-session")

    response_text = f"You said: {message}"

    return {
        "response": response_text,
        "session_id": session_id,
    }


if __name__ == "__main__":
    print("Starting Basic Agent Example...")
    print("Endpoints:")
    print("  - POST /invocations                  - Invoke the agent")
    print("  - GET  /ping                         - Health check")
    print("  - GET  /.well-known/agent-card.json  - A2A Agent Card")
    print("  - POST /a2a                          - A2A JSON-RPC / SSE")

    handler.run(host="0.0.0.0", port=8080)
