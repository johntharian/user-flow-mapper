from __future__ import annotations


from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Dict, List, Set, Tuple
from app.crawler.crawl_service import PageSnapshot

@dataclass(slots=True)
class FlowGraph:
    nodes: List[str]
    edges: List[Tuple[str, str]]
    global_navigation_removed: List[str]
    paths: List[List[str]]
    dead_ends: List[str]

def _build_adjacency(edges: List[Tuple[str,str]])-> Dict[str, Set[str]]:
    graph: Dict[str, Set[str]] = defaultdict(set)
    for src, dst in edges:
        graph[src].add(dst)
    return graph

def _detect_global_navigation(adjacency: Dict[str, Set[str]], threshold_ratio: float = 0.6) -> Set[str]:
    incoming_count: Dict[str,int] = defaultdict(int)
    for src in adjacency:
        for dst in adjacency[src]:
            incoming_count[dst] += 1
    
    total_pages = max(len(adjacency),1)
    
    return {
        page for page, count in incoming_count.items() if (count/total_pages) >= threshold_ratio
    }
    

def _extract_paths(start_url: str, adjacency: Dict[str, Set[str]], max_paths: int=50) -> List[List[str]]:
    paths: List[List[str]] = []
    queue = deque([[start_url]])

    while queue and len(paths) < max_paths:
        path = queue.popleft()
        last = path[-1]

        children = adjacency.get(last, set())
        if not children:
            paths.append(path)
            continue

        for child in children:
            if child in path:
                continue
            queue.append(path + [child])
    return paths

def _detect_dead_ends(adjacency: Dict[str, Set[str]]) -> List[str]:
    return [node for node, children in adjacency.items() if not children]


def compute_flow(start_url: str, snapshots: List[PageSnapshot], edges: List[Tuple[str,str]]) -> FlowGraph:
    
    adjacency = _build_adjacency(edges)

    nodes: Set[str] = set(adjacency.keys())
    for children in adjacency.values():
        nodes.update(children)

    global_nav = _detect_global_navigation(_build_adjacency(edges))

    cleaned_adjacency: Dict[str, Set[str]] = {
        src: {dst for dst in children if dst not in global_nav}
        for src, children in adjacency.items()
    }

    paths = _extract_paths(start_url, cleaned_adjacency)
    dead_ends = _detect_dead_ends(cleaned_adjacency)

    cleaned_edges: List[Tuple[str, str]] = [
        (src, dst)
        for src, children in cleaned_adjacency.items()
        for dst in children
    ]
    
    return FlowGraph(
        nodes= sorted(nodes),
        edges= sorted(cleaned_edges),
        global_navigation_removed= sorted(global_nav),
        paths= paths,
        dead_ends= sorted(dead_ends)
    )