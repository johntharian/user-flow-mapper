from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Optional

from .status import JobStatus

@dataclass(slots=True)
class Job:
    job_id: str
    status: JobStatus =JobStatus.PENDING
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    result: Optional[Any] = None
    error: Optional[str] = None

    def mark_running(self) -> None:
        self.status = JobStatus.RUNNING
        self.started_at = datetime.utcnow()

    def mark_completed(self, result: Any) -> None:
        self.status = JobStatus.COMPLETED
        self.result = result
        self.finished_at = datetime.utcnow()

    def mark_failed(self,error: str) -> None:
        self.status = JobStatus.FAILED
        self.error = error
        self.finished_at = datetime.utcnow()

    
    