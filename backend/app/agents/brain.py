"""Content Brain: runs the four agents in order against one product.

Trend Scout, Competitor Brain, Product Analyst and Creative Director share the
same database and the same local Colibri service. Each step records its own
status, so a failed step is visible in the job result instead of hidden.
A missing local model stops the run; nothing falls back to a paid API.
"""
from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.request
from datetime import datetime

from .. import db
from ..engines import colibri
from . import creative, product_analyst, quality, research

FETCH_TIMEOUT_S = 8
FETCH_MAX_BYTES = 256 * 1024
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
_META_DESC = re.compile(
    r"<meta[^>]+name=[\"']description[\"'][^>]*content=[\"'](.*?)[\"']", re.I | re.S
)


def _clean(value, limit: int) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    return text[:limit]


def _step(name: str, status: str, **details) -> dict:
    return {"agent": name, "status": status, **details}


def _trend_scout(product: dict) -> dict:
    with db.connect() as conn:
        seeds = [r["keyword"] for r in conn.execute("SELECT keyword FROM trend_seeds ORDER BY id")]
    keywords = seeds[:3] or [_clean(product.get("category") or "artificial jewellery", 80)]
    stored = 0
    errors: list[str] = []
    for keyword in keywords:
        signals, keyword_errors = research.fetch_signals(keyword)
        errors.extend(keyword_errors)
        with db.connect() as conn:
            conn.execute("INSERT OR IGNORE INTO trend_seeds (keyword) VALUES (?)", (keyword,))
            for signal in signals:
                cursor = conn.execute(
                    "INSERT OR IGNORE INTO trend_signals "
                    "(keyword, headline, url, source, published_at) VALUES (?, ?, ?, ?, ?)",
                    (keyword, signal["headline"], signal["url"], signal["source"], signal["published_at"]),
                )
                stored += cursor.rowcount
    if stored == 0 and errors:
        return _step("trend_scout", "failed", keywords=keywords, stored=0, errors=errors[:3])
    return _step("trend_scout", "succeeded", keywords=keywords, stored=stored, errors=errors[:3])


def _fetch_page(url: str) -> dict:
    """Read a public page's title and meta description. Only http(s) URLs, bounded in time and size."""
    if not re.match(r"^https?://", url):
        raise ValueError("Only http and https URLs can be read.")
    request = urllib.request.Request(url, headers={"User-Agent": "ContentDepartment/0.2 (+local)"})
    with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT_S) as response:
        raw = response.read(FETCH_MAX_BYTES)
        charset = response.headers.get_content_charset() or "utf-8"
    text = raw.decode(charset, errors="replace")
    title = _TITLE.search(text)
    desc = _META_DESC.search(text)
    return {
        "title": _clean(html.unescape(title.group(1)) if title else "", 200),
        "description": _clean(html.unescape(desc.group(1)) if desc else "", 400),
    }


def _competitor_brain() -> dict:
    with db.connect() as conn:
        competitors = [dict(r) for r in conn.execute(
            "SELECT id, name, url FROM competitors WHERE url IS NOT NULL AND url != '' ORDER BY id")]
    if not competitors:
        return _step("competitor_brain", "skipped", reason="No competitor URLs are stored yet.")
    read, errors = 0, []
    for competitor in competitors:
        try:
            page = _fetch_page(competitor["url"])
        except (ValueError, urllib.error.URLError, OSError) as exc:
            errors.append(f"{competitor['name']}: {exc}"[:200])
            continue
        note = " | ".join(part for part in (page["title"], page["description"]) if part)
        with db.connect() as conn:
            conn.execute(
                "INSERT INTO competitor_observations (competitor_id, observed_on, keywords, notes) "
                "VALUES (?, ?, ?, ?)",
                (competitor["id"], datetime.now().date().isoformat(), "", _clean(note, 1000)),
            )
        read += 1
    status = "succeeded" if read else "failed"
    return _step("competitor_brain", status, pages_read=read, checked=len(competitors), errors=errors[:3],
                 note="Reference-video intake is not implemented; only stored competitor URLs are read.")


