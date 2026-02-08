"""
Transformers for converting between domain models and API schemas.

Provides clean boundaries between layers with explicit transformation logic.
"""

from typing import Dict

from app.api.schemas.flow import (
    FlowResult,
    FlowNode as ApiFlowNode,
    FlowEdge as ApiFlowEdge,
    FlowPath as ApiFlowPath,
    FlowStatistics,
)
from app.core.models import FlowGraphData, FlowNode, FlowEdge, FlowPath


def flow_graph_to_api_response(graph: FlowGraphData) -> FlowResult:
    """
    Transform internal FlowGraphData to API FlowResult.
    
    This transformer ensures the API contract remains stable
    even if internal representations change.
    """
    api_nodes = [
        ApiFlowNode(
            id=node.id,
            url=node.url,
            title=node.title,
            type=node.node_type,
            depth=node.depth,
            is_global_nav=node.is_global_nav,
            group=node.group,
        )
        for node in graph.nodes
    ]

    api_edges = [
        ApiFlowEdge(
            id=edge.id,
            source=edge.source_id,
            target=edge.target_id,
        )
        for edge in graph.edges
    ]

    api_paths = [
        ApiFlowPath(
            id=path.id,
            node_ids=path.node_ids,
            length=path.length,
        )
        for path in graph.paths
    ]

    statistics = FlowStatistics(
        total_nodes=len(graph.nodes),
        total_edges=len(graph.edges),
        max_depth=graph.max_depth,
        global_nav_filtered=len(graph.global_navigation_urls),
        dead_end_count=len(graph.dead_end_node_ids),
        path_count=len(graph.paths),
    )

    return FlowResult(
        nodes=api_nodes,
        edges=api_edges,
        start_node_id=graph.start_node_id,
        global_navigation=graph.global_navigation_urls,
        paths=api_paths,
        dead_ends=graph.dead_end_node_ids,
        statistics=statistics,
    )


def flow_result_to_dict(result: FlowResult) -> Dict:
    """Serialize FlowResult to dictionary for job storage."""
    return result.model_dump()
