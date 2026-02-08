"""
Flow computation pipeline.

Transforms raw crawler output into structured user flow graphs,
applying noise reduction heuristics and path extraction.
"""

from __future__ import annotations

import uuid
from collections import defaultdict, deque
from typing import Dict, List, Set, Tuple

from app.crawler.crawl_service import PageSnapshot
from app.core.models import FlowGraphData, FlowNode, FlowEdge, FlowPath


def _generate_id() -> str:
    """Generate a unique UUID-based identifier."""
    return str(uuid.uuid4())


def _build_adjacency(edges: List[Tuple[str, str]]) -> Dict[str, Set[str]]:
    """Build adjacency list from edge list."""
    graph: Dict[str, Set[str]] = defaultdict(set)
    for src, dst in edges:
        graph[src].add(dst)
    return graph


def _detect_global_navigation(
    adjacency: Dict[str, Set[str]], 
    threshold_ratio: float = 0.6,
    min_pages: int = 3,
) -> Set[str]:
    """
    Identify global navigation links that appear on most pages.
    
    These are typically header/footer links that would create
    excessive noise in the flow graph.
    
    Heuristic: A page is considered global navigation if it
    receives incoming links from >= threshold_ratio of all pages.
    
    To avoid false positives on small graphs, requires at least
    min_pages source pages before considering any links as global nav.
    """
    total_pages = len(adjacency)
    
    # Don't filter on small graphs - not enough signal
    if total_pages < min_pages:
        return set()
    
    incoming_count: Dict[str, int] = defaultdict(int)
    for src in adjacency:
        for dst in adjacency[src]:
            incoming_count[dst] += 1

    return {
        page for page, count in incoming_count.items()
        if (count / total_pages) >= threshold_ratio
    }


def _extract_paths(
    start_url: str, 
    adjacency: Dict[str, Set[str]], 
    url_to_node_id: Dict[str, str],
    max_paths: int = 50
) -> List[FlowPath]:
    """
    Extract meaningful user navigation paths from the flow graph.
    
    Uses BFS to find all paths from start node to leaf nodes,
    limited to max_paths to prevent explosion on large graphs.
    """
    paths: List[FlowPath] = []
    queue = deque([[start_url]])

    while queue and len(paths) < max_paths:
        path = queue.popleft()
        last = path[-1]

        children = adjacency.get(last, set())
        if not children:
            # This is a terminal node - record the path
            node_ids = [url_to_node_id[url] for url in path if url in url_to_node_id]
            if node_ids:
                paths.append(FlowPath(id=_generate_id(), node_ids=node_ids))
            continue

        for child in children:
            if child in path:
                # Avoid cycles
                continue
            queue.append(path + [child])

    return paths


def _detect_dead_ends(adjacency: Dict[str, Set[str]]) -> List[str]:
    """Identify nodes with no outgoing links."""
    return [node for node, children in adjacency.items() if not children]


def _extract_url_group(url: str, base_url: str) -> str | None:
    """
    Extract the URL path group for grouping related pages.
    
    Example:
        /customers/finance -> "customers"
        /products/mobile -> "products"
        /about -> None (no subpath)
    """
    from urllib.parse import urlparse
    
    parsed = urlparse(url)
    path = parsed.path.strip("/")
    
    # Need at least two path segments to have a group
    parts = path.split("/")
    if len(parts) >= 2:
        return parts[0]  # First path segment is the group
    
    return None


def compute_flow(
    start_url: str, 
    snapshots: List[PageSnapshot], 
    edges: List[Tuple[str, str]]
) -> FlowGraphData:
    """
    Compute the user flow graph from crawler output.
    
    This is the main pipeline entry point that:
    1. Builds adjacency graph
    2. Detects and filters global navigation
    3. Creates structured nodes with UUID IDs
    4. Extracts meaningful user paths
    5. Identifies dead ends
    
    Args:
        start_url: The crawl entry point
        snapshots: Page data from crawler
        edges: Raw link relationships
        
    Returns:
        FlowGraphData ready for transformation to API response
    """
    # Build page info lookup from snapshots
    page_info: Dict[str, PageSnapshot] = {snap.url: snap for snap in snapshots}
    
    # Build raw adjacency graph
    adjacency = _build_adjacency(edges)

    # Collect all unique URLs - from edges AND snapshots
    all_urls: Set[str] = set(page_info.keys())  # Include all crawled pages
    all_urls.update(adjacency.keys())
    for children in adjacency.values():
        all_urls.update(children)

    # Detect global navigation links
    global_nav_urls = _detect_global_navigation(adjacency)

    # Build cleaned adjacency (without global nav)
    cleaned_adjacency: Dict[str, Set[str]] = {
        src: {dst for dst in children if dst not in global_nav_urls}
        for src, children in adjacency.items()
    }

    # Generate UUID-based node mapping
    url_to_node_id: Dict[str, str] = {url: _generate_id() for url in all_urls}

    # Determine dead ends - nodes with no outgoing links in cleaned graph
    # This includes: 1) nodes explicitly in adjacency with empty children
    #                2) nodes not in adjacency at all (never have outgoing links)
    dead_end_urls: Set[str] = set()
    for url in all_urls:
        children = cleaned_adjacency.get(url, set())
        if not children and url != start_url:
            dead_end_urls.add(url)

    # Calculate max depth
    max_depth = max((snap.depth for snap in snapshots), default=0)

    # Create flow nodes with proper type classification
    nodes: List[FlowNode] = []
    for url in all_urls:
        node_id = url_to_node_id[url]
        snapshot = page_info.get(url)
        
        # Classify node type
        if url == start_url:
            node_type = "start"
        elif url in dead_end_urls:
            node_type = "dead_end"
        else:
            node_type = "page"
        
        # Determine if node is global navigation
        is_global_nav = url in global_nav_urls
        
        # Extract URL path group
        group = _extract_url_group(url, start_url)
        
        nodes.append(FlowNode(
            id=node_id,
            url=url,
            title=snapshot.title if snapshot else None,
            node_type=node_type,
            depth=snapshot.depth if snapshot else 0,
            is_global_nav=is_global_nav,
            group=group,
        ))

    # Create flow edges from cleaned adjacency
    flow_edges: List[FlowEdge] = []
    for src, targets in cleaned_adjacency.items():
        src_id = url_to_node_id.get(src)
        if not src_id:
            continue
        for dst in targets:
            dst_id = url_to_node_id.get(dst)
            if dst_id:
                flow_edges.append(FlowEdge(
                    id=_generate_id(),
                    source_id=src_id,
                    target_id=dst_id,
                ))

    # Extract user paths
    paths = _extract_paths(start_url, cleaned_adjacency, url_to_node_id)

    # Get dead end node IDs
    dead_end_node_ids = [
        url_to_node_id[url] for url in dead_end_urls 
        if url in url_to_node_id
    ]

    return FlowGraphData(
        nodes=nodes,
        edges=flow_edges,
        start_node_id=url_to_node_id.get(start_url, ""),
        global_navigation_urls=sorted(global_nav_urls),
        paths=paths,
        dead_end_node_ids=dead_end_node_ids,
        max_depth=max_depth,
    )