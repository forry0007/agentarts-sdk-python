"""Starlette/FastAPI HTTP adapter implementing the A2A 0.3.0 JSON-RPC protocol.

Mount onto a Starlette or FastAPI application via :meth:`A2aAdapter.mount` to expose
an Agent Card discovery endpoint (``GET /.well-known/agent-card.json`` by default) and
a JSON-RPC endpoint (``POST /a2a`` by default). Supported methods are
``message/send``, ``message/stream`` (SSE), ``tasks/get``, and ``tasks/cancel``.
Tasks are tracked in an :class:`InMemoryTaskStore`, and agent logic is supplied via
an ``execute`` handler. Create instances with :meth:`A2aAdapter.builder`.
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections.abc import AsyncGenerator, Callable, Mapping
from dataclasses import dataclass
from typing import Any

from starlette.requests import Request
from starlette.responses import Response, StreamingResponse
from starlette.routing import Route

from .model import (
    A2ATask,
    AgentCard,
    Artifact,
    InMemoryTaskStore,
    Message,
    Part,
    TaskState,
    TaskStatus,
)

LOG = logging.getLogger(__name__)

@dataclass(frozen=True)
class ExecutionContext:
    """Execution context carrying the task and conversation IDs."""

    task_id: str
    context_id: str

    @property
    def taskId(self) -> str:
        """Alias for ``task_id`` matching the Java/JS field name."""
        return self.task_id

    @property
    def contextId(self) -> str:
        """Alias for ``context_id`` matching the Java/JS field name."""
        return self.context_id


AuthenticateHandler = Callable[[Mapping[str, str]], str | None]
ExecuteHandler = Callable[[Message, ExecutionContext, Callable[[Artifact], None]], None]


class A2aAdapter:
    """ASGI adapter implementing A2A 0.3 JSON-RPC over Starlette/FastAPI."""

    DEFAULT_PATH = "/a2a"
    DEFAULT_CARD_PATH = "/.well-known/agent-card.json"

    def __init__(
        self,
        agent_card: AgentCard,
        execute_handler: ExecuteHandler,
        path: str = DEFAULT_PATH,
        card_path: str = DEFAULT_CARD_PATH,
        max_tasks: int = 1000,
        task_ttl_ms: int = 24 * 60 * 60 * 1000,
        allowed_origins: list[str] | None = None,
        authenticate_handler: AuthenticateHandler | None = None,
    ) -> None:
        self.agent_card = agent_card
        self.path = path
        self.card_path = card_path
        self.allowed_origins = allowed_origins if allowed_origins is not None else ["*"]
        self.authenticate_handler = authenticate_handler
        self.execute_handler = execute_handler
        self.task_store = InMemoryTaskStore(max_tasks, task_ttl_ms)
        self._routes: list[Route] | None = None

    @classmethod
    def builder(cls) -> A2aAdapterBuilder:
        """Create a new adapter builder."""
        return A2aAdapterBuilder()

    @property
    def routes(self) -> list[Route]:
        """Return the Starlette routes for this adapter (cached instance)."""
        if self._routes is None:
            routes = [Route(self.card_path, self._handle_agent_card, methods=["GET"])]
            if self.allowed_origins:
                routes.append(Route(self.path, self._handle_options, methods=["OPTIONS"]))
            routes.append(Route(self.path, self._handle_json_rpc, methods=["POST"]))
            self._routes = routes
        return self._routes

    def mount(self, app: Any) -> None:
        """Mount the Agent Card discovery and JSON-RPC routes onto a Starlette/FastAPI app."""
        app.router.routes.extend(self.routes)
        LOG.info("A2A adapter mounted: cardPath=%s, path=%s", self.card_path, self.path)

    def _cors_headers(self, request: Request) -> dict[str, str]:
        headers: dict[str, str] = {}
        if not self.allowed_origins:
            return headers
        origin = request.headers.get("origin")
        if "*" in self.allowed_origins:
            headers["Access-Control-Allow-Origin"] = "*"
        elif origin and origin in self.allowed_origins:
            headers["Access-Control-Allow-Origin"] = origin
            headers["Vary"] = "Origin"
        headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
        headers["Access-Control-Allow-Headers"] = "*"
        return headers

    def _json_response(
        self,
        request: Request,
        payload: dict[str, Any],
        status_code: int = 200,
    ) -> Response:
        return Response(
            content=_dumps(payload),
            status_code=status_code,
            media_type="application/json",
            headers=self._cors_headers(request),
        )

    def _send_json_rpc_error(
        self,
        request: Request,
        rpc_id: Any,
        code: int,
        message: str,
    ) -> Response:
        """Send a JSON-RPC 2.0 error response (HTTP 200)."""
        return self._json_response(
            request,
            {
                "jsonrpc": "2.0",
                "id": rpc_id if rpc_id is not None else "",
                "error": {"code": code, "message": message},
            },
        )

    async def _handle_options(self, request: Request) -> Response:
        return Response(status_code=204, headers=self._cors_headers(request))

    async def _handle_agent_card(self, request: Request) -> Response:
        """Serve the configured Agent Card as JSON with ``Cache-Control: no-cache``."""
        return Response(
            content=self.agent_card.to_json(),
            media_type="application/json",
            headers={"Cache-Control": "no-cache"},
        )

    async def _handle_json_rpc(self, request: Request) -> Response:
        """Parse a JSON-RPC request, run authentication, and dispatch to the method."""
        body = await request.body()
        if not body or not body.strip():
            return self._send_json_rpc_error(request, None, -32700, "Parse error: empty request body")
        try:
            payload = json.loads(body)
        except (ValueError, UnicodeDecodeError) as exc:
            return self._send_json_rpc_error(request, None, -32700, f"Parse error: {exc}")
        if not isinstance(payload, dict):
            return self._send_json_rpc_error(
                request, None, -32700, "Parse error: request must be a JSON object"
            )

        method = payload.get("method")
        rpc_id = payload.get("id")
        params = payload.get("params")
        LOG.debug("JSON-RPC request: method=%s, id=%s", method, rpc_id)

        if self.authenticate_handler is not None:
            try:
                user_id = self.authenticate_handler(request.headers)
            except Exception as exc:
                return self._send_json_rpc_error(
                    request, rpc_id, -32000, f"Authentication failed: {exc}"
                )
            if user_id is None:
                return self._send_json_rpc_error(request, rpc_id, -32000, "Authentication required")

        try:
            if method == "message/send":
                return await self._handle_tasks_send_message(request, rpc_id, params, False)
            if method == "message/stream":
                return await self._handle_tasks_send_message(request, rpc_id, params, True)
            if method == "tasks/get":
                return self._handle_tasks_get(request, rpc_id, params)
            if method == "tasks/cancel":
                return self._handle_tasks_cancel(request, rpc_id, params)
            return self._send_json_rpc_error(
                request, rpc_id, -32601, f"Method not found: {method}"
            )
        except Exception as exc:
            LOG.exception("Error processing JSON-RPC method: %s", method)
            return self._send_json_rpc_error(request, rpc_id, -32603, f"Internal error: {exc}")

    async def _handle_tasks_send_message(
        self,
        request: Request,
        rpc_id: Any,
        params: Any,
        is_stream: bool,
    ) -> Response:
        """Validate params, create a task, and delegate to sync or SSE handling."""
        if params is None:
            return self._send_json_rpc_error(
                request, rpc_id, -32602, "Invalid params: params is required"
            )
        message_map = params.get("message")
        if message_map is None:
            return self._send_json_rpc_error(
                request, rpc_id, -32602, "Invalid params: message is required"
            )
        message = self._parse_message(message_map)

        task_id = uuid.uuid4().hex
        context_id = params.get("contextId") or uuid.uuid4().hex
        task = A2ATask(task_id, context_id, TaskStatus(TaskState.TASK_STATE_SUBMITTED))
        self.task_store.save(task)

        if is_stream:
            return await self._handle_sse_response(request, rpc_id, task, message)
        return await self._handle_sync_response(request, rpc_id, task, message)

    async def _handle_sync_response(
        self,
        request: Request,
        rpc_id: Any,
        task: A2ATask,
        message: Message,
    ) -> Response:
        """Execute the agent synchronously and return a single JSON-RPC response."""
        task.status = TaskStatus(TaskState.TASK_STATE_WORKING)
        self.task_store.save(task)
        collected_artifacts: list[Artifact] = []
        publish = collected_artifacts.append

        try:
            await asyncio.to_thread(
                self.execute_handler,
                message,
                ExecutionContext(task.id, task.context_id),
                publish,
            )
            final_state = TaskState.TASK_STATE_COMPLETED
        except Exception as exc:
            LOG.exception("Execute handler failed for task %s", task.id)
            reason = str(exc) or ""
            task.status = TaskStatus(TaskState.TASK_STATE_FAILED, reason)
            self.task_store.save(task)
            return self._json_response(
                request,
                {
                    "jsonrpc": "2.0",
                    "id": rpc_id if rpc_id is not None else "",
                    "result": {
                        "kind": "task",
                        "id": task.id,
                        "contextId": task.context_id,
                        "status": {"state": TaskState.TASK_STATE_FAILED.value},
                    },
                },
            )

        task.status = TaskStatus(final_state)
        if collected_artifacts:
            for artifact in collected_artifacts:
                _ensure_artifact_id(artifact)
            task.artifacts = collected_artifacts
        self.task_store.save(task)

        result_map: dict[str, Any] = {
            "kind": "task",
            "id": task.id,
            "contextId": task.context_id,
            "status": {
                "state": final_state.value,
                "timestamp": task.status.timestamp,
            },
        }
        if collected_artifacts:
            result_map["artifacts"] = [artifact.to_dict() for artifact in collected_artifacts]

        LOG.info("tasks/send_message completed: taskId=%s, state=%s", task.id, final_state.value)
        return self._json_response(
            request,
            {"jsonrpc": "2.0", "id": rpc_id if rpc_id is not None else "", "result": result_map},
        )

    async def _handle_sse_response(
        self,
        request: Request,
        rpc_id: Any,
        task: A2ATask,
        message: Message,
    ) -> StreamingResponse:
        """Execute the agent in a worker thread and stream JSON-RPC SSE events."""
        loop = asyncio.get_running_loop()
        events: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
        collected_artifacts: list[Artifact] = []

        def emit(data: dict[str, Any] | None) -> None:
            try:
                loop.call_soon_threadsafe(events.put_nowait, data)
            except RuntimeError:
                LOG.debug("Event loop closed while emitting SSE event for task %s", task.id)

        def publish(artifact: Artifact) -> None:
            _ensure_artifact_id(artifact)
            collected_artifacts.append(artifact)
            emit(_sse_rpc_response(rpc_id, _artifact_update_event(task, artifact)))

        def run_executor() -> None:
            try:
                self.execute_handler(
                    message,
                    ExecutionContext(task.id, task.context_id),
                    publish,
                )
                task.status = TaskStatus(TaskState.TASK_STATE_COMPLETED)
                if collected_artifacts:
                    task.artifacts = collected_artifacts
                self.task_store.save(task)
                emit(_sse_rpc_response(rpc_id, _status_update_event(task, True)))
            except Exception as exc:
                LOG.exception("Execute handler failed for task %s", task.id)
                reason = str(exc) or ""
                task.status = TaskStatus(TaskState.TASK_STATE_FAILED, reason)
                self.task_store.save(task)
                emit(_sse_rpc_response(rpc_id, _status_update_event(task, True)))
            finally:
                emit(None)

        async def event_stream() -> AsyncGenerator[str, None]:
            yield _sse_event(_sse_rpc_response(rpc_id, task.to_dict()))
            task.status = TaskStatus(TaskState.TASK_STATE_WORKING)
            self.task_store.save(task)
            yield _sse_event(_sse_rpc_response(rpc_id, _status_update_event(task, False)))
            executor = asyncio.create_task(asyncio.to_thread(run_executor))
            try:
                while True:
                    data = await events.get()
                    if data is None:
                        break
                    yield _sse_event(data)
            finally:
                await executor
            LOG.info("tasks/send_message (SSE) completed: taskId=%s", task.id)

        headers = {"Cache-Control": "no-cache", **self._cors_headers(request)}
        return StreamingResponse(event_stream(), media_type="text/event-stream", headers=headers)

    def _handle_tasks_get(self, request: Request, rpc_id: Any, params: Any) -> Response:
        """Return the stored task for the given ``id``."""
        if params is None:
            return self._send_json_rpc_error(
                request, rpc_id, -32602, "Invalid params: params is required"
            )
        task_id = params.get("id")
        if not isinstance(task_id, str) or not task_id.strip():
            return self._send_json_rpc_error(
                request, rpc_id, -32602, "Invalid params: task id is required"
            )
        task = self.task_store.get(task_id)
        if task is None:
            return self._send_json_rpc_error(request, rpc_id, -32602, f"Task not found: {task_id}")
        return self._json_response(
            request, {"jsonrpc": "2.0", "id": rpc_id if rpc_id is not None else "", "result": task.to_dict()}
        )

    def _handle_tasks_cancel(self, request: Request, rpc_id: Any, params: Any) -> Response:
        """Mark a non-terminal task as CANCELED, or return an error."""
        if params is None:
            return self._send_json_rpc_error(
                request, rpc_id, -32602, "Invalid params: params is required"
            )
        task_id = params.get("id")
        if not isinstance(task_id, str) or not task_id.strip():
            return self._send_json_rpc_error(
                request, rpc_id, -32602, "Invalid params: task id is required"
            )
        task = self.task_store.get(task_id)
        if task is None:
            return self._send_json_rpc_error(request, rpc_id, -32602, f"Task not found: {task_id}")
        if task.status is not None and task.status.state is not None and task.status.state.is_terminal():
            return self._send_json_rpc_error(
                request,
                rpc_id,
                -32000,
                f"Task already in terminal state: {task.status.state.value}",
            )

        task.status = TaskStatus(TaskState.TASK_STATE_CANCELED, "Canceled by request")
        self.task_store.save(task)
        LOG.info("tasks/cancel completed: taskId=%s", task_id)
        return self._json_response(
            request, {"jsonrpc": "2.0", "id": rpc_id if rpc_id is not None else "", "result": task.to_dict()}
        )

    @staticmethod
    def _parse_message(message_map: dict[str, Any]) -> Message:
        message = Message(role=message_map.get("role"))
        parts_list = message_map.get("parts")
        if isinstance(parts_list, list):
            message.parts = [Part.from_dict(part_map) for part_map in parts_list]
        return message


def _dumps(payload: Any) -> str:
    return json.dumps(payload, separators=(",", ":"), ensure_ascii=False)


def _sse_event(data: dict[str, Any]) -> str:
    return "data: " + _dumps(data) + "\n\n"


def _sse_rpc_response(rpc_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": rpc_id if rpc_id is not None else "", "result": result}


def _status_update_event(task: A2ATask, final_event: bool) -> dict[str, Any]:
    return {
        "taskId": task.id,
        "contextId": task.context_id,
        "kind": "status-update",
        "status": task.status.to_dict() if task.status is not None else None,
        "final": final_event,
    }


def _artifact_update_event(task: A2ATask, artifact: Artifact) -> dict[str, Any]:
    return {
        "taskId": task.id,
        "contextId": task.context_id,
        "kind": "artifact-update",
        "artifact": artifact.to_dict(),
        "lastChunk": True,
    }


def _ensure_artifact_id(artifact: Artifact) -> None:
    if artifact.artifact_id is None or not str(artifact.artifact_id).strip():
        artifact.artifact_id = uuid.uuid4().hex


class A2aAdapterBuilder:
    """Fluent builder for :class:`A2aAdapter`."""

    def __init__(self) -> None:
        self._agent_card: AgentCard | None = None
        self._path: str = A2aAdapter.DEFAULT_PATH
        self._card_path: str = A2aAdapter.DEFAULT_CARD_PATH
        self._max_tasks: int = 1000
        self._task_ttl_ms: int = 24 * 60 * 60 * 1000
        self._allowed_origins: list[str] | None = ["*"]
        self._authenticate_handler: AuthenticateHandler | None = None
        self._execute_handler: ExecuteHandler | None = None

    def agent_card(self, agent_card: AgentCard) -> A2aAdapterBuilder:
        """Set the Agent Card served at the discovery endpoint."""
        self._agent_card = agent_card
        return self

    def path(self, path: str) -> A2aAdapterBuilder:
        """Set the JSON-RPC endpoint path (default: ``/a2a``)."""
        self._path = path
        return self

    def card_path(self, card_path: str) -> A2aAdapterBuilder:
        """Set the Agent Card discovery path (default: ``/.well-known/agent-card.json``)."""
        self._card_path = card_path
        return self

    def max_tasks(self, max_tasks: int) -> A2aAdapterBuilder:
        """Set the maximum number of tasks to store (default: 1000)."""
        self._max_tasks = max_tasks
        return self

    def task_ttl_ms(self, task_ttl_ms: int) -> A2aAdapterBuilder:
        """Set the task TTL in milliseconds (default: 24 hours)."""
        self._task_ttl_ms = task_ttl_ms
        return self

    def allowed_origins(self, allowed_origins: list[str] | None) -> A2aAdapterBuilder:
        """Set allowed CORS origins (default: ``["*"]``)."""
        self._allowed_origins = allowed_origins
        return self

    def authenticate(self, handler: AuthenticateHandler | None) -> A2aAdapterBuilder:
        """Set the authentication handler receiving HTTP headers."""
        self._authenticate_handler = handler
        return self

    def execute(self, handler: ExecuteHandler) -> A2aAdapterBuilder:
        """Set the execution handler for processing A2A messages."""
        self._execute_handler = handler
        return self

    def build_adapter(self) -> A2aAdapter:
        """Build and validate the A2A adapter."""
        if self._agent_card is None:
            raise ValueError("agentCard is required")
        if self._execute_handler is None:
            raise ValueError("execute handler is required")
        return A2aAdapter(
            agent_card=self._agent_card,
            execute_handler=self._execute_handler,
            path=self._path,
            card_path=self._card_path,
            max_tasks=self._max_tasks,
            task_ttl_ms=self._task_ttl_ms,
            allowed_origins=self._allowed_origins,
            authenticate_handler=self._authenticate_handler,
        )

    def build(self) -> A2aAdapter:
        """Alias for :meth:`build_adapter`."""
        return self.build_adapter()
