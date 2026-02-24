"""WebSocket endpoint for real-time job progress.

WS /ws/{job_id}

Message types sent to client:
  {"type": "progress", "stage": "beat", "percent": 20, "message": "..."}
  {"type": "done",     "stage": "done", "percent": 100, "message": "Pipeline complete"}
  {"type": "error",    "stage": "",     "percent": 0,   "error": "..."}

The client should connect right after POST /api/jobs and listen until
type=="done" or type=="error".
"""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from loguru import logger

from livecut.api.job_store import job_store
from livecut.api.models import JobStatus

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/{job_id}")
async def job_progress_ws(websocket: WebSocket, job_id: str) -> None:
    """Stream pipeline progress events to the connected client."""
    record = job_store.get(job_id)
    if record is None:
        await websocket.close(code=4004, reason="Job not found")
        return

    await websocket.accept()
    logger.info(f"[ws] Client connected to job {job_id}")

    # If the job already finished before WS connected, send final state immediately
    if record.status in (JobStatus.DONE, JobStatus.FAILED):
        msg_type = "done" if record.status == JobStatus.DONE else "error"
        await websocket.send_text(json.dumps({
            "type": msg_type,
            "stage": record.stage.value if record.stage else "",
            "percent": record.percent,
            "message": record.message,
            "error": record.error,
        }))
        await websocket.close()
        return

    # Subscribe to progress events via asyncio.Queue
    queue: asyncio.Queue = asyncio.Queue(maxsize=64)
    job_store.subscribe(job_id, queue)

    try:
        while True:
            try:
                # Wait up to 30s for a new event; send heartbeat if timeout
                msg = await asyncio.wait_for(queue.get(), timeout=30.0)
            except asyncio.TimeoutError:
                # Heartbeat to keep connection alive
                await websocket.send_text(json.dumps({"type": "heartbeat"}))
                continue

            await websocket.send_text(json.dumps(msg))

            # Close after terminal events
            if msg.get("type") in ("done", "error"):
                break

    except WebSocketDisconnect:
        logger.info(f"[ws] Client disconnected from job {job_id}")
    except Exception as exc:
        logger.warning(f"[ws] Error on job {job_id}: {exc}")
    finally:
        job_store.unsubscribe(job_id, queue)
        logger.info(f"[ws] Connection closed for job {job_id}")
