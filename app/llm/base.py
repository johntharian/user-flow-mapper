"""
LLM provider abstraction and data models.

Defines the interface for LLM providers (Gemini, OpenAI, etc.) and the
data models used for both input (site data → LLM) and output (LLM → flows).

Input models:
    OutgoingLink → PageContent → PageSummary → LLMInput

Output models:
    FlowUrlResult → FlowStepResult → UserFlowData → FlowAnalysisResult
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any


@dataclass(slots=True)
class OutgoingLink:
    """
    A link from a page with its semantic location in the DOM.

    Attributes:
        target_url: Relative path of the link target.
        link_text: Anchor text (first 50 chars), or None if empty.
        location: Semantic area where the link appears in the page
                  (one of: nav, header, footer, main, hero, sidebar, unknown).
    """
    target_url: str
    link_text: Optional[str] = None
    location: str = "unknown"


@dataclass(slots=True)
class PageContent:
    """
    Structured content extracted from a page's HTML.

    Each field is truncated/limited by the content extractor to keep
    the LLM input within token budgets.
    """
    headings: List[str] = field(default_factory=list)         # H1/H2 tags, max 10
    forms: List[str] = field(default_factory=list)             # Input names / labels
    buttons: List[str] = field(default_factory=list)           # Button / submit text
    meta_description: Optional[str] = None                     # <meta name="description">


@dataclass(slots=True)
class PageSummary:
    """
    Comprehensive page data prepared for LLM analysis.

    The to_dict() method applies additional truncation (max 5 headings,
    15 links, etc.) to keep serialized size manageable.
    """
    url: str
    title: Optional[str] = None
    content: Optional[PageContent] = None
    outgoing_links: List[OutgoingLink] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """
        Serialize to dict for JSON prompt construction.

        Applies truncation limits to keep the LLM prompt within
        token budgets (5 headings, 10 forms, 5 buttons, 15 links).
        """
        result = {"url": self.url}
        if self.title:
            result["title"] = self.title
        if self.content:
            result["content"] = {
                "headings": self.content.headings[:5],
                "forms": self.content.forms[:10],
                "buttons": self.content.buttons[:5],
            }
            if self.content.meta_description:
                result["content"]["meta_description"] = self.content.meta_description
        if self.outgoing_links:
            result["outgoing_links"] = [
                {
                    "target_url": link.target_url,
                    "link_text": link.link_text,
                    "location": link.location,
                }
                for link in self.outgoing_links[:15]
            ]
        return result


@dataclass(slots=True)
class SiteContext:
    """
    High-level metadata about the crawled site, included in the
    LLM prompt so it understands the scope of the data.
    """
    domain: str                                               # e.g. "foreai.co"
    start_url: str                                            # Path of the crawl entry point
    total_pages: int                                          # Pages successfully crawled
    global_navigation: List[str] = field(default_factory=list) # Paths appearing on 60%+ pages


@dataclass(slots=True)
class LLMInput:
    """
    Complete input payload for LLM analysis.

    Bundles site context with per-page summaries. The to_json()
    method produces the JSON string that is interpolated into the
    prompt template.
    """
    site_context: SiteContext
    pages: List[PageSummary]

    def to_json(self) -> str:
        """Serialize to indented JSON for the LLM prompt."""
        return json.dumps({
            "site_context": {
                "domain": self.site_context.domain,
                "start_url": self.site_context.start_url,
                "total_pages": self.site_context.total_pages,
            },
            "pages": [p.to_dict() for p in self.pages],
            "global_navigation": self.site_context.global_navigation,
        }, indent=2)


# ============================================================================
# LLM Output Models
#
# These dataclasses mirror the JSON structure the LLM returns.
# Parsed from raw JSON in the provider implementation (e.g., GeminiProvider).
# ============================================================================

@dataclass(slots=True)
class FlowUrlResult:
    """A single URL reference within a flow step, as returned by the LLM."""
    url: str
    title: Optional[str] = None


@dataclass(slots=True)
class FlowStepResult:
    """A single step in a user flow, grouping URLs under a user intent."""
    step: int                                           # 1-indexed step number
    intent: str                                         # Human-readable action label
    urls: List[FlowUrlResult] = field(default_factory=list)


@dataclass(slots=True)
class UserFlowData:
    """A complete user flow: a named sequence of steps."""
    flow_id: str                                        # Slug identifier, e.g. "product_evaluation"
    flow_name: str                                      # Human-readable name
    steps: List[FlowStepResult] = field(default_factory=list)


@dataclass(slots=True)
class FlowAnalysisResult:
    """Top-level LLM output containing all identified user flows."""
    user_flows: List[UserFlowData]


class LLMProvider(ABC):
    """
    Abstract base class for LLM providers.

    Subclasses must implement analyze_site(), which takes the full
    site data and returns structured user flows. The provider handles
    prompt formatting, API calls, and response parsing internally.

    Current implementations:
        - GeminiProvider (app.llm.gemini)
    """

    @abstractmethod
    async def analyze_site(self, llm_input: LLMInput) -> FlowAnalysisResult:
        """
        Analyze site structure and content to identify user flows.

        Args:
            llm_input: Complete site data with pages and context.

        Returns:
            FlowAnalysisResult with identified user flows.
        """
        pass

    def estimate_tokens(self, llm_input: LLMInput) -> int:
        """
        Rough token estimate for the input (~4 chars per token).

        Used for logging and to check against provider token limits
        before making an API call.
        """
        json_str = llm_input.to_json()
        return len(json_str) // 4  # ~4 chars per token
