"""
Transformers for converting between domain models and API schemas.

Provides clean boundaries between layers with explicit transformation logic.
"""

from datetime import datetime
from typing import Dict, List, Optional

def llm_result_to_api_response(
    analysis_result: "FlowAnalysisResult",  # from app.llm.base
    start_url: str,
    total_pages: int,
    global_nav: Optional[List[str]] = None,
) -> "UserFlowResult":
    """
    Transform LLM FlowAnalysisResult to API UserFlowResult.
    
    Post-processing applied:
    1. Tags each URL with is_global_nav based on crawl-computed navigation.
    2. Removes redundant first steps from flows 2..N if they share the
       same starting URLs as the first flow's opening step.
    """
    from app.api.schemas.flow import (
        UserFlowResult,
        FlowMetadata,
        UserFlow,
        FlowStep,
        FlowUrl,
    )
    
    global_nav_set = set(global_nav or [])
    
    metadata = FlowMetadata(
        crawl_url=start_url,
        crawl_date=datetime.now().isoformat(),
        total_pages_crawled=total_pages,
    )
    
    api_flows: List[UserFlow] = []
    for flow in analysis_result.user_flows:
        api_steps: List[FlowStep] = []
        for step in flow.steps:
            api_urls = [
                FlowUrl(
                    url=u.url,
                    title=u.title,
                    is_global_nav=_is_nav_url(u.url, global_nav_set),
                )
                for u in step.urls
            ]
            api_steps.append(FlowStep(
                step=step.step,
                intent=step.intent,
                urls=api_urls,
            ))
        
        api_flows.append(UserFlow(
            flow_id=flow.flow_id,
            flow_name=flow.flow_name,
            steps=api_steps,
        ))
    
    # Post-process: remove redundant starting steps from flows 2..N
    api_flows = _dedup_starting_steps(api_flows)
    
    return UserFlowResult(
        metadata=metadata,
        user_flows=api_flows,
    )


def _is_nav_url(url: str, global_nav_paths: set) -> bool:
    """Check if a URL's path matches any global navigation path."""
    from urllib.parse import urlparse
    path = urlparse(url).path.rstrip("/") or "/"
    return path in global_nav_paths


def _dedup_starting_steps(flows: list) -> list:
    """
    Remove redundant first steps from flows 2..N.
    
    If a flow's first step has the exact same set of URLs as the
    first flow's first step, that step is removed and remaining
    steps are renumbered starting from 1.
    """
    if len(flows) < 2:
        return flows
    
    first_flow = flows[0]
    if not first_flow.steps:
        return flows
    
    first_step_urls = {u.url for u in first_flow.steps[0].urls}
    
    deduped: list = [first_flow]
    for flow in flows[1:]:
        if flow.steps:
            current_first_urls = {u.url for u in flow.steps[0].urls}
            if current_first_urls == first_step_urls:
                # Drop the redundant first step, renumber the rest
                remaining = flow.steps[1:]
                for i, step in enumerate(remaining, start=1):
                    step.step = i
                flow = flow.model_copy(update={"steps": remaining})
        deduped.append(flow)
    
    return deduped


def user_flow_result_to_dict(result: "UserFlowResult") -> Dict:
    """Serialize UserFlowResult to dictionary for job storage."""
    return result.model_dump()

