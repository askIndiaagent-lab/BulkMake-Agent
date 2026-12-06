"""Keyless trend research.

Content signals come from public RSS search feeds (Google News, then Bing News
as a fallback). No API key, no paid service, no scraping of logged-in pages.
When the network or the feed fails the error is returned verbatim so the UI can
show it instead of inventing trends.
"""
from __future__ import annotations

import math
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

USER_AGENT = "Mozilla/5.0 (compatible; AIContentDepartment/1.0; local-only)"
FEEDS = [
    ("Google News", "https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"),
    ("Bing News", "https://www.bing.com/news/search?q={q}&format=RSS&setmkt=en-IN"),
]


def _fetch(url: str, timeout: int = 15) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", errors="replace")


def _parse(xml_text: str, feed_name: str, keyword: str) -> list[dict]:
    root = ET.fromstring(xml_text)
    signals = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        if not title:
            continue
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        source = (item.findtext("source") or feed_name).strip()
        if " - " in title and feed_name == "Google News":
            title, _, suffix = title.rpartition(" - ")
            source = source or suffix
        try:
            published = parsedate_to_datetime(pub).astimezone(timezone.utc).isoformat(timespec="seconds")
        except (TypeError, ValueError):
            published = ""
        signals.append({
            "keyword": keyword,
            "headline": title[:400],
            "url": link[:800],
            "source": source[:120],
            "published_at": published,
            "feed": feed_name,
        })
    return signals


def fetch_signals(keyword: str, limit: int = 25) -> tuple[list[dict], list[str]]:
    """Return signals and any feed errors, never raising on network trouble."""
    keyword = keyword.strip()
    if not keyword:
        return [], ["No keyword given."]
    errors: list[str] = []
    query = urllib.parse.quote(keyword)
    for name, template in FEEDS:
        try:
            xml_text = _fetch(template.format(q=query))
            signals = _parse(xml_text, name, keyword)
            if signals:
                return signals[:limit], errors
            errors.append(f"{name} returned no items for “{keyword}”.")
        except ET.ParseError:
            errors.append(f"{name} returned a feed that could not be parsed.")
        except Exception as exc:  # network, DNS, timeout, HTTP status
            errors.append(f"{name}: {type(exc).__name__}: {exc}")
    return [], errors


def _age_days(published_at: str) -> float:
    if not published_at:
        return 14.0
    try:
        published = datetime.fromisoformat(published_at)
    except ValueError:
        return 14.0
    if published.tzinfo is None:
        published = published.replace(tzinfo=timezone.utc)
    return max(0.0, (datetime.now(timezone.utc) - published).total_seconds() / 86400)


def momentum(keyword: str, signals: list[dict]) -> dict:
    """Transparent momentum score.

    Each signal contributes 2^(-age_days/7): a fresh mention is worth 1.0 and a
    mention a week old is worth 0.5. The sum is bucketed so the label is always
    auditable from the signal list below it.
    """
    if not signals:
        return {
            "keyword": keyword, "score": 0.0, "label": "no-signal",
            "signals": 0, "fresh_7d": 0, "prior_7d": 0, "sources": 0,
            "explanation": "No public signals were found, so no momentum is claimed.",
        }
    weighted = 0.0
    fresh = 0
    prior = 0
    for signal in signals:
        age = _age_days(signal.get("published_at") or "")
        weighted += math.pow(2, -age / 7)
        if age <= 7:
            fresh += 1
        elif age <= 14:
            prior += 1
    sources = len({s.get("source") for s in signals if s.get("source")})
    label = ("hot" if weighted >= 8 else
             "rising" if weighted >= 4 else
             "steady" if weighted >= 1.5 else "cooling")
    return {
        "keyword": keyword,
        "score": round(weighted, 2),
        "label": label,
        "signals": len(signals),
        "fresh_7d": fresh,
        "prior_7d": prior,
        "sources": sources,
        "explanation": (
            f"{len(signals)} public mentions from {sources} source(s); "
            f"{fresh} in the last 7 days, {prior} in the week before. "
            f"Decay-weighted score {weighted:.2f}."
        ),
    }
