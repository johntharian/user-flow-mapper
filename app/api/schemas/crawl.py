"""
Crawl API request/response schemas.

Defines Pydantic models for the /crawl endpoints, including:
- Authentication schemes (none, basic, bearer, custom header)
- Crawl request parameters (URL, depth, page limit)
- Status response for job polling
"""

from pydantic import Field
from pydantic import BaseModel, HttpUrl
from typing import Optional, Literal, Union


# ── Auth Schemes ─────────────────────────────────────────────────────────────

class NoAuth(BaseModel):
    """No authentication (default). Sends requests without credentials."""
    type: Literal["none"] = "none"

class BasicAuth(BaseModel):
    """HTTP Basic authentication (username + password)."""
    type: Literal["basic"] = "basic"
    username: str
    password: str

class BearerAuth(BaseModel):
    """Bearer token authentication (Authorization: Bearer <token>)."""
    type: Literal["bearer"] = "bearer"
    token: str = Field(
        ...,
        description="Bearer token",
    )

class HeaderAuth(BaseModel):
    """Custom header authentication (e.g., X-API-Key)."""
    type: Literal["header"] = "header"
    name: str = Field(
        ...,
        description="Header name",
    )
    value: str = Field(
        ...,
        description="Header value",
    )

AuthScheme = Union[NoAuth, BasicAuth, BearerAuth, HeaderAuth]


# ── Crawl Request / Response ────────────────────────────────────────────────

class CrawlRequest(BaseModel):
    """
    Parameters for starting a new crawl job.

    The crawler performs a BFS traversal starting from start_url,
    respecting max_depth and page_limit constraints.
    """
    start_url: HttpUrl                          # Entry point URL to crawl
    max_depth: int = 5                          # Max BFS depth from start
    page_limit: int = 10                        # Stop after N pages
    auth: Optional[AuthScheme] = Field(
        default=None,
        description="Optional authentication scheme",
    )

crawl_status = Literal["pending", "running", "completed", "failed"]

class CrawlStatusResponse(BaseModel):
    """Returned by status-polling and job-creation endpoints."""
    job_id: str                                 # Unique identifier for the crawl job
    status: crawl_status                        # pending / running / completed / failed
    error: Optional[str] = None                 # Set only on "failed" status
