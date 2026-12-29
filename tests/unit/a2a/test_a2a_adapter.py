"""End-to-end HTTP tests for A2aAdapter mounted on a Starlette app (port of A2aAdapterTest)."""

import json
import re

import pytest
from starlette.applications import Starlette
from starlette.testclient import TestClient

from agentarts.sdk.a2a import A2aAdapter, AgentCardBuilder, Artifact, Part


def _card():
    return (
        AgentCardBuilder.create()
        .name("test-agent")
        .description("desc")
        .url("http://localhost/a2a")
        .version("1.0")
        .protocol_version("0.3.0")
        .build()
    )


def _mount(adapter: A2aAdapter) -> TestClient:
    app = Starlette()
    adapter.mount(app)
    return TestClient(app)


def _rpc(method: str, rpc_id: int, params=None) -> str:
    payload = {"jsonrpc": "2.0", "id": rpc_id, "method": method}
    if params is not None:
        payload["params"] = params
    return json.dumps(payload)


def _message(text: str = "hello") -> dict:
    return {"role": "user", "parts": [{"kind": "text", "text": text}]}


def _extract_id(body: str) -> str | None:
    match = re.search(r'"id":"([a-f0-9]{32})"', body)
    return match.group(1) if match else None


def _sse_events(body: str) -> list[dict]:
    return [json.loads(line[6:]) for line in body.strip().split("\n\n")]


def test_builder_validation():
    with pytest.raises(ValueError, match="agentCard is required"):
        A2aAdapter.builder().execute(lambda msg, ctx, publish: None).build_adapter()
    with pytest.raises(ValueError, match="execute handler is required"):
        A2aAdapter.builder().agent_card(_card()).build_adapter()
    assert A2aAdapter.builder().agent_card(_card()).execute(
        lambda msg, ctx, publish: None
    ).build_adapter() is not None


def test_agent_card_discovery():
    client = _mount(
        A2aAdapter.builder().agent_card(_card()).execute(lambda msg, ctx, publish: None).build_adapter()
    )
    res = client.get("/.well-known/agent-card.json")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("application/json")
    assert res.headers["cache-control"] == "no-cache"
    assert '"name":"test-agent"' in res.text
    assert '"protocolVersion":"0.3.0"' in res.text


def test_message_send_success():
    captured = {}

    def execute(message, ctx, publish):
        captured["role"] = message.role
        captured["text"] = message.parts[0].text
        captured["task_id"] = ctx.taskId
        captured["context_id"] = ctx.contextId
        artifact = Artifact(name="result", parts=[Part.text("echo:hello")])
        publish(artifact)

    client = _mount(A2aAdapter.builder().agent_card(_card()).execute(execute).build_adapter())
    res = client.post("/a2a", content=_rpc("message/send", 1, {"message": _message()}))

    assert res.status_code == 200
    assert captured["role"] == "user"
    assert captured["text"] == "hello"
    assert captured["task_id"] is not None
    assert captured["context_id"] is not None
    body = res.json()
    assert body["id"] == 1
    assert body["result"]["kind"] == "task"
    assert body["result"]["status"]["state"] == "completed"
    assert body["result"]["artifacts"][0]["name"] == "result"
    assert len(body["result"]["artifacts"][0]["artifactId"]) == 32
    assert body["result"]["artifacts"][0]["parts"][0]["kind"] == "text"
    assert body["result"]["artifacts"][0]["parts"][0]["text"] == "echo:hello"
    assert body["result"]["contextId"] == captured["context_id"]


def test_message_send_failure():
    def execute(message, ctx, publish):
        raise RuntimeError("handler exploded")

    client = _mount(A2aAdapter.builder().agent_card(_card()).execute(execute).build_adapter())
    res = client.post("/a2a", content=_rpc("message/send", 2, {"message": _message("hi")}))

    assert res.status_code == 200
    assert '"kind":"task"' in res.text
    assert '"state":"failed"' in res.text
    assert "message" not in res.json()["result"]["status"]


def test_message_stream_sse():
    def execute(message, ctx, publish):
        publish(Artifact(parts=[Part.text("chunk")]))

    client = _mount(A2aAdapter.builder().agent_card(_card()).execute(execute).build_adapter())
    res = client.post("/a2a", content=_rpc("message/stream", 3, {"message": _message("hi")}))

    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/event-stream")
    assert res.text.endswith("\n\n")
    events = _sse_events(res.text)
    assert all(event["jsonrpc"] == "2.0" and event["id"] == 3 for event in events)

    task_event = events[0]["result"]
    assert task_event["kind"] == "task"
    assert task_event["status"]["state"] == "submitted"
    assert task_event["id"] == events[-1]["result"]["taskId"]
    assert task_event["contextId"] is not None

    working = events[1]["result"]
    assert working["kind"] == "status-update"
    assert working["status"]["state"] == "working"
    assert working["final"] is False

    artifact_event = events[2]["result"]
    assert artifact_event["kind"] == "artifact-update"
    assert artifact_event["lastChunk"] is True
    assert artifact_event["artifact"]["parts"][0]["text"] == "chunk"
    assert len(artifact_event["artifact"]["artifactId"]) == 32

    completed = events[-1]["result"]
    assert completed["kind"] == "status-update"
    assert completed["status"]["state"] == "completed"
    assert completed["final"] is True


