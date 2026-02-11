# SmartFlow Extractor


SmartFlow Extractor crawls a website, extracts structured page content, and uses an LLM to identify meaningful user journeys — like "Product Evaluation", "Sign Up Flow", or "Support Request" — complete with intent labels and grouped URLs.

---

## Why LLM?

The first version of this project used a **pure graph-based approach**: crawl the site, build an adjacency graph from URL links, and extract paths using BFS/DFS traversal. The idea was that link structure alone would reveal user navigation flows.

**It didn't work well.** The graph approach had fundamental limitations:

- **No understanding of intent.** A link from `/products` to `/contact` appeared the same as a link from `/products` to `/checkout` — the graph couldn't distinguish a "Purchase Flow" from a "Support Flow".
- **Navigation noise.** Global nav links (header, footer) created edges between nearly every pair of pages, drowning out meaningful paths in a sea of connections.
- **No semantic grouping.** The graph produced raw URL sequences, not user journeys. There was no way to label steps with what the user was *doing* ("Compare Pricing", "Submit Application") — only where they *went*.

The solution was to keep the crawler (it's good at collecting pages) but replace graph traversal with **LLM-based analysis**. The LLM receives structured page summaries — headings, forms, buttons, link context — and reasons about user intent. It groups URLs by what they accomplish, not just how they connect. This produces flows that actually match how users think about navigating a site.

The legacy graph pipeline has been fully removed. The codebase now uses a single LLM-based pipeline.

---

## How It Works

The system operates as a three-stage pipeline triggered by a single API call:

```
POST /crawl  →  Crawl  →  Extract  →  Analyze (LLM)  →  GET /crawl/{id}/result
```

<video src="docs/assets/demo.mp4" controls="controls" style="max-width: 100%;">
</video>

1. **Crawl** — BFS traversal of the target site, collecting HTML snapshots and link relationships.
2. **Extract** — Parse raw HTML into structured page summaries (headings, forms, buttons, links with semantic locations).
3. **Analyze** — Send structured data to an LLM, which identifies user flows as sequences of intent-driven steps.

The entire pipeline runs asynchronously via FastAPI `BackgroundTasks`. The client receives a job ID immediately and polls for results.

---

## Architecture

The application is organized into three layers, each with a clear responsibility:

**1. API Layer** (`app/api/`) — Exposes three REST endpoints (`POST /crawl`, `GET /crawl/{id}`, `GET /crawl/{id}/result`). When a crawl request comes in, the API creates a job, schedules the heavy work as a background task, and returns a job ID immediately. The client then polls for status and retrieves results once complete.

**2. Job Service Layer** (`app/jobs/`) — Acts as the orchestrator. It owns the job lifecycle (PENDING → RUNNING → COMPLETED/FAILED) and coordinates the three processing stages in sequence: crawl the site, analyze the content with an LLM, and store the structured result for retrieval.

**3. Processing Modules** — The actual work is split across three independent modules that the job service calls in order:
   - **Crawler** (`app/crawler/`) — A BFS-based web crawler that collects HTML snapshots and link relationships from the target site. It classifies links as navigation vs. content using DOM heuristics.
   - **Content Extractor** (`app/core/content_extractor.py`) — Parses raw HTML into structured `PageSummary` objects containing headings, forms, buttons, and outgoing links with their semantic DOM location (nav, header, footer, main, etc.).
   - **LLM Pipeline** (`app/core/llm_pipeline.py` + `app/llm/`) — Packages page summaries into a JSON prompt, identifies global navigation links (paths appearing on ≥60% of pages), and sends everything to an LLM. The LLM returns structured user flows which are transformed into API response schemas.


---

## Designed for Extensibility

Several core components use **abstract base classes** so the implementation can be swapped without touching business logic:

**LLM Provider** (`app/llm/base.py`) — The `LLMProvider` ABC defines a single `analyze_site()` method. Currently only `GeminiProvider` is implemented, but adding OpenAI, Anthropic, or a local model is as simple as subclassing `LLMProvider` and implementing that one method. The rest of the pipeline (prompt construction, result parsing, API response) stays unchanged.

**Logger** (`app/common/logger.py`) — The `LoggerBackend` ABC abstracts away where logs go. The default `FileLogger` writes to console + file using Python's stdlib, but you can swap it for a cloud logger by implementing the same interface and calling `configure_logging(backend_class=YourBackend)` at startup. All modules use `get_logger(__name__)` — they never know or care which backend is active.

**Job Repository** (`app/jobs/repository.py`) — The `JobRepository` ABC decouples job persistence from the service layer. The included `InMemoryJobRepository` works for single-process development, but production deployments can plug in a Redis or database implementation without changing `CrawlJobService` or any API code.

**Authentication** (`app/crawler/auth.py`) — The `AuthProvider` ABC with a single `apply()` method makes it trivial to add new auth strategies (OAuth2, API key rotation, cookie-based auth) without modifying the crawler.

This pattern — **abstract interface + concrete implementation + dependency injection** — keeps each layer independently testable and swappable.

---

## Module Breakdown

### `app/api/` — API Layer

| File | Purpose        |
|------|----------------|
| `routers/crawl.py`    | Three endpoints: create job, poll status, get result |
| `schemas/crawl.py`    | Request/response models (URL, depth, auth config) |
| `schemas/flow.py`     | Response models for user flow results |
| `dependencies.py`     | Singleton `CrawlJobService` via FastAPI `Depends()` |

### `app/crawler/` — Web Crawler

| File | Purpose        |
|------|----------------|
| `crawl_service.py`    | BFS crawler engine with `PageSnapshot` collection |
| `link_classifier.py`  | DOM-based heuristic to classify links as navigation vs content |
| `auth.py`             | Pluggable auth providers (None, Basic, Bearer, Header) |

**Design decisions:**
- Uses synchronous `requests` (not async) for simplicity and debuggability.
- All internal links are followed during crawling; navigation filtering happens downstream.
- Link classification walks the DOM tree checking semantic tags (`<nav>`, `<header>`, `<footer>`), CSS classes, and ARIA roles.

### `app/core/` — Analysis Pipeline

| File | Purpose          |
|------|------------------|
| `llm_pipeline.py`       | Orchestrates: extract summaries → detect global nav → call LLM |
| `content_extractor.py`  | HTML → `PageSummary` (headings, forms, buttons, links + location) |
| `transformers.py`       | Converts LLM output → API response schemas |

**Key design — Global Navigation Detection:**
A link path appearing on ≥60% of crawled pages (minimum 5 pages) is flagged as global navigation (e.g., `/about`, `/contact`). This list is:
1. Sent to the LLM as context so it can ignore repetitive nav links.
2. Used by the transformer to tag `is_global_nav` on URLs in the API response.

**Key design — Content Extraction Limits:**
To stay within LLM token budgets, each page summary is truncated:
- Max 10 headings (H1/H2)
- Max 15 outgoing links
- Max 10 form fields
- Max 5 buttons
- Meta descriptions capped at 200 chars

### `app/llm/` — LLM Integration

| File | Purpose   |
|------|-----------|
| `base.py`      | Abstract `LLMProvider` interface + all input/output dataclasses |
| `gemini.py`    | Google Gemini implementation with JSON-mode response |
| `prompts.py`   | System prompt (UX analyst persona) + analysis prompt template |

**Design decisions:**
- Uses `response_mime_type="application/json"` to force Gemini to return parseable JSON directly.
- Output parsing uses `.get()` with defaults throughout for robustness against LLM output variations.
- The provider is an abstract class, making it easy to add OpenAI or other providers.

### `app/jobs/` — Job Lifecycle

| File | Purpose   |
|------|-----------|
| `jobs.py`        | `Job` dataclass with state transitions (PENDING → RUNNING → COMPLETED/FAILED) |
| `status.py`      | `JobStatus` enum |
| `repository.py`  | Abstract `JobRepository` + thread-safe `InMemoryJobRepository` |
| `job_service.py` | Coordinates crawl → analysis → storage |

**Design decisions:**
- Repository pattern decouples storage from business logic. Swap `InMemoryJobRepository` for Redis/DB without changing the service.
- Thread-safe via `threading.Lock` since `BackgroundTasks` runs in a thread pool while the API handles requests on the main event loop.
- Job state machine enforces valid transitions via `mark_running()`, `mark_completed()`, `mark_failed()`.

---

## API Reference

### Start a Crawl

```bash
POST /crawl
```

```json
{
  "start_url": "https://foreai.co",
  "max_depth": 5,
  "page_limit": 10,
  "auth": {
    "type": "bearer",
    "token": "your-token"
  }
}
```

**Auth types:** `none`, `basic` (username/password), `bearer` (token), `header` (custom key/value).

**Response:**
```json
{
  "job_id": "uuid-string",
  "status": "running"
}
```

### Poll Status

```bash
GET /crawl/{job_id}
```

**Response:**
```json
{
  "job_id": "uuid-string",
  "status": "completed"
}
```

### Get Results

```bash
GET /crawl/{job_id}/result
```

**Response:**
```json
{
  "metadata": {
    "crawl_url": "https://foreai.co/",
    "crawl_date": "2026-02-10T22:28:33.165130",
    "total_pages_crawled": 10
  },
  "user_flows": [
    {
      "flow_id": "product_solution_exploration",
      "flow_name": "Product & Solution Exploration",
      "steps": [
        {
          "step": 1,
          "intent": "Discover Autonomous QA Solutions",
          "urls": [
            {
              "url": "foreai.co/",
              "title": "fore ai | Your Autonomous QA Agent",
              "is_global_nav": false
            }
          ]
        },
        {
          "step": 2,
          "intent": "Investigate Core Product Offerings",
          "urls": [
            {
              "url": "foreai.co/products/web",
              "title": "Web Product Details",
              "is_global_nav": false
            },
            {
              "url": "foreai.co/products/mobile",
              "title": "Mobile Product Details",
              "is_global_nav": false
            },
            {
              "url": "foreai.co/products/test-management",
              "title": "Test Management Product Details",
              "is_global_nav": false
            },
            {
              "url": "foreai.co/products/integrations",
              "title": "Integrations Product Details",
              "is_global_nav": false
            }
          ]
        },
        {
          "step": 3,
          "intent": "Evaluate Industry-Specific Benefits",
          "urls": [
            {
              "url": "foreai.co/customers/finance",
              "title": "Finance — fore ai",
              "is_global_nav": false
            },
            {
              "url": "foreai.co/customers/insurance",
              "title": "Insurance — fore ai",
              "is_global_nav": false
            },
            {
              "url": "foreai.co/customers/travel",
              "title": "Travel — fore ai",
              "is_global_nav": false
            },
            {
              "url": "foreai.co/customers/media",
              "title": "Media — fore ai",
              "is_global_nav": false
            },
            {
              "url": "foreai.co/customers/retail",
              "title": "Retail — fore ai",
              "is_global_nav": false
            },
            {
              "url": "foreai.co/customers/technology",
              "title": "Technology — fore ai",
              "is_global_nav": false
            },
            {
              "url": "foreai.co/customers/saas",
              "title": "SaaS & B2B Apps — fore ai",
              "is_global_nav": false
            }
          ]
        },
        {
          "step": 4,
          "intent": "Initiate Contact for Sales or Inquiry",
          "urls": [
            {
              "url": "foreai.co/about",
              "title": "About Us",
              "is_global_nav": false
            }
          ]
        }
      ]
    },
    {
      "flow_id": "career_opportunity_search",
      "flow_name": "Career Opportunity Search",
      "steps": [
        {
          "step": 1,
          "intent": "Explore Career Opportunities",
          "urls": [
            {
              "url": "foreai.co/careers",
              "title": "Careers",
              "is_global_nav": false
            }
          ]
        },
        {
          "step": 2,
          "intent": "Review Specific Job Postings",
          "urls": [
            {
              "url": "foreai.co/careers/customer-success-manager",
              "title": "Customer Success Manager Job",
              "is_global_nav": false
            },
            {
              "url": "foreai.co/careers/full-stack-engineer",
              "title": "Software Engineer Job",
              "is_global_nav": false
            }
          ]
        }
      ]
    },
    {
      "flow_id": "general_company_information",
      "flow_name": "General Company Information",
      "steps": [
        {
          "step": 1,
          "intent": "Learn About the Company's Vision",
          "urls": [
            {
              "url": "foreai.co/about",
              "title": "About Us",
              "is_global_nav": false
            }
          ]
        }
      ]
    }
  ]
}
```

---

## Project Structure

```
SmartFlowExtractor/
├── app/
│   ├── main.py                  # FastAPI app entry point
│   ├── api/
│   │   ├── routers/crawl.py     # API endpoints
│   │   ├── schemas/crawl.py     # Request/response models
│   │   ├── schemas/flow.py      # Flow result models
│   │   └── dependencies.py      # DI configuration
│   ├── core/
│   │   ├── llm_pipeline.py      # LLM analysis orchestration
│   │   ├── content_extractor.py # HTML → structured summaries
│   │   └── transformers.py      # LLM output → API response
│   ├── crawler/
│   │   ├── crawl_service.py     # BFS crawler engine
│   │   ├── link_classifier.py   # Navigation vs content classification
│   │   └── auth.py              # Authentication providers
│   ├── llm/
│   │   ├── base.py              # Provider interface + data models
│   │   ├── gemini.py            # Google Gemini implementation
│   │   └── prompts.py           # Prompt templates
│   ├── jobs/
│   │   ├── jobs.py              # Job domain model
│   │   ├── status.py            # JobStatus enum
│   │   ├── repository.py        # Storage abstraction
│   │   └── job_service.py       # Job lifecycle orchestration
│   └── common/
│       └── logger.py            # Centralized logging
├── tests/
│   ├── api/                     # API endpoint tests
│   ├── core/                    # Pipeline + transformer tests
│   ├── crawler/                 # Crawler + link classifier tests
│   └── llm/                     # Gemini provider tests
├── requirements.txt
└── .env                         # GEMINI_API_KEY
```

---

## Setup

```bash
# Clone and install
git clone https://github.com/johntharian/user-flow-mapper.git
cd user-flow-mapper
# Set up virtual env
python -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

# Set your Gemini API key
replace GEMINI_API_KEY=your-key-here in .env file

# Run the server
uvicorn app.main:app --reload

# Run tests
pytest tests/
```

## Requirements

- Python 3.11+
- Google Gemini API key (`GEMINI_API_KEY`)
- Dependencies: FastAPI, Uvicorn, Pydantic, Requests, BeautifulSoup4, google-genai

---

## Future Improvements

1. Async crawling with `aiohttp` or `httpx`
2. Respect `robots.txt` and add rate limiting
3. JavaScript rendering (Playwright/Selenium)
4. Multi-provider support (OpenAI, Anthropic)
5. Streaming responses
6. Prompt caching / token optimization
7. Redis or PostgreSQL job repository
8. Pagination for large result sets
10. Flow visualization endpoint
