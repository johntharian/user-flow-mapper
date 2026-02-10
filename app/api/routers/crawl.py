"""
Crawl API router.

Exposes three endpoints for the crawl lifecycle:
- POST /crawl        → Start a new crawl job (returns immediately).
- GET  /crawl/{id}   → Poll job status.
- GET  /crawl/{id}/result → Retrieve completed results.

The crawl itself runs asynchronously via FastAPI BackgroundTasks,
so the POST returns instantly with a job ID for polling.
"""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from app.api.schemas.crawl import CrawlRequest, CrawlStatusResponse
from app.api.schemas.flow import UserFlowResult
from app.api.dependencies import get_crawl_service
from app.jobs.job_service import CrawlJobService
from app.jobs.status import JobStatus
from app.common.logger import get_logger

logger = get_logger(__name__)

router = APIRouter()

# POST /crawl — Start a new crawl job (returns job ID immediately)
@router.post("", response_model=CrawlStatusResponse)
async def create_crawl_job(
    req: CrawlRequest,
    bg: BackgroundTasks,
    service: CrawlJobService = Depends(get_crawl_service),
) -> CrawlStatusResponse:
    """
    Start a new crawl job.

    Creates a pending job, enqueues it for background processing,
    and immediately returns the job ID with status "running".
    The caller should poll GET /crawl/{job_id} for progress.

    Returns:
        CrawlStatusResponse with the new job_id and "running" status.
    """
    job_id = service.start_job()
    logger.info(f"Created crawl job {job_id} for {req.start_url}")
    bg.add_task(service.run_job, job_id, req)
    return CrawlStatusResponse(job_id=job_id, status=JobStatus.RUNNING)


# GET /crawl/{job_id} — Poll job status (pending / running / completed / failed)
@router.get("/{job_id}", response_model=CrawlStatusResponse)
async def get_crawl_status(
    job_id: str,
    service: CrawlJobService = Depends(get_crawl_service),
) -> CrawlStatusResponse:
    """
    Poll the status of a crawl job.

    Returns:
        CrawlStatusResponse with current status.

    Raises:
        404: Job not found.
    """
    job = service.get_job(job_id)
    if not job:
        logger.warning(f"Status requested for unknown job {job_id}")
        raise HTTPException(status_code=404, detail="Job not found")
    return CrawlStatusResponse(job_id=job.job_id, status=job.status, error=job.error)


# GET /crawl/{job_id}/result — Retrieve completed analysis results
@router.get("/{job_id}/result", response_model=UserFlowResult)
async def get_crawl_result(
    job_id: str,
    service: CrawlJobService = Depends(get_crawl_service),
) -> UserFlowResult:
    """
    Retrieve the result of a completed crawl job.

    Returns the full user flow analysis including metadata,
    identified user flows, and per-step intents.

    Returns:
        UserFlowResult with metadata and user_flows.

    Raises:
        404: Job not found.
        400: Job not yet completed.
    """
    job = service.get_job(job_id)
    if not job:
        logger.warning(f"Result requested for unknown job {job_id}")
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != JobStatus.COMPLETED:
        logger.info(f"Result requested for incomplete job {job_id} (status={job.status})")
        raise HTTPException(status_code=400, detail="Job not completed yet")
    logger.info(f"Returning result for job {job_id}")
    return job.result