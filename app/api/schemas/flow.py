"""
Flow schema models for API responses.

- LLM-based (FlowUrl, FlowStep, UserFlow, UserFlowResult) — used by
  the active LLM pipeline (llm_pipeline.py → llm_result_to_api_response).
  Served by GET /crawl/{job_id}/result.
"""

from pydantic import BaseModel, Field
from typing import List, Optional

# ============================================================================
# LLM-Based User Flow Schemas
# ============================================================================

class FlowUrl(BaseModel):
    """A URL within a flow step."""
    url: str = Field(..., description="Full page URL")
    title: Optional[str] = Field(None, description="Page title")
    is_global_nav: bool = Field(False, description="Whether this is a global navigation link")


class FlowStep(BaseModel):
    """A step in a user flow."""
    step: int = Field(..., description="Step number (1-indexed)")
    intent: str = Field(..., description="What the user does at this step (e.g., 'Browse Products')")
    urls: List[FlowUrl] = Field(default_factory=list, description="URLs belonging to this step")


class UserFlow(BaseModel):
    """A complete user flow."""
    flow_id: str = Field(..., description="Unique identifier")
    flow_name: str = Field(..., description="Name of the flow (e.g., 'Purchase Flow')")
    steps: List[FlowStep] = Field(default_factory=list, description="Ordered steps")


class FlowMetadata(BaseModel):
    """Metadata about the crawl and analysis."""
    crawl_url: str = Field(..., description="Starting URL that was crawled")
    crawl_date: str = Field(..., description="ISO date when crawl was performed")
    total_pages_crawled: int = Field(..., description="Total number of pages crawled")


class UserFlowResult(BaseModel):
    """
    User flow result for frontend rendering.

    Each flow is a sequence of steps with intent labels and grouped URLs.
    """
    metadata: FlowMetadata = Field(..., description="Crawl and analysis metadata")
    user_flows: List[UserFlow] = Field(default_factory=list, description="Detected user flows")
