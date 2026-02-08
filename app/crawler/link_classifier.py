"""
Link classification module.

Provides heuristics to distinguish navigation links (header, nav, footer)
from content links (main body, articles) to create meaningful user flows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Set, Tuple
from bs4 import BeautifulSoup, Tag


# Tags that typically contain navigation/utility links (not user flow)
NAVIGATION_TAGS = frozenset({"nav", "header", "footer"})

# Roles that indicate navigation areas
NAVIGATION_ROLES = frozenset({"navigation", "banner", "contentinfo"})

# Class name patterns that suggest navigation (checked via substring)
NAVIGATION_CLASS_PATTERNS = frozenset({
    "nav", "navbar", "menu", "header", "footer", 
    "sidebar", "aside", "toolbar", "breadcrumb"
})

# Tags that typically contain main content
CONTENT_TAGS = frozenset({"main", "article", "section"})

# Roles that indicate main content
CONTENT_ROLES = frozenset({"main", "article"})


@dataclass(slots=True)
class LinkInfo:
    """Classified link with context information."""
    url: str
    is_content_link: bool
    context: str  # "navigation", "content", "unknown"
    anchor_text: Optional[str] = None


def _get_element_classes(element: Tag) -> Set[str]:
    """Get all CSS classes from an element as lowercase set."""
    classes = element.get("class", [])
    if isinstance(classes, list):
        return {c.lower() for c in classes}
    return {classes.lower()} if classes else set()


def _has_navigation_class(element: Tag) -> bool:
    """Check if element has navigation-related CSS classes."""
    classes = _get_element_classes(element)
    for nav_pattern in NAVIGATION_CLASS_PATTERNS:
        for cls in classes:
            if nav_pattern in cls:
                return True
    return False


def _is_in_navigation_area(link_tag: Tag) -> bool:
    """
    Determine if a link is within a navigation container.
    
    Walks up the DOM tree checking for navigation elements.
    """
    current = link_tag.parent
    
    while current and current.name:
        # Check tag name
        if current.name in NAVIGATION_TAGS:
            return True
        
        # Check role attribute
        role = current.get("role", "").lower()
        if role in NAVIGATION_ROLES:
            return True
        
        # Check for navigation-related classes
        if _has_navigation_class(current):
            return True
        
        current = current.parent
    
    return False


def _is_in_content_area(link_tag: Tag) -> bool:
    """
    Determine if a link is within a main content container.
    
    Walks up the DOM tree checking for content elements.
    """
    current = link_tag.parent
    
    while current and current.name:
        # Check tag name
        if current.name in CONTENT_TAGS:
            return True
        
        # Check role attribute
        role = current.get("role", "").lower()
        if role in CONTENT_ROLES:
            return True
        
        # Check for content-related classes
        classes = _get_element_classes(current)
        if classes & {"content", "main", "article", "post", "entry"}:
            return True
        
        current = current.parent
    
    return False


def classify_link(link_tag: Tag) -> Tuple[bool, str]:
    """
    Classify a link as content or navigation.
    
    Returns:
        Tuple of (is_content_link, context_type)
        context_type is one of: "navigation", "content", "unknown"
    """
    # First check if in explicit navigation area
    if _is_in_navigation_area(link_tag):
        return False, "navigation"
    
    # Then check if in content area
    if _is_in_content_area(link_tag):
        return True, "content"
    
    # Default: treat as content link (conservative approach)
    # This ensures we don't miss important links
    return True, "unknown"


def extract_classified_links(soup: BeautifulSoup, base_url: str) -> List[LinkInfo]:
    """
    Extract all links from a page with classification.
    
    Args:
        soup: Parsed HTML document
        base_url: Base URL for resolving relative links
        
    Returns:
        List of LinkInfo objects with classification
    """
    links = []
    
    for tag in soup.find_all("a", href=True):
        href = tag.get("href", "")
        
        # Skip empty, anchor-only, or javascript links
        if not href or href.startswith("#") or href.startswith("javascript:"):
            continue
        
        is_content, context = classify_link(tag)
        anchor_text = tag.get_text(strip=True)[:100] if tag.get_text(strip=True) else None
        
        links.append(LinkInfo(
            url=href,
            is_content_link=is_content,
            context=context,
            anchor_text=anchor_text,
        ))
    
    return links


def filter_content_links(links: List[LinkInfo]) -> List[str]:
    """
    Filter to only content links.
    
    Returns list of URLs that are classified as content links.
    """
    return [link.url for link in links if link.is_content_link]
