"""
Gemini LLM provider implementation.

Uses Google's genai SDK to analyze website structure and identify
user flows. Sends structured site data as a JSON prompt and receives
a JSON response with identified flows, steps, and intents.

Requires GEMINI_API_KEY environment variable or explicit api_key param.
"""

from __future__ import annotations

import json
import os
from typing import Optional

from .base import (
    LLMProvider,
    LLMInput,
    FlowAnalysisResult,
    UserFlowData,
    FlowStepResult,
    FlowUrlResult,
)
from .prompts import SYSTEM_PROMPT, format_site_analysis_prompt
from app.common.logger import get_logger

logger = get_logger(__name__)


class GeminiProvider(LLMProvider):
    """
    Google Gemini LLM provider.

    Uses response_mime_type="application/json" to ensure Gemini returns
    parseable JSON directly, avoiding markdown fences or extra text.
    The client is lazily initialized on first use to avoid import
    errors when google-genai is not installed.
    """

    DEFAULT_MODEL = "gemini-2.5-flash"
    MAX_TOKENS_PER_REQUEST = 100_000

    def __init__(
        self, 
        api_key: Optional[str] = None,
        model: str = DEFAULT_MODEL,
    ):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "GEMINI_API_KEY not found. Set it as an environment variable "
                "or pass it to GeminiProvider(api_key=...)"
            )
        self.model = model
        self._client = None
    
    def _get_client(self):
        """Lazy initialization of Gemini client."""
        if self._client is None:
            try:
                from google import genai
                self._client = genai.Client(api_key=self.api_key)
            except ImportError:
                raise ImportError(
                    "google-genai package not installed. "
                    "Run: pip install google-genai"
                )
        return self._client
    
    async def analyze_site(self, llm_input: LLMInput) -> FlowAnalysisResult:
        """
        Analyze site with Gemini and return structured user flows.

        Pipeline:
        1. Serialize LLMInput → JSON string.
        2. Interpolate JSON into the prompt template.
        3. Call Gemini with system prompt + JSON mime type constraint.
        4. Parse the JSON response into FlowAnalysisResult dataclasses.

        Raises:
            ValueError: If Gemini returns invalid JSON.
            Exception: On API communication errors.
        """
        
        logger.info(f"Analyzing {llm_input.site_context.total_pages} pages with Gemini")
        
        estimated_tokens = self.estimate_tokens(llm_input)
        logger.debug(f"Estimated tokens: {estimated_tokens}")
        
        # Format prompt
        site_json = llm_input.to_json()
        prompt = format_site_analysis_prompt(site_json)
        logger.debug(f"Prompt length: {len(prompt)} chars")
        
        # Call Gemini
        client = self._get_client()
        
        try:
            response = client.models.generate_content(
                model=self.model,
                contents=prompt,
                config={
                    "system_instruction": SYSTEM_PROMPT,
                    "response_mime_type": "application/json",
                },
            )
            response_text = response.text.strip()
            logger.debug(f"Gemini response: {response_text[:500]}...")
            
            # Parse JSON
            data = json.loads(response_text)
            
            user_flows = []
            for flow_data in data.get("user_flows", []):
                steps = []
                for step_data in flow_data.get("steps", []):
                    urls = [
                        FlowUrlResult(
                            url=u.get("url", ""),
                            title=u.get("title"),
                        )
                        for u in step_data.get("urls", [])
                    ]
                    steps.append(FlowStepResult(
                        step=step_data.get("step", 0),
                        intent=step_data.get("intent", "Unknown"),
                        urls=urls,
                    ))
                
                user_flows.append(UserFlowData(
                    flow_id=flow_data.get("flow_id", ""),
                    flow_name=flow_data.get("flow_name", "User Flow"),
                    steps=steps,
                ))
            
            logger.info(f"Gemini returned {len(user_flows)} user flows")
            
            return FlowAnalysisResult(user_flows=user_flows)
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Gemini response as JSON: {e}")
            raise ValueError(f"Invalid JSON from Gemini: {e}")
        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            raise
