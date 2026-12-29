"""Snapshot change detection service (Stretch Goal 2).

Compares an older snapshot and a newer snapshot of the same company while
explicitly distinguishing:
- `newly_discovered`: previously "Not found" / "Not checked", now evidenced
- `pricing_changes`: pricing existed before AND exists now with changed claims
- `new_services`: verified products/services added compared to prior snapshot
- `new_announcements`: newly dated news/announcements
- `removed_or_unavailable`: previously evidenced info that is now unavailable
- `no_meaningful_changes`: True when none of the categories above changed

Never claims a business change without supporting dated source evidence.
"""

from __future__ import annotations

import re
from typing import Any


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _is_present(status: str | None) -> bool:
    return status in {"Found", "Partially found", "Conflicting"}


def _collect_urls(section: dict[str, Any], list_key: str = "claims") -> list[str]:
    urls: list[str] = []
    seen: set[str] = set()
    for item in section.get(list_key) or []:
        if not isinstance(item, dict):
            continue
        for u in item.get("source_urls") or []:
            if isinstance(u, str) and u not in seen:
                seen.add(u)
                urls.append(u)
    return urls


def detect_snapshot_changes(
    old_report: dict[str, Any],
    new_report: dict[str, Any],
    *,
    old_snapshot_id: str | None = None,
    new_snapshot_id: str | None = None,
    old_created_at: str | None = None,
    new_created_at: str | None = None,
) -> dict[str, Any]:
    """Compare two snapshots of the same company and return a structured change report."""
    newly_discovered: list[dict[str, Any]] = []
    pricing_changes: list[dict[str, Any]] = []
    new_services: list[dict[str, Any]] = []
    new_announcements: list[dict[str, Any]] = []
    removed_or_unavailable: list[dict[str, Any]] = []

    # 1. Section-level discovery & removal checks
    section_defs = [
        ("company_overview", "Company Overview", "claims"),
        ("target_audience", "Target Audience", "claims"),
        ("products_services", "Products & Services", "items"),
        ("pricing", "Public Pricing", "claims"),
    ]
    for key, label, list_key in section_defs:
        old_sec = old_report.get(key) or {}
        new_sec = new_report.get(key) or {}
        old_present = _is_present(old_sec.get("status"))
        new_present = _is_present(new_sec.get("status"))

        if not old_present and new_present:
            newly_discovered.append(
                {
                    "section": label,
                    "detail": str(new_sec.get("summary") or f"{label} is now documented."),
                    "source_urls": _collect_urls(new_sec, list_key),
                    "note": "Discovered for the first time (may not indicate a new business change).",
                }
            )
        elif old_present and not new_present:
            removed_or_unavailable.append(
                {
                    "section": label,
                    "previous_summary": str(old_sec.get("summary") or ""),
                    "source_urls": _collect_urls(old_sec, list_key),
                }
            )

    # 2. Actual public pricing changes (ONLY when both snapshots have pricing evidence)
    old_pricing = old_report.get("pricing") or {}
    new_pricing = new_report.get("pricing") or {}
    if _is_present(old_pricing.get("status")) and _is_present(new_pricing.get("status")):
        old_summary = _norm(str(old_pricing.get("summary") or ""))
        new_summary = _norm(str(new_pricing.get("summary") or ""))
        old_claims = {_norm(str(c.get("statement") or "")) for c in old_pricing.get("claims") or [] if isinstance(c, dict)}
        new_claims = {_norm(str(c.get("statement") or "")) for c in new_pricing.get("claims") or [] if isinstance(c, dict)}
        if old_summary != new_summary and old_claims != new_claims:
            old_urls = _collect_urls(old_pricing, "claims")
            new_urls = _collect_urls(new_pricing, "claims")
            # Only record if dated evidence exists from the newer snapshot
            if new_urls and new_created_at:
                pricing_changes.append(
                    {
                        "previous": str(old_pricing.get("summary") or ""),
                        "current": str(new_pricing.get("summary") or ""),
                        "previous_date": old_created_at,
                        "current_date": new_created_at,
                        "previous_source_urls": old_urls,
                        "current_source_urls": new_urls,
                    }
                )

    # 3. New products / services (when services were already present previously)
    old_ps = old_report.get("products_services") or {}
    new_ps = new_report.get("products_services") or {}
    if _is_present(old_ps.get("status")) and _is_present(new_ps.get("status")):
        old_names = {_norm(str(i.get("name") or "")) for i in old_ps.get("items") or [] if isinstance(i, dict)}
        for item in new_ps.get("items") or []:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            if name and _norm(name) not in old_names and item.get("source_urls"):
                new_services.append(
                    {
                        "name": name,
                        "description": str(item.get("description") or "").strip(),
                        "source_urls": list(item.get("source_urls") or []),
                        "detected_at": new_created_at,
                    }
                )

    # 4. New dated announcements / news
    old_news_titles = {
        _norm(str(i.get("title") or ""))
        for i in (old_report.get("recent_news") or {}).get("items") or []
        if isinstance(i, dict)
    }
    for item in (new_report.get("recent_news") or {}).get("items") or []:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        if title and _norm(title) not in old_news_titles and item.get("source_urls"):
            new_announcements.append(
                {
                    "title": title,
                    "date": item.get("date"),
                    "summary": str(item.get("summary") or "").strip(),
                    "source_urls": list(item.get("source_urls") or []),
                }
            )

    no_meaningful_changes = not any(
        [newly_discovered, pricing_changes, new_services, new_announcements, removed_or_unavailable]
    )

    return {
        "old_snapshot_id": old_snapshot_id,
        "new_snapshot_id": new_snapshot_id,
        "old_created_at": old_created_at,
        "new_created_at": new_created_at,
        "no_meaningful_changes": no_meaningful_changes,
        "newly_discovered": newly_discovered,
        "pricing_changes": pricing_changes,
        "new_services": new_services,
        "new_announcements": new_announcements,
        "removed_or_unavailable": removed_or_unavailable,
    }
