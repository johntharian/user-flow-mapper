"""
Job domain model.

Represents a single crawl job with lifecycle state management.
Jobs transition through: PENDING → RUNNING → COMPLETED | FAILED.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from .status import JobStatus


@dataclass(slots=True)
class Job:
    """
    Represents a crawl job with status tracking.

    A job is created in PENDING state when a crawl request is received,
    transitions to RUNNING when processing begins, and ends in either
    COMPLETED (with result data) or FAILED (with error message).

    Attributes:
        job_id: Unique identifier for this job (UUID).
        status: Current lifecycle state.
        created_at: Timestamp when the job was created.
        started_at: Timestamp when processing began (None if not started).
        finished_at: Timestamp when processing ended (None if still running).
        result: Serialized API response dict on success, None otherwise.
        error: Error message on failure, None otherwise.
    """
    job_id: str
    status: JobStatus = JobStatus.PENDING
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    result: Optional[Any] = None
    error: Optional[str] = None

    def mark_running(self) -> None:
        """Transition job to RUNNING state and record start time."""
        self.status = JobStatus.RUNNING
        self.started_at = datetime.utcnow()

    def mark_completed(self, result: Any) -> None:
        """Transition job to COMPLETED state with the given result data."""
        self.status = JobStatus.COMPLETED
        self.result = result
        self.finished_at = datetime.utcnow()

    def mark_failed(self, error: str) -> None:
        """Transition job to FAILED state with an error message."""
        self.status = JobStatus.FAILED
        self.error = error
        self.finished_at = datetime.utcnow()