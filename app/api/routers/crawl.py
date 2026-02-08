import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from typing import Dict

from app.api.schemas.crawl import CrawlRequest, CrawlStatusResponse, FlowResult
from app.api.dependencies import get_crawl_service
from app.crawler.crawl_service import crawl_site
from app.jobs.job_service import CrawlJobService
from app.jobs.status import JobStatus

router = APIRouter()

# POST /crawl

@router.post("",response_model=CrawlStatusResponse)
async def create_crawl_job(req: CrawlRequest, bg: BackgroundTasks, service: CrawlJobService = Depends(get_crawl_service)) -> CrawlStatusResponse: 
    job_id = service.start_job()

    bg.add_task(service.run_job, job_id, req)

    return CrawlStatusResponse(job_id=job_id, status="running")

# GET /crawl/{job_id}

@router.get("/{job_id}", response_model = CrawlStatusResponse)
async def get_crawl_status(job_id: str, service: CrawlJobService = Depends(get_crawl_service)) -> CrawlStatusResponse:
    job = service.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return CrawlStatusResponse(job_id=job.job_id, status=job.status, error=job.error)

# Get /crawl/{job_id}/result

@router.get("/{job_id}/result", response_model= FlowResult)
async def get_crawl_result(job_id: str, service: CrawlJobService = Depends(get_crawl_service))-> FlowResult:
    job = service.get_job(job_id)
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if job.status != JobStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="Job not completed yet")

    return job.result
 