"""
Dependency injection configuration.

Provides singleton instances for FastAPI's Depends() system.
The in-memory repository is used here for simplicity; 
"""

from app.jobs.repository import InMemoryJobRepository
from app.jobs.job_service import CrawlJobService

# Module-level singletons — shared across all requests.
_repo = InMemoryJobRepository()
_job_service = CrawlJobService(_repo)


def get_crawl_service() -> CrawlJobService:
    """Return the shared CrawlJobService instance for dependency injection."""
    return _job_service