def test_message_stream_sse_failure():
    def execute(message, ctx, publish):
        raise RuntimeError("stream exploded")

    client = _mount(A2aAdapter.builder().agent_card(_card()).execute(execute).build_adapter())
    res = client.post("/a2a", content=_rpc("message/stream", 4, {"message": _message("hi")}))
    events = _sse_events(res.text)
    final = events[-1]["result"]
    assert final["kind"] == "status-update"
    assert final["status"]["state"] == "failed"
    assert final["final"] is True
    assert "message" not in final["status"]


def test_tasks_get():
    client = _mount(
        A2aAdapter.builder().agent_card(_card()).execute(lambda msg, ctx, publish: None).build_adapter()
    )
    send_body = client.post(
        "/a2a", content=_rpc("message/send", 4, {"message": _message("hi")})
    ).text
    task_id = _extract_id(send_body)
    assert task_id is not None

    res = client.post("/a2a", content=_rpc("tasks/get", 5, {"id": task_id}))
    assert res.status_code == 200
    assert res.json()["result"]["id"] == task_id
    assert res.json()["result"]["status"]["state"] == "completed"


def test_tasks_cancel():
    client = _mount(
        A2aAdapter.builder().agent_card(_card()).execute(lambda msg, ctx, publish: None).build_adapter()
    )
    send_body = client.post(
        "/a2a", content=_rpc("message/send", 6, {"message": _message("hi")})
    ).text
    task_id = _extract_id(send_body)

    cancel_completed = client.post("/a2a", content=_rpc("tasks/cancel", 7, {"id": task_id}))
    assert cancel_completed.status_code == 200
    assert "already in terminal state" in cancel_completed.text


def test_json_rpc_errors():
    client = _mount(
        A2aAdapter.builder().agent_card(_card()).execute(lambda msg, ctx, publish: None).build_adapter()
    )
    assert "-32700" in client.post("/a2a", content="").text
    assert "-32700" in client.post("/a2a", content="not-json").text
    assert "-32601" in client.post("/a2a", content=_rpc("unknown/method", 9)).text
    assert "-32602" in client.post("/a2a", content=_rpc("message/send", 10)).text
    assert "-32602" in client.post("/a2a", content=_rpc("message/send", 11, {"other": 1})).text
    assert "task id is required" in client.post("/a2a", content=_rpc("tasks/get", 12, {})).text
    assert "Task not found" in client.post(
        "/a2a", content=_rpc("tasks/get", 13, {"id": "missing"})
    ).text


def test_authentication_rejected():
    client = _mount(
        A2aAdapter.builder()
        .agent_card(_card())
        .authenticate(lambda headers: None)
        .execute(lambda msg, ctx, publish: None)
        .build_adapter()
    )
    unauthorized = client.post("/a2a", content=_rpc("tasks/get", 14, {}))
    assert "Authentication required" in unauthorized.text


def test_authentication_throwing():
    def authenticate(headers):
        raise RuntimeError("bad token")

    client = _mount(
        A2aAdapter.builder()
        .agent_card(_card())
        .authenticate(authenticate)
        .execute(lambda msg, ctx, publish: None)
        .build_adapter()
    )
    failed = client.post("/a2a", content=_rpc("tasks/get", 15, {}))
    assert "Authentication failed" in failed.text
    assert "bad token" in failed.text


def test_authentication_accepted():
    executed = []

    client = _mount(
        A2aAdapter.builder()
        .agent_card(_card())
        .authenticate(lambda headers: "user-1")
        .execute(lambda msg, ctx, publish: executed.append(True))
        .build_adapter()
    )
    res = client.post("/a2a", content=_rpc("message/send", 16, {"message": _message("hi")}))
    assert '"state":"completed"' in res.text
    assert executed == [True]


def test_cors_and_custom_paths():
    client = _mount(
        A2aAdapter.builder()
        .agent_card(_card())
        .path("/rpc")
        .card_path("/card.json")
        .allowed_origins(["https://example.com"])
        .execute(lambda msg, ctx, publish: None)
        .build_adapter()
    )
    card_res = client.get("/card.json")
    assert card_res.status_code == 200

    preflight = client.options("/rpc", headers={"Origin": "https://example.com"})
    assert preflight.status_code == 204
    assert preflight.headers["access-control-allow-origin"] == "https://example.com"

    res = client.post(
        "/rpc",
        content=_rpc("message/send", 17, {"message": _message("hi"), "contextId": "ctx-123"}),
        headers={"Origin": "https://example.com"},
    )
    assert res.status_code == 200
    assert res.headers["access-control-allow-origin"] == "https://example.com"
    assert '"contextId":"ctx-123"' in res.text
