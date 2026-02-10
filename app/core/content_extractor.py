"""
Content extractor for LLM-friendly page summaries.

Parses raw HTML pages into structured PageSummary objects containing:
- Title, headings (H1/H2), form fields, buttons, meta description
- Outgoing internal links with anchor text and semantic DOM location

The extracted data is intentionally truncated (e.g., max 10 headings,
50 links scanned) to keep LLM prompt size manageable while preserving
the most important signals for user-flow detection.
"""

from __future__ import annotations

from typing import List, Set
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup, Tag

from app.llm.base import PageSummary, PageContent, OutgoingLink
from app.common.logger import get_logger

logger = get_logger(__name__)


def _get_link_location(element: Tag) -> str:
    """
    Determine the semantic location of a link within the page.

    Walks up the DOM tree from the link element, checking:
    1. HTML5 semantic tags (nav, header, footer, main, article, aside)
    2. CSS class names containing navigation/layout keywords
    3. ARIA role attributes

    Returns one of: "nav", "header", "footer", "main", "hero", "sidebar".
    Defaults to "main" if no layout container is found.
    """
    for parent in element.parents:
        if parent.name == "nav":
            return "nav"
        if parent.name == "header":
            return "header"
        if parent.name == "footer":
            return "footer"
        if parent.name == "main":
            return "main"
        if parent.name == "article":
            return "main"
        if parent.name == "aside":
            return "sidebar"
        
        # Check class names
        if parent.get("class"):
            classes = " ".join(parent.get("class", [])).lower()
            if "nav" in classes or "menu" in classes:
                return "nav"
            if "header" in classes:
                return "header"
            if "footer" in classes:
                return "footer"
            if "hero" in classes or "banner" in classes:
                return "hero"
            if "sidebar" in classes:
                return "sidebar"
        
        # Check role attribute
        role = parent.get("role", "").lower()
        if role == "navigation":
            return "nav"
        if role == "banner":
            return "header"
        if role == "contentinfo":
            return "footer"
        if role == "main":
            return "main"
    
    return "main"  # Default to main content


def extract_page_summary(html: str, url: str, base_url: str) -> PageSummary:
    """
    Extract a comprehensive page summary from raw HTML.

    Produces a PageSummary with structured content and outgoing links,
    ready for LLM prompt serialization.

    Args:
        html: Raw HTML content of the page.
        url: Absolute URL of this page.
        base_url: Base URL of the site (used to resolve relative links
                  and filter out external domains).

    Returns:
        PageSummary with title, content, and outgoing links.
    """
    soup = BeautifulSoup(html, "html.parser")
    
    # Extract title
    title = None
    title_tag = soup.find("title")
    if title_tag:
        title = title_tag.get_text(strip=True)[:100]
    
    # Extract headings (H1, H2)
    headings = []
    for tag in soup.find_all(["h1", "h2"], limit=10):
        text = tag.get_text(strip=True)
        if text and len(text) < 100:
            headings.append(text)
    
    # Extract form field names/labels
    forms = []
    for input_tag in soup.find_all("input", limit=15):
        input_type = input_tag.get("type", "text")
        if input_type in ["hidden", "submit", "button"]:
            continue
        name = input_tag.get("name") or input_tag.get("placeholder") or input_tag.get("id")
        if name and name not in forms:
            forms.append(name)
    
    for label in soup.find_all("label", limit=10):
        text = label.get_text(strip=True)
        if text and len(text) < 50 and text not in forms:
            forms.append(text)
    
    # Extract button text
    buttons = []
    for btn in soup.find_all(["button"], limit=10):
        text = btn.get_text(strip=True)
        if text and len(text) < 50 and text not in buttons:
            buttons.append(text)
    
    for input_btn in soup.find_all("input", {"type": ["submit", "button"]}, limit=5):
        text = input_btn.get("value")
        if text and len(text) < 50 and text not in buttons:
            buttons.append(text)
    
    # Extract meta description
    meta_description = None
    meta_tag = soup.find("meta", attrs={"name": "description"})
    if meta_tag and meta_tag.get("content"):
        meta_description = meta_tag["content"][:200]
    
    # Extract outgoing links with context
    outgoing_links = []
    base_netloc = urlparse(base_url).netloc
    seen_urls: Set[str] = set()
    
    for link in soup.find_all("a", href=True, limit=50):
        href = link.get("href", "")
        
        # Skip anchors and javascript
        if href.startswith("#") or href.startswith("javascript:"):
            continue
        
        # Resolve relative URLs
        try:
            absolute_url = urljoin(url, href)
            parsed = urlparse(absolute_url)
            
            # Only internal links
            if parsed.netloc != base_netloc:
                continue
            
            # Normalize URL
            normalized = f"{parsed.scheme}://{parsed.netloc}{parsed.path.rstrip('/') or '/'}"
            
            if normalized in seen_urls or normalized == url:
                continue
            seen_urls.add(normalized)
            
            # Get link text
            link_text = link.get_text(strip=True)[:50] if link.get_text(strip=True) else None
            
            # Get link location
            location = _get_link_location(link)
            
            outgoing_links.append(OutgoingLink(
                target_url=parsed.path or "/",
                link_text=link_text,
                location=location,
            ))
        except Exception:
            continue
    
    content = PageContent(
        headings=headings,
        forms=forms,
        buttons=buttons,
        meta_description=meta_description,
    )
    
    return PageSummary(
        url=urlparse(url).path or "/",
        title=title,
        content=content,
        outgoing_links=outgoing_links,
    )


def extract_summaries_from_snapshots(
    snapshots: list,
    base_url: str,
) -> List[PageSummary]:
    """
    Convert crawler PageSnapshots into LLM-ready PageSummaries.

    For each snapshot:
    - If HTML is available, runs full content extraction.
    - Otherwise, creates a minimal summary with just URL and title.

    Args:
        snapshots: List of PageSnapshot objects from the crawler.
        base_url: Site base URL for link resolution.

    Returns:
        List of PageSummary objects, one per snapshot.
    """
    summaries = []
    for snapshot in snapshots:
        if hasattr(snapshot, "html") and snapshot.html:
            summary = extract_page_summary(snapshot.html, snapshot.url, base_url)
            summaries.append(summary)
        else:
            # Fallback: minimal summary
            summaries.append(PageSummary(
                url=urlparse(snapshot.url).path or "/",
                title=getattr(snapshot, "title", None),
            ))
    return summaries