def _product_analyst(product: dict, brand: dict, image_id: int | None) -> tuple[dict, dict]:
    with db.connect() as conn:
        if image_id is None:
            row = conn.execute(
                "SELECT id FROM product_images WHERE product_id = ? ORDER BY id LIMIT 1", (product["id"],)
            ).fetchone()
            if row is None:
                raise ValueError("Upload a product photo before the Content Brain can run.")
            image_id = int(row["id"])
        image = conn.execute(
            "SELECT * FROM product_images WHERE id = ? AND product_id = ?", (image_id, product["id"])
        ).fetchone()
    if image is None:
        raise LookupError("Image not found for this product.")
    result = product_analyst.analyse(product, brand, db.UPLOAD_DIR / image["stored_name"])
    result["image_id"] = image_id
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO product_intelligence (product_id, image_id, analysis_json, engine) VALUES (?, ?, ?, ?)",
            (product["id"], image_id, json.dumps(result), result["engine"]),
        )
    return result, _step("product_analyst", "succeeded", engine=result["engine"], image_id=image_id)


def _insert_idea(conn, brand: dict, product: dict, data: dict) -> int:
    cursor = conn.execute(
        "INSERT INTO ideas (product_id, platform, title, hook, angle, format, status, source, engine) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (product["id"], data.get("platform") or "instagram", _clean(data["title"], 200),
         _clean(data.get("hook"), 300), _clean(data.get("angle"), 80), data.get("format") or "reel",
         data.get("status") or "draft", data.get("source") or "local-engine",
         data.get("engine") or creative.ENGINE),
    )
    idea_id = int(cursor.lastrowid)
    script = data.get("script")
    if script:
        script = dict(script)
        script["qc"] = quality.review(brand, product, script)
        duration = float(script.get("duration_s") or 0) or sum(
            float(s.get("duration") or 0) for s in script.get("scenes") or [])
        conn.execute(
            "INSERT INTO scripts (idea_id, title, duration_s, caption, hashtags, voiceover, scenes, qc, engine) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (idea_id, _clean(script.get("title"), 300), round(duration, 2),
             _clean(script.get("caption"), 8000), _clean(script.get("hashtags"), 1000),
             _clean(script.get("voiceover"), 8000), json.dumps(script.get("scenes") or []),
             json.dumps(script["qc"]), script.get("engine") or creative.ENGINE),
        )
    return idea_id


def _creative_director(brand: dict, product: dict, analysis: dict, platform: str, count: int) -> dict:
    ideas = creative.generate_ideas_from_analysis(brand, product, analysis, platform=platform, count=count)
    with db.connect() as conn:
        ids = [_insert_idea(conn, brand, product, idea) for idea in ideas]
    if not ids:
        return _step("creative_director", "failed",
                     error="Every generated draft broke a brand claim rule; relax the rules or add product detail.")
    return _step("creative_director", "succeeded", engine=analysis["engine"], ideas_created=len(ids),
                 idea_ids=ids)


def run(payload: dict) -> dict:
    """Run the four agents for one product. Returns each agent's status in order."""
    product_id = int(payload.get("product_id") or 0)
    platform = str(payload.get("platform") or "instagram").lower()
    count = max(1, min(int(payload.get("count") or 3), 6))
    with db.connect() as conn:
        brand = dict(conn.execute("SELECT * FROM brand_profile WHERE id = 1").fetchone() or {})
        row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if row is None:
        raise ValueError("Pick a product before running the Content Brain.")
    product = dict(row)
    steps: list[dict] = []

    steps.append(_safe(lambda: _trend_scout(product), "trend_scout"))
    steps.append(_safe(_competitor_brain, "competitor_brain"))

    # Product Analyst and Creative Director depend on each other: a failure here stops the run.
    analysis, step = _product_analyst(product, brand, payload.get("image_id"))
    steps.append(step)
    steps.append(_creative_director(brand, product, analysis, platform, count))
    return {"product_id": product_id, "platform": platform, "steps": steps}


def _safe(fn, name: str) -> dict:
    try:
        return fn()
    except colibri.EngineUnavailable:
        raise
    except Exception as exc:  # one optional source must not hide the others
        return _step(name, "failed", error=(str(exc) or type(exc).__name__)[:300])
