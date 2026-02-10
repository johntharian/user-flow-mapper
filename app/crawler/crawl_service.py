"""
Crawler engine using synchronous requests with BFS traversal.

Design trade-offs:
- Uses synchronous `requests` library instead of async (aiohttp/httpx).
  This keeps the implementation simple and debuggable.
- No rate limiting or robots.txt parsing is implemented.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Set, Tuple, Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from .auth import AuthProvider, NoAuthProvider
from .link_classifier import extract_classified_links, LinkInfo
from app.common.logger import get_logger

logger = get_logger(__name__)


@dataclass(slots=True)
class CrawlConfig:
    """
    Configuration for a crawl job.

    Attributes:
        start_url: Entry point URL to begin crawling from.
        max_depth: Maximum BFS depth from start_url (0 = start page only).
        page_limit: Stop after crawling this many pages.
        auth_provider: Authentication strategy for requests (None = no auth).
        request_timeout: Per-request timeout in seconds.
        include_nav_links: If True, every link counts; if False, only
                          content links are used for flow analysis.
    """
    start_url: str
    max_depth: int = 5
    page_limit: int = 10
    auth_provider: Optional[AuthProvider] = None
    request_timeout: int = 10
    include_nav_links: bool = False


@dataclass(slots=True)
class PageSnapshot:
    """Snapshot of a crawled page with extracted metadata."""
    url: str
    links: List[str]  # Content links (navigation filtered out)
    title: Optional[str] = None
    depth: int = 0
    all_links: Optional[List[str]] = None  # All links including navigation
    html: Optional[str] = None  # Raw HTML for LLM content extraction


def _normalize_url(url: str) -> str:
    """
    Normalize a URL by stripping trailing slashes and query/fragment.

    Examples:
        https://example.com/about/ → https://example.com/about
        https://example.com        → https://example.com/
    """
    parsed = urlparse(url)
    path = parsed.path.rstrip("/") or "/"
    return f"{parsed.scheme}://{parsed.netloc}{path}"


def _is_internal(base: str, target: str) -> bool:
    """Check if target URL belongs to the same domain as base URL."""
    return urlparse(base).netloc == urlparse(target).netloc


class CrawlerEngine:
    """
    BFS-based web crawler.

    Crawls a site starting from a given URL, collecting page snapshots
    (title, links, HTML) and edge relationships. Stops when max_depth
    or page_limit is reached.

    Navigation vs content links are classified per page, but ALL internal
    links are followed during crawling. The downstream pipeline decides
    which links to filter via global navigation detection.
    """

    def __init__(self, config: CrawlConfig):
        self.config = config
        self.start_url = _normalize_url(config.start_url)
        self.auth: AuthProvider = config.auth_provider or NoAuthProvider()

        self._visited: Set[str] = set()                # URLs already queued/crawled
        self._snapshots: List[PageSnapshot] = []       # Crawled page data
        self._edges: Set[Tuple[str, str]] = set()      # (source_url, target_url) pairs

    def run(self) -> Tuple[List[PageSnapshot], List[Tuple[str, str]], str]:
        """
        Execute BFS crawl and return collected data.

        Returns:
            Tuple of (snapshots, sorted_edges, start_url).
        """
        queue = deque([(self.start_url, 0)])
        self._visited.add(self.start_url)

        while queue and len(self._snapshots) < self.config.page_limit:
            current_url, depth = queue.popleft()
            logger.debug(f"Crawling: {current_url} (depth={depth})")

            content_links, all_links, title, html = self._fetch_page_data(current_url)
            
            # Include all links in the flow - pipeline will mark global nav
            # content_links is preserved for potential future use/filtering
            self._snapshots.append(
                PageSnapshot(
                    url=current_url, 
                    links=all_links,  # All internal links for flow
                    title=title, 
                    depth=depth,
                    all_links=all_links,
                    html=html,
                )
            )
            logger.debug(f"Found {len(all_links)} links on {current_url}")

            if depth >= self.config.max_depth:
                continue

            # Queue all links for crawling - global nav detection happens in pipeline
            for link in all_links:
                if link not in self._visited:
                    self._visited.add(link)
                    queue.append((link, depth + 1))

                self._edges.add((current_url, link))

        logger.info(f"Crawl complete: {len(self._snapshots)} pages, {len(self._edges)} edges")
        return self._snapshots, sorted(self._edges), self.start_url

    def _build_request_kwargs(self) -> Dict:
        """Build keyword args for requests.get(), applying auth headers."""
        kwargs: Dict = {"timeout": self.config.request_timeout}
        self.auth.apply(kwargs)
        return kwargs

    def _fetch_page_data(self, url: str) -> Tuple[List[str], List[str], Optional[str], Optional[str]]:
        """
        Fetch page content and extract classified links and title.
        
        Returns:
            Tuple of (content_links, all_links, page_title, html)
            - content_links: Links from main content areas (no nav/header/footer)
            - all_links: All internal links including navigation
            - page_title: Page title or None
            - html: Raw HTML content for LLM analysis
        """
        try:
            resp = requests.get(url, **self._build_request_kwargs())
            resp.raise_for_status()
        except Exception as e:
            logger.error(f"Failed to fetch {url}: {e}")
            return [], [], None, None

        html = resp.text
        soup = BeautifulSoup(html, "html.parser")

        # Extract page title
        title_tag = soup.find("title")
        title = title_tag.get_text(strip=True) if title_tag else None

        # Extract and classify all links
        classified_links = extract_classified_links(soup, url)
        
        # Filter and normalize
        content_links: Set[str] = set()
        all_links: Set[str] = set()
        
        for link_info in classified_links:
            try:
                absolute = _normalize_url(urljoin(url, link_info.url))
                if _is_internal(self.start_url, absolute):
                    all_links.add(absolute)
                    if link_info.is_content_link:
                        content_links.add(absolute)
            except Exception:
                # Skip malformed URLs
                continue

        return sorted(content_links), sorted(all_links), title, html


def crawl_site(config: CrawlConfig):
    """
    Convenience function to crawl a site with the given config.

    Creates a CrawlerEngine, runs the crawl, and returns the results.
    This is the public entry point used by job_service.
    """
    engine = CrawlerEngine(config)
    return engine.run()