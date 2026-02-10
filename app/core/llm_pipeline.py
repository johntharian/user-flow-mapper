"""
LLM-enhanced flow analysis pipeline.

Orchestrates the full LLM analysis workflow:
1. Extract structured page summaries from raw HTML snapshots.
2. Identify global navigation URLs from link frequency analysis.
3. Package everything into an LLM prompt payload (LLMInput).
4. Call the LLM provider and return the structured result.

The pipeline returns both the analysis result and the global navigation
list, so the transformer can tag URLs with is_global_nav without relying
on the LLM's own classification.
"""

from __future__ import annotations

import asyncio
from typing import Dict, List, Set, Tuple
from urllib.parse import urlparse

from app.crawler.crawl_service import PageSnapshot
from app.core.content_extractor import extract_summaries_from_snapshots
from app.llm.base import (
    LLMProvider, 
    LLMInput, 
    SiteContext, 
    FlowAnalysisResult,
)
from app.common.logger import get_logger

logger = get_logger(__name__)


def _identify_global_navigation(snapshots: List[PageSnapshot]) -> List[str]:
    """
    Identify URL paths that appear across most crawled pages.

    A link is considered global navigation if it appears on >= 60% of
    all pages (e.g., header/footer links like "/about", "/contact").
    Requires at least 5 pages to avoid false positives on small crawls.

    Args:
        snapshots: Crawled page snapshots with link lists.

    Returns:
        List of URL paths (e.g., ["/about", "/pricing"]) identified
        as global navigation. Empty if fewer than 5 pages.
    """
    if len(snapshots) < 5:
        return []

    # Count how many pages each link path appears on
    url_appearance_count: Dict[str, int] = {}
    for snapshot in snapshots:
        for link in snapshot.links or []:
            path = urlparse(link).path or "/"
            url_appearance_count[path] = url_appearance_count.get(path, 0) + 1

    # Paths appearing on 60%+ of pages are global navigation
    threshold = int(len(snapshots) * 0.6)
    global_nav = [
        url for url, count in url_appearance_count.items()
        if count >= threshold
    ]

    return global_nav


async def analyze_with_llm(
    snapshots: List[PageSnapshot],
    start_url: str,
    llm_provider: LLMProvider,
) -> Tuple[FlowAnalysisResult, List[str]]:
    """
    Analyze crawled pages with LLM and identify user journeys.
    
    Args:
        snapshots: Crawled page snapshots (with HTML)
        start_url: The starting URL
        llm_provider: LLM provider instance
        
    Returns:
        Tuple of (FlowAnalysisResult, global_nav_urls)
    """
    logger.info(f"Starting LLM analysis for {len(snapshots)} pages")
    
    # Extract domain
    parsed_start = urlparse(start_url)
    domain = parsed_start.netloc
    
    # Extract page summaries with content and links
    page_summaries = extract_summaries_from_snapshots(snapshots, start_url)
    logger.debug(f"Extracted {len(page_summaries)} page summaries")
    
    # Identify global navigation
    global_nav = _identify_global_navigation(snapshots)
    logger.debug(f"Identified {len(global_nav)} global navigation URLs")
    
    # Build LLM input
    site_context = SiteContext(
        domain=domain,
        start_url=parsed_start.path or "/",
        total_pages=len(snapshots),
        global_navigation=global_nav,
    )
    
    llm_input = LLMInput(
        site_context=site_context,
        pages=page_summaries,
    )
    
    # Log token estimate
    estimated_tokens = llm_provider.estimate_tokens(llm_input)
    logger.info(f"Estimated tokens for LLM: {estimated_tokens}")
    
    # Call LLM
    result = await llm_provider.analyze_site(llm_input)
    
    logger.info(f"LLM returned {len(result.user_flows)} user flows")
    
    return result, global_nav


def run_llm_analysis(
    snapshots: List[PageSnapshot],
    start_url: str,
    llm_provider: LLMProvider,
) -> Tuple[FlowAnalysisResult, List[str]]:
    """
    Synchronous wrapper for LLM analysis.

    Creates a new event loop for this thread instead of using asyncio.run(),
    which would fail if called from FastAPI's BackgroundTasks (which runs
    in a thread pool where the main loop may still be active).
    
    Returns:
        Tuple of (FlowAnalysisResult, global_nav_urls)
    """
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(analyze_with_llm(
            snapshots=snapshots,
            start_url=start_url,
            llm_provider=llm_provider,
        ))
    finally:
        loop.close()
