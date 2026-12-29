"""Side-by-side competitor comparison service (Stretch Goal 1).

Reuses the existing research agent (`run_research_agent`) and snapshot
synthesizer (`synthesize_snapshot`) — never creates separate agents.
If only 1 or 2 credible competitors are available, compares those instead
of inventing a third.
"""

from __future__ import annotations

from typing import Any


def get_suggested_competitors(report_data: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract up to 3 suggested competitors from a primary snapshot report."""
    comp_section = report_data.get("competitors") or {}
    items = comp_section.get("items") or []
    suggestions: list[dict[str, Any]] = []
    for item in items[:3]:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        suggestions.append(
            {
                "name": str(item["name"]).strip(),
                "website": item.get("website") or None,
                "reason": str(item.get("reason") or "").strip(),
                "source_urls": list(item.get("source_urls") or []),
            }
        )
    return suggestions


def _extract_cell_sources(section: dict[str, Any], list_key: str | None = None) -> list[str]:
    urls: list[str] = []
    seen: set[str] = set()
    items = section.get(list_key) if list_key else section.get("claims")
    for item in items or []:
        if not isinstance(item, dict):
            continue
        for u in item.get("source_urls") or []:
            if isinstance(u, str) and u not in seen:
                seen.add(u)
                urls.append(u)
    return urls


def _summarize_services(report: dict[str, Any]) -> tuple[str, list[str]]:
    section = report.get("products_services") or {}
    items = section.get("items") or []
    if items:
        names = [str(i.get("name") or "").strip() for i in items[:4] if isinstance(i, dict) and i.get("name")]
        text = "; ".join(names) if names else str(section.get("summary") or "Not found.")
    else:
        text = str(section.get("summary") or "No public service details found.")
    return text, _extract_cell_sources(section, "items")


def _summarize_strengths(report: dict[str, Any]) -> tuple[str, list[str]]:
    """Derive concise strengths strictly from verified overview & product claims."""
    ov = report.get("company_overview") or {}
    claims = ov.get("claims") or []
    if claims:
        first = str(claims[0].get("statement") or "").strip()
        urls = list(claims[0].get("source_urls") or [])
        return first or str(ov.get("summary") or "Insufficient data."), urls
    ps = report.get("products_services") or {}
    ps_items = ps.get("items") or []
    if ps_items:
        item = ps_items[0]
        text = f"{item.get('name', '')}: {item.get('description', '')}".strip(": ")
        return text or "Insufficient data.", list(item.get("source_urls") or [])
    return "Insufficient public evidence to summarize strengths.", []


def _summarize_news(report: dict[str, Any]) -> tuple[str, list[str]]:
    section = report.get("recent_news") or {}
    items = section.get("items") or []
    if items:
        latest = items[0]
        date_prefix = f"[{latest['date']}] " if latest.get("date") else ""
        text = f"{date_prefix}{latest.get('title', '')}".strip()
        return text or "Recent announcement found.", list(latest.get("source_urls") or [])
    return str(section.get("summary") or "No recent public announcements found."), []


def build_comparison_table(
    primary: dict[str, Any],
    competitors: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build a consistent side-by-side comparison table across up to 4 companies.

    Each entry in `primary` / `competitors` is:
        {"name": str, "website": str|None, "run_id": str, "snapshot_id": str, "report_data": dict}
    """
    entries = [primary] + competitors[:3]
    columns = [
        {
            "name": e["name"],
            "website": e.get("website"),
            "run_id": e["run_id"],
            "snapshot_id": e["snapshot_id"],
            "is_primary": idx == 0,
        }
        for idx, e in enumerate(entries)
    ]

    def _build_row(key: str, label: str, extractor) -> dict[str, Any]:
        cells = []
        for e in entries:
            report = e["report_data"]
            text, urls = extractor(report)
            cells.append({"text": text, "source_urls": urls})
        return {"key": key, "label": label, "cells": cells}

    rows = [
        _build_row(
            "company_overview",
            "Company Overview",
            lambda r: (
                str((r.get("company_overview") or {}).get("summary") or "Not found."),
                _extract_cell_sources(r.get("company_overview") or {}),
            ),
        ),
        _build_row("services", "Services & Offer", _summarize_services),
        _build_row(
            "pricing",
            "Public Pricing",
            lambda r: (
                str((r.get("pricing") or {}).get("summary") or "No public pricing information found."),
                _extract_cell_sources(r.get("pricing") or {}),
            ),
        ),
        _build_row(
            "target_audience",
            "Target Audience",
            lambda r: (
                str((r.get("target_audience") or {}).get("summary") or "Not found."),
                _extract_cell_sources(r.get("target_audience") or {}),
            ),
        ),
        _build_row("key_strengths", "Key Strengths", _summarize_strengths),
        _build_row("recent_news", "Recent News", _summarize_news),
    ]

    return {
        "primary_company": primary["name"],
        "competitors_compared": len(competitors[:3]),
        "columns": columns,
        "rows": rows,
        "note": (
            f"Comparing {primary['name']} against {len(competitors[:3])} verified competitor(s)."
            if len(competitors[:3]) < 3
            else f"Comparing {primary['name']} against 3 competitors."
        ),
    }
