"""Integration tests for mounting A2aAdapter on AgentArtsRuntimeApp.

Mirrors the A2A setup of Java's BasicRuntimeExample.
"""

import json

from starlette.testclient import TestClient

from agentarts.sdk import AgentArtsRuntimeApp
from agentarts.sdk.a2a import A2aAdapter, AgentCardBuilder, Artifact, Part


def _java_hash_code(value: str) -> int:
    code = 0
    for ch in value:
        code = (31 * code + ord(ch)) & 0xFFFFFFFF
    if code >= 0x80000000:
        code -= 0x100000000
    return code


def _create_adapter() -> A2aAdapter:
    card = (
        AgentCardBuilder.create()
        .name("my-a2a-agent")
        .description("Python A2A agent on Huawei Cloud AgentArts")
        .url("http://localhost:9000/")
        .version("1.0.0")
        .protocol_version("0.3.0")
        .capabilities(True, False)
        .default_input_modes("text", "text/plain", "application/json")
        .default_output_modes("text", "text/plain", "application/json")
        .add_skill("chat", "Chat", "General conversation")
        .provider("Huawei Cloud", "https://www.huaweicloud.com")
        .build()
    )
    seen_users = []

    def authenticate(headers):
        api_key = headers.get("X-API-Key")
        user = "anonymous" if api_key is None or api_key != "secret" else f"user-{_java_hash_code(api_key)}"
        seen_users.append(user)
        return user

    def execute(message, ctx, publish):
        text = "".join(part.text for part in message.parts if part.text is not None)
        publish(Artifact(parts=[Part.text(f"Echo! {text}")]))

    adapter = (
        A2aAdapter.builder()
        .agent_card(card)
        .authenticate(authenticate)
        .execute(execute)
        .path("/a2a")
        .max_tasks(1000)
        .build_adapter()
    )
    adapter.seen_users = seen_users  # type: ignore[attr-defined]
    return adapter


def _rpc(method: str, rpc_id: int, params=None) -> str:
    payload = {"jsonrpc": "2.0", "id": rpc_id, "method": method}
    if params is not None:
        payload["params"] = params
    return json.dumps(payload)


def test_runtime_app_mounts_a2a_and_keeps_existing_endpoints():
    app = AgentArtsRuntimeApp()
    assert app.a2a_adapter is None

    adapter = _create_adapter()
    app.set_a2a_adapter(adapter)
    assert app.a2a_adapter is adapter

    @app.entrypoint
    def handler(payload: dict):
        return {"response": f"You said: {payload.get('message', '')}"}

    client = TestClient(app)

    assert client.get("/ping").status_code == 200
    assert client.post("/invocations", json={"message": "Hello!"}).json()["response"] == "You said: Hello!"

    card_res = client.get("/.well-known/agent-card.json")
    assert card_res.status_code == 200
    card = card_res.json()
    assert card["name"] == "my-a2a-agent"
    assert card["protocolVersion"] == "0.3.0"
    assert card["preferredTransport"] == "JSONRPC"
    assert card["capabilities"]["streaming"] is True
    assert card["skills"][0]["id"] == "chat"
    assert card["provider"]["organization"] == "Huawei Cloud"


def test_runtime_app_a2a_message_send_and_authentication():
    app = AgentArtsRuntimeApp()
    adapter = _create_adapter()
    app.set_a2a_adapter(adapter)
    client = TestClient(app)
    params = {"message": {"role": "user", "parts": [{"kind": "text", "text": "Hello!"}]}}

    res = client.post("/a2a", content=_rpc("message/send", 1, params), headers={"X-API-Key": "secret"})
    assert res.status_code == 200
    body = res.json()
    assert body["result"]["kind"] == "task"
    assert body["result"]["status"]["state"] == "completed"
    assert body["result"]["artifacts"][0]["parts"][0]["text"] == "Echo! Hello!"
    assert adapter.seen_users == [f"user-{_java_hash_code('secret')}"]

    res_anon = client.post("/a2a", content=_rpc("message/send", 2, params))
    assert res_anon.status_code == 200
    assert res_anon.json()["result"]["status"]["state"] == "completed"
    assert adapter.seen_users[-1] == "anonymous"


def test_runtime_app_a2a_message_stream_sse():
    app = AgentArtsRuntimeApp()
    app.set_a2a_adapter(_create_adapter())
    client = TestClient(app)
    params = {"message": {"role": "user", "parts": [{"kind": "text", "text": "Hi"}]}}

    res = client.post("/a2a", content=_rpc("message/stream", 3, params))
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/event-stream")
    events = [json.loads(line[6:]) for line in res.text.strip().split("\n\n")]
    assert events[0]["result"]["status"]["state"] == "submitted"
    assert events[-1]["result"]["status"]["state"] == "completed"
    assert any(
        event["result"].get("kind") == "artifact-update"
        and event["result"]["artifact"]["parts"][0]["text"] == "Echo! Hi"
        for event in events
    )


def test_runtime_app_replace_and_remove_a2a_adapter():
    app = AgentArtsRuntimeApp()
    client = TestClient(app)
    first = _create_adapter()
    app.set_a2a_adapter(first)
    assert client.get("/.well-known/agent-card.json").status_code == 200

    second = _create_adapter()
    second.agent_card.name = "replacement-agent"
    app.set_a2a_adapter(second)
    assert app.a2a_adapter is second
    assert client.get("/.well-known/agent-card.json").json()["name"] == "replacement-agent"
    assert len([r for r in app.router.routes if getattr(r, "path", None) == "/.well-known/agent-card.json"]) == 1

    app.set_a2a_adapter(None)
    assert app.a2a_adapter is None
    assert client.get("/.well-known/agent-card.json").status_code == 404
    assert client.get("/ping").status_code == 200
