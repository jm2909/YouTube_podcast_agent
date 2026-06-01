"""
Real-time progress tracking for the pipeline.

Uses a dict of asyncio.Queue per request (keyed by a unique request_id).
Each queue publishes progress events that a SSE endpoint can consume.
"""
from __future__ import annotations
import asyncio
import uuid
from typing import Optional
from datetime import datetime, timezone

_progress_queues: dict[str, asyncio.Queue] = {}
_lock: asyncio.Lock = asyncio.Lock()


class ProgressEvent:
    """A single progress event emitted during pipeline execution."""
    def __init__(
        self,
        event_type: str,        # "node_start" | "node_end" | "agent_progress" | "pipeline_done" | "error"
        node_name: str = "",
        agent_name: str = "",
        status: str = "",       # "running" | "completed" | "failed" | "skipped"
        message: str = "",
        progress_pct: float = 0.0,  # 0–100
        timestamp: str = "",
    ):
        self.event_type = event_type
        self.node_name = node_name
        self.agent_name = agent_name
        self.status = status
        self.message = message
        self.progress_pct = progress_pct
        self.timestamp = timestamp or datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict:
        return {
            "event_type": self.event_type,
            "node_name": self.node_name,
            "agent_name": self.agent_name,
            "status": self.status,
            "message": self.message,
            "progress_pct": self.progress_pct,
            "timestamp": self.timestamp,
        }


async def create_progress_queue(request_id: Optional[str] = None) -> str:
    """Create a new progress queue and return its ID."""
    rid = request_id or str(uuid.uuid4())
    async with _lock:
        _progress_queues[rid] = asyncio.Queue(maxsize=1000)
    return rid


async def publish_event(request_id: str, event: ProgressEvent) -> None:
    """Publish a progress event to the queue for the given request ID."""
    async with _lock:
        queue = _progress_queues.get(request_id)
    if queue:
        try:
            await queue.put(event)
        except asyncio.QueueFull:
            pass  # Drop events if queue is full


async def consume_events(request_id: str):
    """Async generator that yields events for a request. Used by SSE endpoint."""
    async with _lock:
        queue = _progress_queues.get(request_id)
    if not queue:
        return

    try:
        while True:
            try:
                # Wait for next event with timeout
                event = await asyncio.wait_for(queue.get(), timeout=60.0)
                yield event.to_dict()
                queue.task_done()
                if event.event_type == "pipeline_done" or event.event_type == "error":
                    break
            except asyncio.TimeoutError:
                # No event in 60s — send heartbeat / check if still alive
                yield {
                    "event_type": "heartbeat",
                    "message": "still processing...",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
    except asyncio.CancelledError:
        pass
    finally:
        await cleanup_queue(request_id)


async def cleanup_queue(request_id: str) -> None:
    """Remove the queue for a completed/cancelled request."""
    async with _lock:
        _progress_queues.pop(request_id, None)
