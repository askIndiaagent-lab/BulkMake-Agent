"""Background job queue.

Rendering and research run on a small thread pool so the local API stays
responsive. Every job writes real progress into the jobs table; nothing is
simulated — a render reports the scene it just finished, and a failure stores
the actual FFmpeg or network error.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from . import db, media
from .agents import brain, research

_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="acd-job")
_LOCK = threading.Lock()
_ACTIVE: set[int] = set()


def _row(conn: sqlite3.Connection, job_id: int) -> dict | None:
    row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return _serialise(row) if row else None


def _serialise(row: sqlite3.Row) -> dict:
    data = dict(row)
    for key in ("payload", "result"):
        try:
            data[key] = json.loads(data.get(key) or "{}")
        except json.JSONDecodeError:
            data[key] = {}
    return data


def get(job_id: int) -> dict | None:
    with db.connect() as conn:
        return _row(conn, job_id)


def recent(limit: int = 25, kind: str | None = None) -> list[dict]:
    query = "SELECT * FROM jobs"
    params: tuple = ()
    if kind:
        query += " WHERE kind = ?"
        params = (kind,)
    query += " ORDER BY id DESC LIMIT ?"
    with db.connect() as conn:
        return [_serialise(r) for r in conn.execute(query, params + (limit,))]


def create(kind: str, payload: dict) -> int:
    with db.connect() as conn:
        cursor = conn.execute(
            "INSERT INTO jobs (kind, status, payload, message) VALUES (?, 'queued', ?, 'Queued')",
            (kind, json.dumps(payload)),
        )
        job_id = int(cursor.lastrowid)
    _EXECUTOR.submit(_run_safe, job_id)
    return job_id


def _update(job_id: int, status: str | None = None, progress: float | None = None,
            message: str | None = None, result: dict | None = None) -> None:
    fields, params = [], []
    if status is not None:
        fields.append("status = ?")
        params.append(status)
    if progress is not None:
        fields.append("progress = ?")
        params.append(round(max(0.0, min(1.0, progress)), 3))
    if message is not None:
        fields.append("message = ?")
        params.append(message[:400])
    if result is not None:
        fields.append("result = ?")
        params.append(json.dumps(result))
    fields.append("updated_at = datetime('now')")
    params.append(job_id)
    with db.connect() as conn:
        conn.execute(f"UPDATE jobs SET {', '.join(fields)} WHERE id = ?", params)


def _run_safe(job_id: int) -> None:
    with _LOCK:
        if job_id in _ACTIVE:
            return
        _ACTIVE.add(job_id)
    try:
        job = get(job_id)
        if not job:
            return
        _update(job_id, status="running", progress=0.02, message="Starting")
        if job["kind"] == "render":
            result = _render(job_id, job["payload"])
        elif job["kind"] == "content_brain":
            result = brain.run(job["payload"])
        elif job["kind"] == "research":
            result = _research(job_id, job["payload"])
        else:
            raise ValueError(f"Unknown job kind: {job['kind']}")
        _update(job_id, status="succeeded", progress=1.0, message="Done", result=result)
        _log(f"{job['kind'].capitalize()} job #{job_id} finished.")
    except Exception as exc:  # a failed job must never kill the worker thread
        reason = str(exc) or type(exc).__name__
        _update(job_id, status="failed", message=reason)
        _log(f"Job #{job_id} failed: {reason[:200]}")
    finally:
        with _LOCK:
            _ACTIVE.discard(job_id)


def _log(message: str) -> None:
    try:
        with db.connect() as conn:
            conn.execute("INSERT INTO activity_log (message) VALUES (?)", (message[:300],))
    except sqlite3.Error:
        pass


def _load_render_inputs(item_id: int) -> tuple[dict, dict | None, dict | None, dict, list]:
    with db.connect() as conn:
        item = conn.execute("SELECT * FROM content_items WHERE id = ?", (item_id,)).fetchone()
        if not item:
            raise ValueError(f"Content item {item_id} no longer exists.")
        item = dict(item)
        script = conn.execute("SELECT * FROM scripts WHERE id = ?", (item.get("script_id") or 0,)).fetchone()
        script = dict(script) if script else None
        if script:
            try:
                script["scenes"] = json.loads(script.get("scenes") or "[]")
            except json.JSONDecodeError:
                script["scenes"] = []
        product = conn.execute("SELECT * FROM products WHERE id = ?", (item.get("product_id") or 0,)).fetchone()
        product = dict(product) if product else None
        brand = dict(conn.execute("SELECT * FROM brand_profile WHERE id = 1").fetchone() or {})
        images = []
        if product:
            images = [
                db.UPLOAD_DIR / row["stored_name"]
                for row in conn.execute(
                    "SELECT stored_name FROM product_images WHERE product_id = ? ORDER BY id",
                    (product["id"],),
                )
            ]
            images = [path for path in images if path.is_file()]
    return item, script, product, brand, images


def _render(job_id: int, payload: dict) -> dict:
    item_id = int(payload.get("content_item_id") or 0)
    item, script, product, brand, images = _load_render_inputs(item_id)
    if not script or not script.get("scenes"):
        raise ValueError("This item has no script with scenes to render.")
    if not images:
        raise ValueError("Upload at least one product photo before rendering.")
    if not media.status()["available"]:
        raise ValueError(media.status()["reason"])

    def progress(fraction: float, message: str) -> None:
        _update(job_id, progress=fraction, message=message)

    scenes = script["scenes"]
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    is_still = (item.get("format") or "reel") in ("post", "story")
    extension = "jpg" if is_still else "mp4"
    out_path = db.RENDER_DIR / f"item{item_id}-{stamp}.{extension}"

    if is_still:
        progress(0.3, "Rendering the still")
        info = media.render_still(
            images[0],
            (script.get("caption") or "").split("\n")[0],
            brand,
            out_path,
            vertical=(item.get("format") == "story"),
        )
    else:
        info = media.render_reel(images, scenes, brand, out_path, progress=progress)

    progress(0.97, "Saving to the Content Library")
    size = out_path.stat().st_size
    mime = "image/jpeg" if is_still else "video/mp4"
    with db.connect() as conn:
        cursor = conn.execute(
            "INSERT INTO assets (kind, stored_name, original_name, mime, width, height, duration_s, size_bytes) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                "image" if is_still else "video",
                out_path.name,
                f"{item.get('title') or 'render'}.{extension}"[:160],
                mime,
                info.get("width") or 0,
                info.get("height") or 0,
                info.get("duration_s") or 0.0,
                size,
            ),
        )
        asset_id = int(cursor.lastrowid)
        conn.execute("UPDATE content_items SET asset_id = ? WHERE id = ?", (asset_id, item_id))
    if not is_still:
        try:
            media.extract_thumb(out_path, db.THUMB_DIR / f"asset_{asset_id}.jpg")
        except media.MediaError:
            pass
    return {
        "asset_id": asset_id,
        "content_item_id": item_id,
        "url": f"/api/assets/{asset_id}/file",
        "thumb_url": f"/api/assets/{asset_id}/thumb",
        "width": info.get("width"),
        "height": info.get("height"),
        "duration_s": info.get("duration_s"),
        "size_bytes": size,
    }


def _research(job_id: int, payload: dict) -> dict:
    keywords = payload.get("keywords") or ([payload["keyword"]] if payload.get("keyword") else [])
    keywords = [str(k).strip() for k in keywords if str(k).strip()][:10]
    if not keywords:
        raise ValueError("No keyword to research.")
    stored = 0
    errors: list[str] = []
    per_keyword = []
    for index, keyword in enumerate(keywords):
        _update(job_id, progress=0.1 + 0.8 * index / len(keywords), message=f"Fetching “{keyword}”")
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
        per_keyword.append({"keyword": keyword, "found": len(signals)})
    if stored == 0 and errors:
        raise ValueError("No signals could be fetched. " + " · ".join(errors[:3]))
    return {
        "keywords": keywords,
        "stored": stored,
        "per_keyword": per_keyword,
        "errors": errors[:6],
    }
