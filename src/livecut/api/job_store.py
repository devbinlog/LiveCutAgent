"""In-process job registry.

Stores job state in memory (MVP).  Replace with Redis for multi-worker deployments.
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from livecut.api.models import JobStatus, PipelineStage


@dataclass
class JobRecord:
    job_id: str
    status: JobStatus = JobStatus.PENDING
    stage: PipelineStage = PipelineStage.UPLOAD
    percent: int = 0
    message: str = ""
    error: str = ""

    # Paths
    work_dir: Path = field(default_factory=lambda: Path("."))
    cam_paths: list[Path] = field(default_factory=list)
    audio_path: Path | None = None

    # Results
    segments: list[dict[str, Any]] = field(default_factory=list)
    bpm: float | None = None
    params: dict[str, Any] = field(default_factory=dict)

    # WebSocket subscribers: set of asyncio.Queue
    _subscribers: list[Any] = field(default_factory=list, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)


class JobStore:
    """Thread-safe in-memory job registry."""

    def __init__(self) -> None:
        self._jobs: dict[str, JobRecord] = {}
        self._lock = threading.Lock()

    def create(self, work_dir: Path) -> JobRecord:
        job_id = str(uuid.uuid4())
        record = JobRecord(job_id=job_id, work_dir=work_dir)
        with self._lock:
            self._jobs[job_id] = record
        return record

    def get(self, job_id: str) -> JobRecord | None:
        return self._jobs.get(job_id)

    def require(self, job_id: str) -> JobRecord:
        record = self.get(job_id)
        if record is None:
            raise KeyError(f"Job not found: {job_id}")
        return record

    def update(
        self,
        job_id: str,
        *,
        status: JobStatus | None = None,
        stage: PipelineStage | None = None,
        percent: int | None = None,
        message: str | None = None,
        error: str | None = None,
    ) -> JobRecord:
        record = self.require(job_id)
        with record._lock:
            if status is not None:
                record.status = status
            if stage is not None:
                record.stage = stage
            if percent is not None:
                record.percent = percent
            if message is not None:
                record.message = message
            if error is not None:
                record.error = error
        return record

    def subscribe(self, job_id: str, queue: Any) -> None:
        record = self.require(job_id)
        with record._lock:
            record._subscribers.append(queue)

    def unsubscribe(self, job_id: str, queue: Any) -> None:
        record = self.get(job_id)
        if record:
            with record._lock:
                record._subscribers = [q for q in record._subscribers if q is not queue]

    def notify(self, job_id: str, message: dict) -> None:
        """Push a message to all WebSocket subscribers of *job_id*."""
        record = self.get(job_id)
        if not record:
            return
        with record._lock:
            subs = list(record._subscribers)
        for queue in subs:
            try:
                queue.put_nowait(message)
            except Exception:
                pass  # queue full or closed — ignore


# Singleton shared across the process
job_store = JobStore()
