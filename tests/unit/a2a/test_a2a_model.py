"""Unit tests for the A2A model classes and AgentCardBuilder (port of A2aModelTest)."""

import json

from agentarts.sdk.a2a import (
    A2ATask,
    AgentCard,
    AgentCardBuilder,
    Artifact,
    Message,
    Part,
    TaskState,
    TaskStatus,
    utc_now_iso,
)


def test_agent_card_builder_builds_full_card():
    card = (
        AgentCardBuilder.create()
        .name("agent")
        .description("desc")
        .url("http://localhost/a2a")
        .version("2.0")
        .protocol_version("0.3.0")
        .preferred_transport("JSONRPC")
        .capabilities(True, True)
        .default_input_modes("text", "text/plain")
        .default_output_modes("text")
        .add_skill("chat", "Chat", "General conversation")
        .provider("Huawei Cloud", "https://www.huaweicloud.com")
        .security_scheme("bearer", {"type": "http"})
        .security_requirement("bearer")
        .build()
    )

    assert card.name == "agent"
    assert card.description == "desc"
    assert card.url == "http://localhost/a2a"
    assert card.version == "2.0"
    assert card.protocol_version == "0.3.0"
    assert card.protocolVersion == "0.3.0"
    assert card.preferred_transport == "JSONRPC"
    assert card.capabilities.streaming is True
    assert card.capabilities.pushNotifications is True
    assert card.default_input_modes == ["text", "text/plain"]
    assert card.default_output_modes == ["text"]
    assert len(card.skills) == 1
    assert card.skills[0].id == "chat"
    assert card.provider.organization == "Huawei Cloud"
    assert card.provider.url == "https://www.huaweicloud.com"
    assert "bearer" in card.security_schemes
    assert len(card.security) == 1


def test_agent_card_builder_defaults_and_defensive_copies():
    builder = AgentCardBuilder.create().name("a").url("http://localhost/").version("1.0")
    first = builder.build()
    assert first.protocol_version == "0.3.0"
    assert first.preferred_transport == "JSONRPC"
    assert first.capabilities is not None
    assert first.capabilities.streaming is False

    builder.name("b").default_input_modes("image")
    assert first.name == "a"
    assert first.default_input_modes == []

    skill = AgentCard.AgentSkill(id="s1")
    second = AgentCardBuilder.create().add_skill(skill).build()
    assert len(second.skills) == 1
    assert second.skills[0].id == "s1"
    assert AgentCardBuilder.create().add_skill(None).build().skills == []


def test_agent_card_json_serialization_omits_null_fields():
    card = AgentCardBuilder.create().name("demo").url("http://host/").version("1.0").build()
    data = json.loads(card.to_json())
    assert data["name"] == "demo"
    assert data["protocolVersion"] == "0.3.0"
    assert data["preferredTransport"] == "JSONRPC"
    assert "description" not in data
    assert "provider" not in data
    assert AgentCard.from_dict(data).to_dict() == data


def test_task_state_parsing():
    assert TaskState.from_json("TASK_STATE_SUBMITTED") == TaskState.TASK_STATE_SUBMITTED
    assert TaskState.from_json(4) == TaskState.TASK_STATE_COMPLETED
    assert TaskState.from_json("3") == TaskState.TASK_STATE_WORKING
    assert TaskState.from_json("TASK_STATE_FAILED") == TaskState.TASK_STATE_FAILED
    assert TaskState.from_json("completed") == TaskState.TASK_STATE_COMPLETED
    assert TaskState.from_json(None) is None
    assert TaskState.from_code(99) is None
    assert TaskState.from_value("UNKNOWN") is None

    assert TaskState.TASK_STATE_SUBMITTED.value == "submitted"
    assert TaskState.TASK_STATE_SUBMITTED.get_value() == "submitted"
    assert TaskState.TASK_STATE_SUBMITTED.get_number() == 1
    assert TaskState.from_value("input-required") == TaskState.TASK_STATE_INPUT_REQUIRED
    assert TaskState.from_value("INPUT-REQUIRED") == TaskState.TASK_STATE_INPUT_REQUIRED


