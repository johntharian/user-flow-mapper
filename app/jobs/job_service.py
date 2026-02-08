from __future__ import annotations

import uuid
from typing import Optional

from app.crawler.crawl_service import crawl_site
from .jobs import Job
from .repository import JobRepository
from .status import JobStatus
from app.core.pipeline import compute_flow
from typing import Any
from app.crawler.crawl_service import CrawlConfig
from app.crawler.auth import build_auth_provider

class CrawlJobService:
    def __init__(self,repo: JobRepository):
        self.repo = repo

    def start_job(self) -> str:
        job_id = str(uuid.uuid4())
        job: Job = Job(job_id=job_id)
        self.repo.create(job)
        return job_id

    def get_job(self,job_id: str) -> Job | None:
        return self.repo.get(job_id)

    def run_job(self, job_id:str, crawl_config: Any) -> None:
        job = self.repo.get(job_id)
        if not job:
            raise ValueError(f"Job {job_id} not found")
            return
        
        try:
            job.mark_running()
            self.repo.update(job)

            # Assuming crawl_config is a CrawlRequest object (duck-typed or converted)
            # We need to construct CrawlConfig from it
            auth_provider = None
            if crawl_config.auth:
                 auth_provider = build_auth_provider(crawl_config.auth.model_dump())

            config = CrawlConfig(
                start_url=str(crawl_config.start_url),
                max_depth=crawl_config.max_depth,
                page_limit=crawl_config.page_limit,
                auth_provider=auth_provider
            )

            snapshots, edges, start_url = crawl_site(config)

            flow_graph = compute_flow(start_url, snapshots, edges)

            job.mark_completed(
                {
                    "nodes":flow_graph.nodes,
                    "edges": [list(e) for e in flow_graph.edges],
                    "global_navigation_removed": flow_graph.global_navigation_removed,
                    "paths": flow_graph.paths,
                    "dead_ends": flow_graph.dead_ends
                }
            )
            self.repo.update(job)
        except Exception as e:
            job.mark_failed(str(e))
            self.repo.update(job)

    def get_status(self, job_id: str) -> JobStatus | None:
        job = self.repo.get(job_id)
        return job.status if job else None


    def get_result(self, job_id: str) -> Any | None:
        job = self.repo.get(job_id)
        if not job or job.status != JobStatus.COMPLETED:
            return None
        return job.result   