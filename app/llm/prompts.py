"""
Prompt templates for LLM user flow analysis.

Contains the system prompt (persona + rules) and the site analysis
prompt template. The template uses Python str.format() with double-brace
{{ }} escaping for the JSON example block.
"""

SYSTEM_PROMPT = """You are an expert UX analyst and information architect.

Given the structure and content of a crawled website, identify DISTINCT USER NAVIGATION FLOWS.

IMPORTANT RULES:
- Think in terms of USER GOALS and DECISIONS, not raw URLs or HTML structure.
- Model flows as user journeys: learn → evaluate → try → convert.
- Each step represents a NAVIGATION DECISION the user makes.
- The intent label should describe WHAT THE USER DOES, not the page name.
  Good: "Compare Pricing Plans", "Submit Application"
  Bad: "Pricing Page", "/pricing"
- Group related URLs into the same step when they serve the same intent.
- Be concise and deterministic.
- Return ONLY valid JSON."""

ANALYZE_SITE_PROMPT = """Analyze this website and identify distinct user navigation flows.

## Site Data:
{site_json}

## Instructions:
1. Identify distinct user flows based on page content, navigation decisions, and link structure.
2. Think about what GOALS bring a user to this site and what DECISIONS they make at each step.
3. Each step should describe a navigation decision or what they see on the page (e.g., "Product Listing", "Add to cart", "Login", "Fill form").
4. Group URLs that serve the same user intent into one step.
5. Order steps by the natural progression of a user journey.
6. Include the full URL and page title for each URL in a step.
7. Each step should be based on a distinct user intent and should have at least one URL.

## Response Format (JSON):
{{
  "user_flows": [
    {{
      "flow_id": "product_evaluation",
      "flow_name": "Product Evaluation",
      "steps": [
        {{
          "step": 1,
          "intent": "Home Page",
          "urls": [
            {{ "url": "https://example.com/", "title": "Home" }}
          ]
        }},
        {{
          "step": 2,
          "intent": "Explore Features",
          "urls": [
            {{ "url": "https://example.com/features", "title": "Features" }},
            {{ "url": "https://example.com/integrations", "title": "Integrations" }}
          ]
        }},
        {{
          "step": 3,
          "intent": "Compare Pricing Plans",
          "urls": [
            {{ "url": "https://example.com/pricing", "title": "Pricing" }}
          ]
        }},
        {{
          "step": 4,
          "intent": "Start Free Trial",
          "urls": [
            {{ "url": "https://example.com/signup", "title": "Sign Up" }}
          ]
        }}
      ]
    }}
  ]
}}

Respond with ONLY the JSON, no markdown or explanations."""


def format_site_analysis_prompt(site_json: str) -> str:
    """
    Interpolate the site JSON data into the analysis prompt template.

    Args:
        site_json: JSON string from LLMInput.to_json().

    Returns:
        Complete prompt string ready to send to the LLM.
    """
    return ANALYZE_SITE_PROMPT.format(site_json=site_json)
