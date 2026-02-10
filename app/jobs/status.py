"""
Job status enum.

Defines the lifecycle states a crawl job can be in.
Used by the Job model and serialized as string values in API responses.
"""

from enum import Enum


class JobStatus(str, Enum):
    """
    Lifecycle states for a crawl job.
    """
    PENDING = "pending"      # Job created, waiting to start
    RUNNING = "running"      # Crawl + analysis in progress
    COMPLETED = "completed"  # Finished successfully with result
    FAILED = "failed"        # Finished with error
    