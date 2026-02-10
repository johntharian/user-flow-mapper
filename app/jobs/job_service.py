"""
Crawl job service (application layer).

Orchestrates the full lifecycle of a crawl job:
1. Create a pending job and return its ID to the caller.
2. Execute crawl + analysis in a background thread.
3. Transform results and store them on the job for later retrieval.

Two analysis pipelines are available:
- LLM pipeline (run_job_with_llm): Uses Gemini for semantic user-flow detection.

Currently the API exclusively uses the LLM pipeline.
"""

from __future__ import annotations

import uuid
from typing import Optional, Any

from app.crawler.crawl_service import crawl_site, CrawlConfig
from app.crawler.auth import build_auth_provider
from app.core.transformers import (
    llm_result_to_api_response,
    user_flow_result_to_dict,
)
from app.common.logger import get_logger
from .jobs import Job
from .repository import JobRepository
from .status import JobStatus

logger = get_logger(__name__)


class CrawlJobService:
    """
    Service for managing crawl job lifecycle.

    Acts as the coordination layer between the API, crawler, analysis
    pipelines, and job persistence. Each public method corresponds to
    a distinct phase of the job lifecycle.
    """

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
        Execute crawl job with LLM-based intent classification.
        
        Uses configured LLM to analyze page content and
        produce semantic user flows with classified intents.
        """
        from app.llm import GeminiProvider
        from app.core.llm_pipeline import run_llm_analysis
        
        job = self.repo.get(job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")

        try:
            logger.info(f"Starting LLM job {job_id} for {crawl_config.start_url}")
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
            logger.info(f"Crawled {len(snapshots)} pages, analyzing with LLM...")

            # Initialize LLM provider
            llm_provider = GeminiProvider()
            
            # Run LLM analysis
            analysis_result, global_nav = run_llm_analysis(
                snapshots=snapshots,
                start_url=start_url,
                llm_provider=llm_provider,
            )
            
            logger.info(f"LLM job {job_id} completed: {len(analysis_result.user_flows)} flows detected")

            # Convert to API response and serialize
            api_response = llm_result_to_api_response(
                analysis_result=analysis_result,
                start_url=start_url,
                total_pages=len(snapshots),
                global_nav=global_nav,
            )
            result_dict = user_flow_result_to_dict(api_response)

            job.mark_completed(result_dict)
            self.repo.update(job)

        except Exception as e:
            logger.error(f"LLM job {job_id} failed: {e}", exc_info=True)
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