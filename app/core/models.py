"""
Domain models for internal flow graph representation.

These models are independent of API schemas and crawler implementation,
providing a clean separation between layers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set


@dataclass(slots=True)
class PageInfo:
    """Internal representation of a crawled page."""
    url: str
    title: Optional[str] = None
    depth: int = 0
    outgoing_links: List[str] = field(default_factory=list)


@dataclass(slots=True)
class FlowNode:
    """Internal node representation for flow graph processing."""
    id: str
    url: str
    title: Optional[str] = None
    node_type: str = "page"  # "start", "page", "dead_end", "group"
    depth: int = 0
    is_global_nav: bool = False
    group: Optional[str] = None


@dataclass(slots=True)
class FlowEdge:
    """Internal edge representation for flow graph processing."""
    id: str
    source_id: str
    target_id: str


@dataclass(slots=True)
class FlowPath:
    """Internal path representation."""
    id: str
    node_ids: List[str] = field(default_factory=list)

    @property
    def length(self) -> int:
        return len(self.node_ids)


@dataclass(slots=True)
class FlowGraphData:
    """
    Complete internal flow graph representation.
    
    This is the domain model that the pipeline produces,
    which is then transformed to API schema for response.
    """
    nodes: List[FlowNode] = field(default_factory=list)
    edges: List[FlowEdge] = field(default_factory=list)
    start_node_id: str = ""
    global_navigation_urls: List[str] = field(default_factory=list)
    paths: List[FlowPath] = field(default_factory=list)
    dead_end_node_ids: List[str] = field(default_factory=list)
    max_depth: int = 0
