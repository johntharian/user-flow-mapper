"""
Job repository abstraction.

Provides a storage interface for Job objects. The abstract base class
enables swapping storage backends (in-memory, Redis, database) without
changing the service layer.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, List, Optional
from threading import Lock
from .jobs import Job, JobStatus


class JobRepository(ABC):
    """
    Abstract interface for job persistence.

    Implementations must be thread-safe, as jobs are created from the
    API thread and updated from BackgroundTasks worker threads.
    """

    @abstractmethod
    def create(self, job: Job) -> Job:
        """Persist a new job and return it."""
        ...

    @abstractmethod
    def get(self, job_id: str) -> Optional[Job]:
        """Retrieve a job by ID, or None if not found."""
        ...

    @abstractmethod
    def update(self, job: Job) -> None:
        """Update an existing job. Raises ValueError if job doesn't exist."""
        ...

    @abstractmethod
    def list_running(self) -> List[Job]:
        """Return all jobs currently in RUNNING state."""
        ...


class InMemoryJobRepository(JobRepository):
    """
    Thread-safe in-memory job store.

    Uses a dictionary guarded by a threading.Lock for concurrent access.
    Suitable for development and single-process deployments. For production
    use with multiple workers, replace with a Redis or database-backed
    implementation via the JobRepository interface.
    """

    def __init__(self):
        self._jobs: Dict[str, Job] = {}
        self._lock = Lock()

    def create(self, job: Job) -> Job:
        with self._lock:
            self._jobs[job.job_id] = job
        return job

    def get(self, job_id: str) -> Optional[Job]:
        with self._lock:
            return self._jobs.get(job_id)

    def update(self, job: Job) -> None:
        with self._lock:
            if job.job_id not in self._jobs:
                raise ValueError(f"Job {job.job_id} not found")
            self._jobs[job.job_id] = job

    def list_running(self) -> List[Job]:
        with self._lock:
            return [job for job in self._jobs.values() if job.status == JobStatus.RUNNING]