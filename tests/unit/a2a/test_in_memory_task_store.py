"""Unit tests for InMemoryTaskStore (port of InMemoryTaskStoreTest)."""

from datetime import datetime, timedelta, timezone

from agentarts.sdk.a2a import A2ATask, InMemoryTaskStore, TaskState, TaskStatus


def _task(task_id: str, context_id: str, timestamp: str | None) -> A2ATask:
    task = A2ATask(task_id, context_id, TaskStatus(TaskState.TASK_STATE_SUBMITTED))
    if timestamp is not None:
        task.status.timestamp = timestamp
    return task


def _iso(offset_seconds: int = 0) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=offset_seconds)).isoformat().replace(
        "+00:00", "Z"
    )


def test_save_and_get():
    store = InMemoryTaskStore()
    saved = _task("t1", "ctx1", _iso())
    store.save(saved)

    loaded = store.get("t1")
    assert loaded is saved
    assert loaded.context_id == "ctx1"


def test_get_unknown():
    assert InMemoryTaskStore().get("missing") is None


def test_overwrite_task():
    store = InMemoryTaskStore()
    first = _task("t1", "ctx1", _iso())
    second = _task("t1", "ctx1", _iso())
    second.status = TaskStatus(TaskState.TASK_STATE_COMPLETED)
    store.save(first)
    store.save(second)

    assert store.get("t1").status.state == TaskState.TASK_STATE_COMPLETED


def test_expired_task():
    store = InMemoryTaskStore(100, 1000)
    store.save(_task("old", "ctx1", _iso(-60)))
    store.save(_task("fresh", "ctx2", _iso()))

    assert store.get("old") is None
    assert store.get("fresh") is not None
    assert store.get("old") is None


def test_save_evicts_expired_tasks():
    store = InMemoryTaskStore(10, 1000)
    store.save(_task("old", "ctx1", _iso(-60)))
    store.save(_task("new", "ctx2", _iso()))
    assert store.get("old") is None
    assert store.get("new") is not None


def test_max_tasks_eviction():
    store = InMemoryTaskStore(2, 0)
    base = "2025-01-01T00:00:0"
    store.save(_task("t1", "ctx", base + "0Z"))
    store.save(_task("t2", "ctx", base + "1Z"))
    store.save(_task("t3", "ctx", base + "2Z"))

    assert store.get("t1") is None
    assert store.get("t2") is not None
    assert store.get("t3") is not None


def test_no_timestamp_or_ttl():
    short_ttl = InMemoryTaskStore(10, 1)
    short_ttl.save(_task("no-ts", "ctx", None))
    assert short_ttl.get("no-ts") is not None

    no_ttl = InMemoryTaskStore(10, 0)
    no_ttl.save(_task("old", "ctx", _iso(-3600)))
    assert no_ttl.get("old") is not None
