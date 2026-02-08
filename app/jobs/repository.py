from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict,List, Optional
from threading import Lock
from .jobs import Job

class JobRepository(ABC):
    @abstractmethod
    def create(self, job: Job) -> Job: ...

    @abstractmethod
    def get(self, job_id: str) -> Optional[Job]: ...

    @abstractmethod
    def update(self, job: Job) -> None: ...

    @abstractmethod
    def list_running(self) -> List[Job]: ...

class InMemoryJobRepository(JobRepository): 
    def __init__(self):
        self._jobs: Dict[str,Job] = {}
        self._lock = Lock()

    def create(self,job: Job) -> Job:
        with self._lock:
            self._jobs[job.job_id] = job
        return job

    def get(self,job_id: str) -> Optional[Job]:
        with self._lock:
            return self._jobs.get(job_id)

    def update(self,job: Job) -> None:
        with self._lock:
            if job.job_id not in self._jobs:
                raise ValueError(f"Job {job.job_id} not found")
            self._jobs[job.job_id] = job

    def list_running(self) -> List[Job]:
        with self._lock:
            return [job for job in self._jobs.values() if job.status == JobStatus.RUNNING]
    