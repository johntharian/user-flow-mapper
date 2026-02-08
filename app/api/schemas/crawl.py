from pydantic import Field
from pydantic import BaseModel, HttpUrl
from typing import Optional, List, Literal, Union

# Auth Schemes

class NoAuth(BaseModel):
    type: Literal["none"] = "none"

class BasicAuth(BaseModel):
    type: Literal["basic"] = "basic"
    username: str
    password: str

class BearerAuth(BaseModel):
    type: Literal["bearer"] = "bearer"
    token: str = Field(
        ...,
        description="Bearer token",
    )

class HeaderAuth(BaseModel):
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


# Crawl Request / Response

class CrawlRequest(BaseModel):
    start_url: HttpUrl
    max_depth: int = 1
    page_limit: int = 10
    auth: Optional[AuthScheme] = Field(
        default=None,
        description="Optional authentication scheme",
    )

crawl_status = Literal["pending", "running", "completed", "failed"]

class CrawlStatusResponse(BaseModel):
    job_id: str
    status: crawl_status
    error: Optional[str] = None

class FlowResult(BaseModel):
    nodes: List[str]
    edges: List[List[str]]
    global_navigation_removed: List[str]
    paths: List[List[str]]
    dead_ends: List[str]
    
    