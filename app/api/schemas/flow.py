"""
Flow schema models for API responses.

Provides structured JSON output for frontend UI rendering of user flows.
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any


class FlowNode(BaseModel):
    """Represents a page/node in the user flow graph."""
    id: str = Field(..., description="Unique UUID for this node")
    url: str = Field(..., description="Page URL")
    title: Optional[str] = Field(None, description="Page title extracted from <title> tag")
    type: str = Field(..., description="Node type: 'start', 'page', 'dead_end', 'group'")
    depth: int = Field(0, description="Distance from start node in terms of navigation steps")
    is_global_nav: bool = Field(False, description="True if this page appears on 60%+ of pages (navigation link)")
    group: Optional[str] = Field(None, description="URL path group this node belongs to (e.g., 'customers')")


class FlowEdge(BaseModel):
    """Represents a navigation link between two nodes."""
    id: str = Field(..., description="Unique UUID for this edge")
    source: str = Field(..., description="Source node ID")
    target: str = Field(..., description="Target node ID")


class FlowPath(BaseModel):
    """Represents a complete user journey from start to end."""
    id: str = Field(..., description="Unique UUID for this path")
    node_ids: List[str] = Field(..., description="Ordered list of node IDs in this path")
    length: int = Field(..., description="Number of steps in this path")


class FlowStatistics(BaseModel):
    """Summary statistics for the flow graph."""
    total_nodes: int = Field(..., description="Total number of unique pages crawled")
    total_edges: int = Field(..., description="Total number of navigation links")
    max_depth: int = Field(..., description="Maximum depth reached during crawl")
    global_nav_filtered: int = Field(..., description="Number of global nav links removed")
    dead_end_count: int = Field(..., description="Number of pages with no outgoing links")
    path_count: int = Field(..., description="Number of distinct user paths discovered")


class FlowResult(BaseModel):
    """
    Complete user flow representation for frontend rendering.
    
    This structured output enables frontend engineers to build
    visual flow diagrams without additional data transformation.
    """
    nodes: List[FlowNode] = Field(..., description="All pages in the flow graph")
    edges: List[FlowEdge] = Field(..., description="All navigation links (excluding global nav)")
    start_node_id: str = Field(..., description="Entry point node ID")
    global_navigation: List[str] = Field(
        default_factory=list, 
        description="URLs identified as global navigation (filtered out)"
    )
    paths: List[FlowPath] = Field(
        default_factory=list, 
        description="Discovered user journey paths"
    )
    dead_ends: List[str] = Field(
        default_factory=list, 
        description="Node IDs with no outgoing navigation"
    )
    statistics: FlowStatistics = Field(..., description="Summary statistics")
