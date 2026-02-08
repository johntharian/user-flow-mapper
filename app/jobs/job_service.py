from __future__ import annotations

import uuid
from typing import Optional, Any

from app.crawler.crawl_service import crawl_site, CrawlConfig
from app.crawler.auth import build_auth_provider
from app.core.pipeline import compute_flow
from app.core.transformers import flow_graph_to_api_response, flow_result_to_dict
from app.common.logger import get_logger
from .jobs import Job
from .repository import JobRepository
from .status import JobStatus

logger = get_logger(__name__)


class CrawlJobService:
    """Service for managing crawl job lifecycle."""
    
    def __init__(self, repo: JobRepository):
        self.repo = repo

    def start_job(self) -> str:
        """Create a new pending job and return its ID."""
        job_id = str(uuid.uuid4())
        job: Job = Job(job_id=job_id)
        self.repo.create(job)
        return job_id

    def get_job(self, job_id: str) -> Job | None:
        """Retrieve job by ID."""
        return self.repo.get(job_id)

    def run_job(self, job_id: str, crawl_config: Any) -> None:
        """
        Execute the crawl job in the background.
        
        Transforms crawler output through the pipeline and stores
        the structured flow result.
        """
        job = self.repo.get(job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")

        try:
            logger.info(f"Starting job {job_id} for {crawl_config.start_url}")
            job.mark_running()
            self.repo.update(job)

            # Build auth provider from request config
            auth_provider = None
            if crawl_config.auth:
                auth_provider = build_auth_provider(crawl_config.auth.model_dump())

            config = CrawlConfig(
                start_url=str(crawl_config.start_url),
                max_depth=crawl_config.max_depth,
                page_limit=crawl_config.page_limit,
                auth_provider=auth_provider
            )

            # Execute crawl
            snapshots, edges, start_url = crawl_site(config)

            # Transform to structured flow graph
            flow_graph = compute_flow(start_url, snapshots, edges)
            logger.info(f"Job {job_id} completed: {len(flow_graph.nodes)} nodes, {len(flow_graph.edges)} edges")

            # Convert to API response and serialize
            api_response = flow_graph_to_api_response(flow_graph)
            result_dict = flow_result_to_dict(api_response)

            job.mark_completed(result_dict)
            self.repo.update(job)

        except Exception as e:
            logger.error(f"Job {job_id} failed: {e}", exc_info=True)
            job.mark_failed(str(e))
            self.repo.update(job)

    def get_status(self, job_id: str) -> JobStatus | None:
        """Get job status by ID."""
        job = self.repo.get(job_id)
        return job.status if job else None

    def get_result(self, job_id: str) -> Any | None:
        """Get job result if completed."""
        job = self.repo.get(job_id)
        if not job or job.status != JobStatus.COMPLETED:
            return None
        return job.result