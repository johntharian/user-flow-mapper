from app.jobs.repository import InMemoryJobRepository
from app.jobs.job_service import CrawlJobService

_repo = InMemoryJobRepository()

_job_service = CrawlJobService(_repo)

def get_crawl_service() -> CrawlJobService:
    return _job_service