def test_task_state_terminal():
    assert TaskState.TASK_STATE_COMPLETED.is_terminal()
    assert TaskState.TASK_STATE_CANCELED.is_terminal()
    assert TaskState.TASK_STATE_FAILED.is_terminal()
    assert not TaskState.TASK_STATE_SUBMITTED.is_terminal()
    assert not TaskState.TASK_STATE_WORKING.is_terminal()
    assert not TaskState.TASK_STATE_INPUT_REQUIRED.is_terminal()


def test_message_factories():
    user = Message.user_text("hello", "world")
    assert user.role == "user"
    assert len(user.parts) == 2
    assert user.parts[0].text == "hello"
    assert user.parts[0].kind == "text"

    agent = Message.agent_text("reply")
    assert agent.role == "agent"
    assert agent.parts[0].text == "reply"

    data = json.loads(user.to_json())
    assert data["role"] == "user"
    assert data["parts"][0]["text"] == "hello"
    assert data["parts"][0]["kind"] == "text"
    assert Message.from_dict(data).to_dict() == data


def test_part_factories():
    text = Part.text("hello")
    assert text.kind == "text"
    assert text.text == "hello"
    assert text.data is None

    data = Part.data('{"k":1}')
    assert data.kind == "data"
    assert data.data == '{"k":1}'

    empty = Part()
    empty.kind = "data"
    empty.data = None
    assert empty.kind == "data"
    assert empty.data is None
    assert "data" not in empty.to_dict()
    assert Part.from_dict({"kind": "data", "unknown": 1}).to_dict() == {"kind": "data"}


def test_artifact_model():
    artifact = Artifact(
        artifact_id="a1", name="result", description="output", parts=[Part.text("done")]
    )
    assert artifact.artifact_id == "a1"
    assert artifact.artifactId == "a1"
    assert artifact.name == "result"
    assert artifact.description == "output"
    assert len(artifact.parts) == 1

    data = json.loads(artifact.to_json())
    assert data["artifactId"] == "a1"
    assert data["name"] == "result"
    assert data["parts"][0]["text"] == "done"
    assert data["parts"][0]["kind"] == "text"
    assert Artifact.from_dict({**data, "unknown": 1}).to_dict() == data


def test_task_status_constructors():
    status = TaskStatus(TaskState.TASK_STATE_WORKING)
    assert status.state == TaskState.TASK_STATE_WORKING
    assert status.timestamp is not None
    assert utc_now_iso().endswith("Z")
    assert "T" in status.timestamp
    assert status.message is None

    with_message = TaskStatus(TaskState.TASK_STATE_FAILED, "boom")
    assert with_message.message == "boom"
    assert with_message.timestamp is not None
    assert json.loads(with_message.to_json())["state"] == "failed"
    assert "message" not in json.loads(with_message.to_json())

    empty = TaskStatus()
    assert empty.timestamp is None
    assert empty.to_dict() == {}


def test_a2a_task_model():
    task = A2ATask("t1", "ctx1", TaskStatus(TaskState.TASK_STATE_COMPLETED))
    task.artifacts = [Artifact()]
    task.history = [{"role": "user"}]
    task.metadata = {"k": "v"}

    data = json.loads(task.to_json())
    assert data["kind"] == "task"
    assert data["id"] == "t1"
    assert data["contextId"] == "ctx1"
    assert data["status"]["state"] == "completed"
    assert "artifacts" in data
    assert "history" in data
    assert "metadata" in data

    restored = A2ATask.from_dict(data)
    assert restored.kind == "task"
    assert restored.id == "t1"
    assert restored.contextId == "ctx1"
    assert restored.status.state == TaskState.TASK_STATE_COMPLETED
    assert len(restored.artifacts) == 1
