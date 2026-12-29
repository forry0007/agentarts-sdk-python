"""Thread-safe in-memory store for A2ATask instances used by A2aAdapter."""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone

from .a2a_task import A2ATask

LOG = logging.getLogger(__name__)


class InMemoryTaskStore:
    """In-memory task store bounded by ``max_tasks`` and ``task_ttl_ms``.

    Tasks are indexed by ID and by context ID. Tasks whose status timestamp is older
    than ``task_ttl_ms`` are expired and evicted on access or on the next save.
    With ``task_ttl_ms <= 0`` or a missing/invalid timestamp, a task never expires.
    """

    def __init__(self, max_tasks: int = 1000, task_ttl_ms: int = 24 * 60 * 60 * 1000) -> None:
        self._tasks: dict[str, A2ATask] = {}
        self._context_index: dict[str, list[str]] = {}
        self._max_tasks = max_tasks
        self._task_ttl_ms = task_ttl_ms
        self._lock = threading.RLock()

    def save(self, task: A2ATask) -> None:
        """Store or replace a task, evicting expired tasks and the oldest task if needed."""
        with self._lock:
            self._evict_expired_tasks()
            if task.id not in self._tasks and len(self._tasks) >= self._max_tasks:
                self._evict_oldest()
            self._tasks[task.id] = task
            if task.context_id is not None:
                ids = self._context_index.setdefault(task.context_id, [])
                if task.id not in ids:
                    ids.append(task.id)
            LOG.debug("Saved task %s", task.id)

    def get(self, task_id: str) -> A2ATask | None:
        """Retrieve a task by ID, deleting and returning None if it has expired."""
        with self._lock:
            task = self._tasks.get(task_id)
            if task is not None and self._is_expired(task):
                self._delete(task_id)
                return None
            return task

    def _is_expired(self, task: A2ATask) -> bool:
        if (
            self._task_ttl_ms <= 0
            or task.status is None
            or task.status.timestamp is None
        ):
            return False
        try:
            text = task.status.timestamp.replace("Z", "+00:00")
            parsed = datetime.fromisoformat(text)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            epoch_milli = parsed.timestamp() * 1000
            return time.time() * 1000 - epoch_milli > self._task_ttl_ms
        except (ValueError, TypeError, OverflowError):
            return False

    def _evict_oldest(self) -> None:
        if not self._tasks:
            return
        oldest_id = min(
            self._tasks,
            key=lambda task_id: (
                self._tasks[task_id].status.timestamp
                if self._tasks[task_id].status is not None
                and self._tasks[task_id].status.timestamp is not None
                else ""
            ),
        )
        self._delete(oldest_id)

    def _evict_expired_tasks(self) -> None:
        expired = [task_id for task_id, task in self._tasks.items() if self._is_expired(task)]
        for task_id in expired:
            self._delete(task_id)

    def _delete(self, task_id: str) -> None:
        task = self._tasks.pop(task_id, None)
        if task is not None and task.context_id is not None:
            ids = self._context_index.get(task.context_id)
            if ids is not None and task_id in ids:
                ids.remove(task_id)
