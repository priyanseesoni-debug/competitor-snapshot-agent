"""Tavily free-tier web search service.

Uses direct HTTPS calls via `requests` so behavior, timeouts, credit usage,
and error handling remain transparent and beginner-friendly.
- Defaults to `search_depth="basic"` (1 credit/search on Tavily's 1,000/mo free tier).
- Normalizes queries so the agent loop can prevent duplicate identical searches.
- Never logs or leaks TAVILY_API_KEY.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlparse

import requests

from app.core.config import settings
from app.services.fetch import detect_prompt_injection

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
MAX_SNIPPET_CHARS = 800
DEFAULT_TIMEOUT_SECONDS = 15

# Matches regional URL prefixes like /en-br/, /en-dk/, /gb/, /hr/, /us/
LOCALE_PREFIX_RE = re.compile(r"^/(?:[a-z]{2}(?:-[a-z]{2})?)(?=/|$)", re.IGNORECASE)
MARKDOWN_HEADER_RE = re.compile(r"(?:^|\s)#{1,6}\s+")


def _clean_snippet(raw: str) -> str:
    """Strip noisy markdown headings and collapse whitespace in search snippets."""
    text = MARKDOWN_HEADER_RE.sub(" ", raw.replace("\r", " ").replace("\n", " "))
    return re.sub(r"\s+", " ", text).strip()


def _canonical_url_key(url: str) -> str:
    """Collapse localized duplicates like stripe.com/en-br/pricing & stripe.com/gb/pricing."""
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = parsed.path.rstrip("/") or "/"
    path = LOCALE_PREFIX_RE.sub("", path, count=1) or "/"
    return f"{host}{path}".lower()


@dataclass
class SearchHit:
    title: str
    url: str
    content: str
    score: float | None = None
    published_date: str | None = None
    injection_signals: list[str] = field(default_factory=list)


@dataclass
class SearchResponse:
    query: str
    normalized_query: str
    results: list[SearchHit] = field(default_factory=list)
    error: str | None = None
    status_code: int | None = None
    credits_used: int = 0

    @property
    def ok(self) -> bool:
        return self.error is None


def normalize_query(query: str) -> str:
    """Normalize search queries to detect and block duplicate searches."""
    return re.sub(r"\s+", " ", query.strip().lower())


def search_web(
    query: str,
    *,
    max_results: int = 5,
    search_depth: str = "basic",
    topic: str = "general",
    include_domains: list[str] | None = None,
    exclude_domains: list[str] | None = None,
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
) -> SearchResponse:
    """Execute a web search via Tavily's REST API."""
    cleaned_query = query.strip()
    norm_query = normalize_query(cleaned_query)

    if not cleaned_query:
        return SearchResponse(
            query=query,
            normalized_query=norm_query,
            error="Search query cannot be empty.",
        )

    api_key = settings.tavily_api_key.strip()
    if not api_key:
        return SearchResponse(
            query=cleaned_query,
            normalized_query=norm_query,
            error="TAVILY_API_KEY is not configured in backend/.env.",
        )

    # Keep result count and depth conservative to protect the free-tier monthly allowance
    safe_depth = "advanced" if search_depth == "advanced" else "basic"
    safe_topic = "news" if topic == "news" else "general"
    safe_max_results = max(1, min(max_results, 8))
    credit_cost = 2 if safe_depth == "advanced" else 1

    payload: dict[str, object] = {
        "api_key": api_key,
        "query": cleaned_query,
        "search_depth": safe_depth,
        "topic": safe_topic,
        "max_results": safe_max_results,
        "include_answer": False,
        "include_raw_content": False,
    }
    if include_domains:
        payload["include_domains"] = include_domains
    if exclude_domains:
        payload["exclude_domains"] = exclude_domains

    try:
        response = requests.post(
            TAVILY_SEARCH_URL,
            json=payload,
            timeout=timeout_seconds,
        )
    except requests.Timeout:
        return SearchResponse(
            query=cleaned_query,
            normalized_query=norm_query,
            error="Tavily search request timed out.",
        )
    except requests.RequestException as exc:
        return SearchResponse(
            query=cleaned_query,
            normalized_query=norm_query,
            error=f"Network error contacting Tavily ({type(exc).__name__}).",
        )

    if response.status_code in {401, 403}:
        return SearchResponse(
            query=cleaned_query,
            normalized_query=norm_query,
            status_code=response.status_code,
            error="Tavily API authentication failed. Check TAVILY_API_KEY in backend/.env.",
        )
    if response.status_code == 429:
        return SearchResponse(
            query=cleaned_query,
            normalized_query=norm_query,
            status_code=429,
            error="Tavily rate limit or free-tier monthly quota reached (HTTP 429).",
        )
    if response.status_code >= 400:
        return SearchResponse(
            query=cleaned_query,
            normalized_query=norm_query,
            status_code=response.status_code,
            error=f"Tavily search failed with HTTP {response.status_code}.",
        )

    try:
        data = response.json()
    except ValueError:
        return SearchResponse(
            query=cleaned_query,
            normalized_query=norm_query,
            status_code=response.status_code,
            error="Tavily returned an invalid JSON response.",
        )

    hits: list[SearchHit] = []
    seen_canonical: set[str] = set()
    for item in data.get("results", []):
        raw_url = str(item.get("url") or "").strip()
        if raw_url:
            canon = _canonical_url_key(raw_url)
            if canon in seen_canonical:
                continue
            seen_canonical.add(canon)
        raw_content = _clean_snippet(str(item.get("content") or ""))
        if len(raw_content) > MAX_SNIPPET_CHARS:
            raw_content = raw_content[:MAX_SNIPPET_CHARS].rstrip() + "..."
        signals = detect_prompt_injection(raw_content)
        score_val = item.get("score")
        hits.append(
            SearchHit(
                title=str(item.get("title") or "").strip(),
                url=raw_url,
                content=raw_content,
                score=float(score_val) if isinstance(score_val, (int, float)) else None,
                published_date=item.get("published_date") or None,
                injection_signals=signals,
            )
        )

    return SearchResponse(
        query=cleaned_query,
        normalized_query=norm_query,
        results=hits,
        status_code=response.status_code,
        credits_used=credit_cost,
    )
