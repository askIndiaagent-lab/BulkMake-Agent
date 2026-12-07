"""Local API for the AI Content Department. Standard library HTTP server + SQLite.

Bound to 127.0.0.1 only: nothing here is reachable from the network.
Endpoints are documented in README.md and in the module docstring of each
section below.
"""
from __future__ import annotations

import json
import mimetypes
import os
import re
import uuid
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import db, hardware, jobs, media, models
from .agents import competitors as competitor_agent
from .agents import creative, product_analyst, quality, research
from .db import RENDER_DIR, THUMB_DIR, UPLOAD_DIR, connect, init_db
from .engines import backbone as engines_backbone
from .engines import colibri

HOST = "127.0.0.1"
PORT = 8787
VERSION = "0.2.0"
MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_JSON_BYTES = 512 * 1024

EXT_FOR_MIME = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
# Built React app. Served from the same origin as the API so the packaged desktop
# shell can load http://127.0.0.1:8787 without any CORS or second server.
UI_DIR = Path(os.environ.get("ACD_UI_DIR", Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"))

PRODUCT_FIELDS = ("name", "sku", "category", "price", "description", "notes", "material", "occasion")
BRAND_FIELDS = (
    "brand_name", "positioning", "tone", "prohibited_claims", "audience", "cta",
    "hashtags", "colors", "visual_rules", "fidelity_rules",
)
ITEM_STATUSES = ("draft", "in_review", "changes_requested", "approved", "scheduled", "published", "archived")
TRANSITIONS = {
    "submit": ({"draft", "changes_requested"}, "in_review"),
    "approve": ({"in_review"}, "approved"),
    "request_changes": ({"in_review"}, "changes_requested"),
    "schedule": ({"approved"}, "scheduled"),
    "publish": ({"approved", "scheduled"}, "published"),
    "archive": ({"draft", "changes_requested", "approved", "scheduled"}, "archived"),
    "restore": ({"archived"}, "draft"),
}


def detect_image_mime(head: bytes) -> str | None:
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None


def clean_text(value, limit: int) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("Text fields must be strings.")
    value = value.strip()
    if len(value) > limit:
        raise ValueError(f"Text field exceeds {limit} characters.")
    return value


def _int(value, default: int = 0, minimum: int = 0, maximum: int = 10 ** 9) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(maximum, number))


def model_status() -> dict:
    status = {"available": False, "name": "No local model installed",
              "reason": f"Creative copy is produced by the built-in rules engine ({creative.ENGINE}). "
                        "No paid API is used. Install a GGUF model in Settings to add a second engine."}
    model_dir = db.DATA_DIR / "models"
    if model_dir.is_dir():
        weights = sorted(model_dir.glob("*.gguf"))
        if weights:
            status.update({
                "available": True,
                "name": weights[0].name,
                "reason": "A local GGUF model is present. The rules engine remains the default until "
                          "a runtime is configured.",
            })
    return status


def engines() -> dict:
    local = engines_backbone.colibri.probe()
    return {
        "creative": {
            "name": f"colibri:{local['model']}" if local["available"] and local["model"] else creative.ENGINE,
            "description": (
                "Captions are written by the local Colibri model, then checked against the brand guardrails"
                if local["available"] else
                "Deterministic local copy engine (no model installed)"
            ),
            "local_model": local["available"],
            "fallback": creative.ENGINE,
            "detail": local["detail"],
            "base_url": local["base_url"],
        },
        "media": media.status(),
        "model": model_status(),
        "trend_sources": [name for name, _ in research.FEEDS],
    }


def overview() -> dict:
    with connect() as conn:
        brand = dict(conn.execute("SELECT * FROM brand_profile WHERE id = 1").fetchone() or {})
        counts = {
            "products": conn.execute("SELECT COUNT(*) FROM products").fetchone()[0],
            "product_images": conn.execute("SELECT COUNT(*) FROM product_images").fetchone()[0],
            "ideas": conn.execute("SELECT COUNT(*) FROM ideas").fetchone()[0],
            "campaigns": conn.execute("SELECT COUNT(*) FROM campaigns").fetchone()[0],
            "assets": conn.execute("SELECT COUNT(*) FROM assets").fetchone()[0],
            "trend_signals": conn.execute("SELECT COUNT(*) FROM trend_signals").fetchone()[0],
            "competitors": conn.execute("SELECT COUNT(*) FROM competitors").fetchone()[0],
            "published": conn.execute("SELECT COUNT(*) FROM content_items WHERE status='published'").fetchone()[0],
            "approvals": conn.execute("SELECT COUNT(*) FROM content_items WHERE status='in_review'").fetchone()[0],
            "drafts": conn.execute("SELECT COUNT(*) FROM content_items WHERE status='draft'").fetchone()[0],
        }
        status_rows = conn.execute(
            "SELECT status, COUNT(*) AS n FROM content_items GROUP BY status"
        ).fetchall()
        by_status = {row["status"]: row["n"] for row in status_rows}
        recent = _items(conn, "ORDER BY ci.id DESC LIMIT 6", ())
        activity = [dict(r) for r in conn.execute(
            "SELECT message, created_at FROM activity_log ORDER BY id DESC LIMIT 12")]
        performance = _performance_summary(conn)
    media_status = media.status()
    readiness = [
        {"id": "brand", "label": "Brand Brain filled in",
         "ok": bool(brand.get("brand_name") and brand.get("positioning") and brand.get("cta")),
         "hint": "Name, positioning and CTA make every caption on-brand."},
        {"id": "products", "label": "Product with photos",
         "ok": counts["product_images"] > 0,
         "hint": "Rendering needs at least one real product photo."},
        {"id": "ffmpeg", "label": "FFmpeg media engine",
         "ok": media_status["available"], "hint": media_status["reason"]},
        {"id": "model", "label": "Local writing model",
         "ok": model_status()["available"],
         "hint": "Optional. The rules engine already produces scripts with no model at all."},
    ]
    return {
        "version": VERSION,
        "brand": brand,
        "counts": counts,
        "by_status": by_status,
        "readiness": readiness,
        "engines": engines(),
        "recent_items": recent,
        "activity": activity,
        "performance": performance,
        "next_actions": _next_actions(counts, brand, media_status),
    }


def _next_actions(counts: dict, brand: dict, media_status: dict) -> list[dict]:
    actions = []
    if not brand.get("brand_name"):
        actions.append({"title": "Fill in the Brand Brain", "page": "brand",
                        "why": "Captions, hooks and claim rules come from here."})
    if counts["products"] == 0:
        actions.append({"title": "Add your first product", "page": "products",
                        "why": "Ideas and renders are built around a product."})
    elif counts["product_images"] == 0:
        actions.append({"title": "Upload a product photo", "page": "products",
                        "why": "FFmpeg needs a real image before it can render."})
    if counts["ideas"] == 0 and counts["products"] > 0:
        actions.append({"title": "Generate ideas for a product", "page": "ideas",
                        "why": "Five-scene scripts are written locally in under a second."})
    if counts["approvals"] > 0:
        actions.append({"title": f"Review {counts['approvals']} item(s) in the Approval Queue",
                        "page": "approvals", "why": "Nothing publishes without your approval."})
    if not media_status["available"]:
        actions.append({"title": "Install FFmpeg", "page": "settings",
                        "why": media_status["reason"]})
    return actions[:4]


# ---------------------------------------------------------------- serialisers

def _script_json(row) -> dict:
    data = dict(row)
    try:
        data["scenes"] = json.loads(data.get("scenes") or "[]")
    except json.JSONDecodeError:
        data["scenes"] = []
    try:
        data["qc"] = json.loads(data.get("qc") or "{}")
    except json.JSONDecodeError:
        data["qc"] = {}
    return data


def _item_json(row) -> dict:
    data = dict(row)
    if data.get("asset_id"):
        data["asset_url"] = f"/api/assets/{data['asset_id']}/file"
        data["thumb_url"] = f"/api/assets/{data['asset_id']}/thumb"
        data["asset_kind"] = data.get("asset_kind") or "video"
    else:
        data["asset_url"] = None
        data["thumb_url"] = None
    return data


def _items(conn, tail: str, params: tuple) -> list[dict]:
    rows = conn.execute(
        "SELECT ci.*, p.name AS product_name, c.name AS campaign_name, "
        "a.kind AS asset_kind, a.duration_s AS asset_duration, a.width AS asset_width, "
        "a.height AS asset_height, s.qc AS script_qc, s.scenes AS script_scenes "
        "FROM content_items ci "
        "LEFT JOIN products p ON p.id = ci.product_id "
        "LEFT JOIN campaigns c ON c.id = ci.campaign_id "
        "LEFT JOIN assets a ON a.id = ci.asset_id "
        "LEFT JOIN scripts s ON s.id = ci.script_id " + tail,
        params,
    ).fetchall()
    items = []
    for row in rows:
        item = _item_json(row)
        try:
            item["qc"] = json.loads(item.pop("script_qc", "{}") or "{}")
        except json.JSONDecodeError:
            item["qc"] = {}
        try:
            item["scene_count"] = len(json.loads(item.pop("script_scenes", "[]") or "[]"))
        except json.JSONDecodeError:
            item["scene_count"] = 0
        items.append(item)
    return items


def _get_item(conn, item_id: int) -> dict:
    rows = _items(conn, "WHERE ci.id = ?", (item_id,))
    if not rows:
        raise LookupError("Content item not found.")
    return rows[0]


def _performance_summary(conn) -> dict:
    rows = [dict(r) for r in conn.execute(
        "SELECT pf.*, ci.title, ci.format, ci.platform FROM performance pf "
        "JOIN content_items ci ON ci.id = pf.content_item_id ORDER BY pf.id DESC")]
    if not rows:
        return {"entries": 0, "reach": 0, "engagement_rate": None, "best": None,
                "by_format": [], "message": "No performance entries yet. Add real numbers after publishing."}
    totals = {key: sum(int(r.get(key) or 0) for r in rows)
              for key in ("impressions", "reach", "likes", "comments", "saves", "shares", "follows")}
    interactions = totals["likes"] + totals["comments"] + totals["saves"] + totals["shares"]
    rate = round(interactions / totals["reach"] * 100, 2) if totals["reach"] else None
    best = max(rows, key=lambda r: (int(r["likes"]) + int(r["comments"]) + int(r["saves"]) + int(r["shares"])))
    by_format: dict[str, dict] = {}
    for row in rows:
        bucket = by_format.setdefault(row["format"], {"format": row["format"], "entries": 0, "reach": 0,
                                                     "interactions": 0})
        bucket["entries"] += 1
        bucket["reach"] += int(row["reach"] or 0)
        bucket["interactions"] += sum(int(row[k] or 0) for k in ("likes", "comments", "saves", "shares"))
    for bucket in by_format.values():
        bucket["engagement_rate"] = round(bucket["interactions"] / bucket["reach"] * 100, 2) if bucket["reach"] else None
    return {
        "entries": len(rows),
        "reach": totals["reach"],
        "impressions": totals["impressions"],
        "interactions": interactions,
        "engagement_rate": rate,
        "follows": totals["follows"],
        "best": {"id": best["content_item_id"], "title": best["title"],
                 "interactions": int(best["likes"]) + int(best["comments"]) + int(best["saves"]) + int(best["shares"]),
                 "reach": int(best["reach"] or 0)},
        "by_format": sorted(by_format.values(), key=lambda b: -b["reach"]),
        "entries_detail": rows[:20],
    }


def log_activity(conn, message: str) -> None:
    conn.execute("INSERT INTO activity_log (message) VALUES (?)", (message[:300],))


def zero_cost_enabled(conn) -> bool:
    row = conn.execute("SELECT value FROM settings WHERE key = 'zero_cost_mode'").fetchone()
    return (row["value"] if row else "on") == "on"


class Handler(BaseHTTPRequestHandler):
    server_version = f"ACD-Local/{VERSION}"
    protocol_version = "HTTP/1.1"

    # ----- plumbing -----
    def _send_json(self, status: int, payload) -> None:
        # Persist before the client can read the response and act on it.
        db.commit_pending()
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _error(self, status: int, message: str) -> None:
        self._send_json(status, {"error": message})

    def _read_body(self, limit: int) -> bytes:
        length = int(self.headers.get("Content-Length") or 0)
        if length > limit:
            raise ValueError("Request body too large.")
        return self.rfile.read(length) if length else b""

    def _read_json(self) -> dict:
        raw = self._read_body(MAX_JSON_BYTES)
        try:
            data = json.loads(raw or b"{}")
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid JSON body.") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def _route(self):
        parsed = urlparse(self.path)
        return parsed.path.rstrip("/") or "/", parse_qs(parsed.query)

    def log_message(self, format, *args):
        return

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    # ----- dispatch -----
    def _dispatch(self, method: str) -> None:
        path, query = self._route()
        try:
            if method == "GET" and not path.startswith("/api"):
                return self._serve_ui(path)
            if path == "/api/health" and method == "GET":
                with connect() as conn:
                    return self._send_json(HTTPStatus.OK, {
                        "status": "ok", "version": VERSION,
                        "zero_cost": zero_cost_enabled(conn),
                        "engines": engines(),
                    })
            if path == "/api/overview" and method == "GET":
                return self._send_json(HTTPStatus.OK, overview())
            if path == "/api/engines" and method == "GET":
                return self._send_json(HTTPStatus.OK, engines())
            if path == "/api/engines/backbone" and method == "GET":
                return self._send_json(HTTPStatus.OK, engines_backbone.status())
            if path == "/api/hardware" and method == "GET":
                return self._send_json(HTTPStatus.OK, hardware.detect())
            if path == "/api/models" and method == "GET":
                return self._send_json(HTTPStatus.OK, models.recommend(hardware.detect()))
            if path == "/api/settings/zero-cost":
                return self._zero_cost(method)
            if path == "/api/brand":
                return self._brand(method)
            if path == "/api/activity" and method == "GET":
                return self._activity()
            if path == "/api/products":
                return self._list_products() if method == "GET" else self._create_product()
            m = re.fullmatch(r"/api/products/(\d+)", path)
            if m:
                return self._product(int(m.group(1)), method)
            m = re.fullmatch(r"/api/products/(\d+)/images", path)
            if m and method == "POST":
                return self._upload_image(int(m.group(1)), query)
            m = re.fullmatch(r"/api/products/(\d+)/analysis", path)
            if m and method == "POST":
                return self._analyse_product(int(m.group(1)))
            if m and method == "GET":
                return self._product_analysis(int(m.group(1)))
            m = re.fullmatch(r"/api/products/images/(\d+)", path)
            if m and method == "GET":
                return self._serve_image(int(m.group(1)), thumb="thumb" in query)
            if path == "/api/ideas":
                return self._list_ideas(query) if method == "GET" else self._create_idea()
            if path == "/api/ideas/generate" and method == "POST":
                return self._generate_ideas()
            m = re.fullmatch(r"/api/ideas/(\d+)", path)
            if m:
                return self._idea(int(m.group(1)), method)
            m = re.fullmatch(r"/api/ideas/(\d+)/script", path)
            if m and method == "POST":
                return self._regenerate_script(int(m.group(1)))
            m = re.fullmatch(r"/api/scripts/(\d+)", path)
            if m:
                return self._script(int(m.group(1)), method)
            m = re.fullmatch(r"/api/scripts/(\d+)/review", path)
            if m and method == "POST":
                return self._review_script(int(m.group(1)))
            if path == "/api/trends/seeds":
                return self._seeds(method)
            m = re.fullmatch(r"/api/trends/seeds/(\d+)", path)
            if m and method == "DELETE":
                return self._delete_seed(int(m.group(1)))
            if path == "/api/trends/fetch" and method == "POST":
                return self._fetch_trends()
            if path == "/api/content-brain" and method == "POST":
                return self._run_content_brain()
            if path == "/api/trends/signals" and method == "GET":
                return self._trend_signals(query)
            if path == "/api/trends/momentum" and method == "GET":
                return self._momentum()
            if path == "/api/trends" and method == "GET":
                return self._trends_overview()
            if path == "/api/competitors":
                return self._list_competitors() if method == "GET" else self._create_competitor()
            if path == "/api/competitors/analysis" and method == "GET":
                return self._competitor_analysis()
            m = re.fullmatch(r"/api/competitors/(\d+)", path)
            if m:
                return self._competitor(int(m.group(1)), method)
            m = re.fullmatch(r"/api/competitors/(\d+)/observations", path)
            if m:
                return self._observations(int(m.group(1)), method)
            if path == "/api/campaigns":
                return self._list_campaigns() if method == "GET" else self._create_campaign()
            m = re.fullmatch(r"/api/campaigns/(\d+)", path)
            if m:
                return self._campaign(int(m.group(1)), method)
            m = re.fullmatch(r"/api/campaigns/(\d+)/items", path)
            if m and method == "GET":
                with connect() as conn:
                    return self._send_json(HTTPStatus.OK, _items(
                        conn, "WHERE ci.campaign_id = ? ORDER BY ci.id DESC", (int(m.group(1)),)))
            if path == "/api/items":
                return self._list_items(query) if method == "GET" else self._create_item()
            m = re.fullmatch(r"/api/items/(\d+)", path)
            if m:
                return self._item(int(m.group(1)), method)
            m = re.fullmatch(r"/api/items/(\d+)/action", path)
            if m and method == "POST":
                return self._item_action(int(m.group(1)))
            m = re.fullmatch(r"/api/items/(\d+)/render", path)
            if m and method == "POST":
                return self._render_item(int(m.group(1)))
            if path == "/api/approvals" and method == "GET":
                return self._approvals()
            if path == "/api/library" and method == "GET":
                return self._library(query)
            if path == "/api/assets" and method == "GET":
                with connect() as conn:
                    rows = [dict(r) for r in conn.execute(
                        "SELECT * FROM assets ORDER BY id DESC LIMIT 200")]
                for row in rows:
                    row["url"] = f"/api/assets/{row['id']}/file"
                    row["thumb_url"] = f"/api/assets/{row['id']}/thumb" if row["kind"] == "video" else row["url"]
                return self._send_json(HTTPStatus.OK, rows)
            m = re.fullmatch(r"/api/assets/(\d+)", path)
            if m and method == "DELETE":
                return self._delete_asset(int(m.group(1)))
            m = re.fullmatch(r"/api/assets/(\d+)/(file|thumb)", path)
            if m and method == "GET":
                return self._serve_asset(int(m.group(1)), m.group(2) == "thumb")
            if path == "/api/jobs" and method == "GET":
                return self._send_json(HTTPStatus.OK, jobs.recent(limit=_int((query.get("limit") or [30])[0], 30, 1, 100),
                                                                  kind=(query.get("kind") or [None])[0]))
            m = re.fullmatch(r"/api/jobs/(\d+)", path)
            if m and method == "GET":
                job = jobs.get(int(m.group(1)))
                if not job:
                    raise LookupError("Job not found.")
                return self._send_json(HTTPStatus.OK, job)
            if path == "/api/performance":
                return self._list_performance() if method == "GET" else self._create_performance()
            if path == "/api/performance/summary" and method == "GET":
                with connect() as conn:
                    return self._send_json(HTTPStatus.OK, _performance_summary(conn))
            m = re.fullmatch(r"/api/performance/(\d+)", path)
            if m and method == "DELETE":
                with connect() as conn:
                    conn.execute("DELETE FROM performance WHERE id = ?", (int(m.group(1)),))
                return self._send_json(HTTPStatus.OK, {"deleted": int(m.group(1))})
            return self._error(HTTPStatus.NOT_FOUND, "Not found.")
        except ValueError as exc:
            return self._error(HTTPStatus.BAD_REQUEST, str(exc))
        except LookupError as exc:
            return self._error(HTTPStatus.NOT_FOUND, str(exc))
        except Exception as exc:  # never leak a traceback to the UI
            return self._error(HTTPStatus.INTERNAL_SERVER_ERROR,
                               f"{type(exc).__name__}: {exc}"[:300])

    # ----- settings / brand -----
    def _zero_cost(self, method: str) -> None:
        with connect() as conn:
            if method == "GET":
                return self._send_json(HTTPStatus.OK, {"enabled": zero_cost_enabled(conn),
                                                       "paid_providers_configured": 0})
            if method == "POST":
                body = self._read_json()
                if not isinstance(body.get("enabled"), bool):
                    raise ValueError("'enabled' must be true or false.")
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES ('zero_cost_mode', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    ("on" if body["enabled"] else "off",),
                )
                log_activity(conn, f"Zero-Cost Mode {'enabled' if body['enabled'] else 'disabled'}.")
                return self._send_json(HTTPStatus.OK, {"enabled": body["enabled"],
                                                       "paid_providers_configured": 0})
        return self._error(HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed.")

    def _brand(self, method: str) -> None:
        with connect() as conn:
            if method == "GET":
                row = conn.execute("SELECT * FROM brand_profile WHERE id = 1").fetchone()
                return self._send_json(HTTPStatus.OK, {k: row[k] for k in BRAND_FIELDS})
            if method == "PUT":
                body = self._read_json()
                values = {k: clean_text(body.get(k), 4000) for k in BRAND_FIELDS}
                if len(values["colors"].split(",")) > 6:
                    raise ValueError("Use at most six brand colours.")
                conn.execute(
                    f"UPDATE brand_profile SET {', '.join(f'{k}=?' for k in BRAND_FIELDS)}, "
                    "updated_at=datetime('now') WHERE id = 1",
                    tuple(values[k] for k in BRAND_FIELDS),
                )
                log_activity(conn, "Brand profile saved.")
                return self._send_json(HTTPStatus.OK, values)
        return self._error(HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed.")

    def _activity(self) -> None:
        with connect() as conn:
            rows = conn.execute(
                "SELECT message, created_at FROM activity_log ORDER BY id DESC LIMIT 30"
            ).fetchall()
        return self._send_json(HTTPStatus.OK, [dict(r) for r in rows])

    # ----- products -----
    def _product_payload(self, body: dict) -> dict:
        values = {k: clean_text(body.get(k), 2000) for k in PRODUCT_FIELDS}
        if not values["name"]:
            raise ValueError("Product name is required.")
        if len(values["name"]) > 150:
            raise ValueError("Product name is too long.")
        return values

    def _list_products(self) -> None:
        with connect() as conn:
            products = [dict(r) for r in conn.execute("SELECT * FROM products ORDER BY id DESC")]
            images = conn.execute(
                "SELECT id, product_id, original_name, size_bytes FROM product_images ORDER BY id"
            ).fetchall()
            by_product: dict[int, list] = {}
            for img in images:
                by_product.setdefault(img["product_id"], []).append({
                    "id": img["id"], "original_name": img["original_name"],
                    "size_bytes": img["size_bytes"],
                    "url": f"/api/products/images/{img['id']}",
                })
            for product in products:
                product["images"] = by_product.get(product["id"], [])
                product["idea_count"] = conn.execute(
                    "SELECT COUNT(*) FROM ideas WHERE product_id = ?", (product["id"],)).fetchone()[0]
        return self._send_json(HTTPStatus.OK, products)

    def _get_product(self, conn, product_id: int) -> dict:
        row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if row is None:
            raise LookupError("Product not found.")
        product = dict(row)
        product["images"] = [
            {"id": r["id"], "original_name": r["original_name"], "mime_type": r["mime_type"],
             "size_bytes": r["size_bytes"], "url": f"/api/products/images/{r['id']}"}
            for r in conn.execute(
                "SELECT * FROM product_images WHERE product_id = ? ORDER BY id", (product_id,))
        ]
        return product

    def _create_product(self) -> None:
        values = self._product_payload(self._read_json())
        with connect() as conn:
            cursor = conn.execute(
                f"INSERT INTO products ({', '.join(PRODUCT_FIELDS)}) "
                f"VALUES ({', '.join('?' for _ in PRODUCT_FIELDS)})",
                tuple(values[k] for k in PRODUCT_FIELDS),
            )
            log_activity(conn, f"Product added: {values['name']}")
            return self._send_json(HTTPStatus.CREATED, self._get_product(conn, cursor.lastrowid))

    def _product(self, product_id: int, method: str) -> None:
        with connect() as conn:
            if method == "GET":
                return self._send_json(HTTPStatus.OK, self._get_product(conn, product_id))
            if method == "PUT":
                self._get_product(conn, product_id)
                values = self._product_payload(self._read_json())
                conn.execute(
                    f"UPDATE products SET {', '.join(f'{k}=?' for k in PRODUCT_FIELDS)} WHERE id = ?",
                    tuple(values[k] for k in PRODUCT_FIELDS) + (product_id,),
                )
                log_activity(conn, f"Product updated: {values['name']}")
                return self._send_json(HTTPStatus.OK, self._get_product(conn, product_id))
            if method == "DELETE":
                product = self._get_product(conn, product_id)
                for img in conn.execute(
                    "SELECT stored_name FROM product_images WHERE product_id = ?", (product_id,)
                ).fetchall():
                    (UPLOAD_DIR / img["stored_name"]).unlink(missing_ok=True)
                conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
                log_activity(conn, f"Product deleted: {product['name']}")
                return self._send_json(HTTPStatus.OK, {"deleted": product_id})
        return self._error(HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed.")

    def _upload_image(self, product_id: int, query: dict) -> None:
        raw_name = (query.get("filename") or ["image"])[0]
        original = re.sub(r"[^A-Za-z0-9._ -]", "_", raw_name).strip(" .")[:120] or "image"
        data = self._read_body(MAX_IMAGE_BYTES)
        if not data:
            raise ValueError("Empty upload.")
        mime = detect_image_mime(data[:16])
        if mime is None:
            raise ValueError("Only JPEG, PNG and WebP images are accepted.")
        with connect() as conn:
            self._get_product(conn, product_id)
            stored = f"{uuid.uuid4().hex}{EXT_FOR_MIME[mime]}"
            UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            (UPLOAD_DIR / stored).write_bytes(data)
            cursor = conn.execute(
                "INSERT INTO product_images (product_id, stored_name, original_name, mime_type, size_bytes) "
                "VALUES (?, ?, ?, ?, ?)",
                (product_id, stored, original, mime, len(data)),
            )
            log_activity(conn, f"Image uploaded for product #{product_id}: {original}")
            return self._send_json(HTTPStatus.CREATED, {
                "id": cursor.lastrowid, "original_name": original,
                "mime_type": mime, "size_bytes": len(data),
                "url": f"/api/products/images/{cursor.lastrowid}",
            })

    def _analyse_product(self, product_id: int) -> None:
        body = self._read_json()
        image_id = _int(body.get("image_id"), default=None) if body.get("image_id") is not None else None
        with connect() as conn:
            product = self._get_product(conn, product_id)
            if not product["images"]:
                raise ValueError("Upload a product photo before running the Product Analyst.")
            if image_id is None:
                image_id = product["images"][0]["id"]
            row = conn.execute(
                "SELECT * FROM product_images WHERE id = ? AND product_id = ?", (image_id, product_id)
            ).fetchone()
            if row is None:
                raise LookupError("Image not found for this product.")
            path = UPLOAD_DIR / row["stored_name"]
            brand = dict(conn.execute("SELECT * FROM brand_profile WHERE id = 1").fetchone() or {})
        try:
            result = product_analyst.analyse(product, brand, path)
        except colibri.EngineUnavailable as exc:
            return self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": str(exc)})
        result["image_id"] = image_id
        with connect() as conn:
            cursor = conn.execute(
                "INSERT INTO product_intelligence (product_id, image_id, analysis_json, engine) VALUES (?, ?, ?, ?)",
                (product_id, image_id, json.dumps(result), result["engine"]),
            )
            log_activity(conn, f"Product Analyst ran on product #{product_id}")
        return self._send_json(HTTPStatus.CREATED, {"id": cursor.lastrowid, **result})

    def _product_analysis(self, product_id: int) -> None:
        with connect() as conn:
            self._get_product(conn, product_id)
            rows = conn.execute(
                "SELECT * FROM product_intelligence WHERE product_id = ? ORDER BY id DESC", (product_id,)
            ).fetchall()
        items = []
        for r in rows:
            item = json.loads(r["analysis_json"])
            item["id"] = r["id"]
            item["created_at"] = r["created_at"]
            items.append(item)
        return self._send_json(HTTPStatus.OK, {"analyses": items})

    def _serve_image(self, image_id: int, thumb: bool = False) -> None:
        with connect() as conn:
            row = conn.execute("SELECT * FROM product_images WHERE id = ?", (image_id,)).fetchone()
        if row is None:
            raise LookupError("Image not found.")
        path = UPLOAD_DIR / row["stored_name"]
        if not path.is_file() or UPLOAD_DIR.resolve() not in path.resolve().parents:
            raise LookupError("Image file missing.")
        mime = mimetypes.types_map.get(path.suffix, row["mime_type"])
        self._send_file(path, mime, cache="private, max-age=3600")

    # ----- ideas & scripts -----
    def _idea_json(self, conn, row) -> dict:
        idea = dict(row)
        scripts = [_script_json(r) for r in conn.execute(
            "SELECT * FROM scripts WHERE idea_id = ? ORDER BY id DESC", (idea["id"],))]
        idea["scripts"] = scripts
        idea["script"] = scripts[0] if scripts else None
        if idea.get("product_id"):
            product = conn.execute("SELECT name FROM products WHERE id = ?",
                                   (idea["product_id"],)).fetchone()
            idea["product_name"] = product["name"] if product else None
        return idea

    def _list_ideas(self, query: dict) -> None:
        clauses, params = [], []
        if query.get("product_id"):
            clauses.append("i.product_id = ?")
            params.append(_int(query["product_id"][0]))
        if query.get("status"):
            clauses.append("i.status = ?")
            params.append(query["status"][0])
        if query.get("platform"):
            clauses.append("i.platform = ?")
            params.append(query["platform"][0])
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with connect() as conn:
            rows = conn.execute(
                f"SELECT i.*, p.name AS product_name FROM ideas i "
                f"LEFT JOIN products p ON p.id = i.product_id {where} ORDER BY i.id DESC LIMIT 100",
                tuple(params),
            ).fetchall()
            ideas = []
            for row in rows:
                idea = dict(row)
                script = conn.execute(
                    "SELECT * FROM scripts WHERE idea_id = ? ORDER BY id DESC LIMIT 1", (row["id"],)
                ).fetchone()
                idea["script"] = _script_json(script) if script else None
                idea["has_script"] = script is not None
                ideas.append(idea)
        return self._send_json(HTTPStatus.OK, ideas)

    def _brand_and_product(self, conn, product_id: int) -> tuple[dict, dict]:
        brand = dict(conn.execute("SELECT * FROM brand_profile WHERE id = 1").fetchone() or {})
        row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if row is None:
            raise ValueError("Pick a product before generating ideas.")
        return brand, dict(row)

    def _insert_idea(self, conn, brand: dict, product: dict, data: dict) -> dict:
        cursor = conn.execute(
            "INSERT INTO ideas (product_id, platform, title, hook, angle, format, status, source, engine) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (product["id"], data.get("platform") or "instagram", data["title"][:200],
             (data.get("hook") or "")[:300], (data.get("angle") or "")[:80],
             data.get("format") or "reel", data.get("status") or "draft",
             data.get("source") or "local-engine", data.get("engine") or creative.ENGINE),
        )
        idea_id = int(cursor.lastrowid)
        script_data = data.get("script")
        if script_data:
            script_data = dict(script_data)
            script_data["qc"] = quality.review(brand, product, script_data)
            self._insert_script(conn, idea_id, script_data)
        log_activity(conn, f"Idea created for {product['name']}: {data['title'][:80]}")
        row = conn.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()
        return self._idea_json(conn, row)

    def _insert_script(self, conn, idea_id: int, data: dict) -> int:
        duration = float(data.get("duration_s") or 0)
        if not duration and data.get("scenes"):
            duration = sum(float(s.get("duration") or 0) for s in data["scenes"])
        cursor = conn.execute(
            "INSERT INTO scripts (idea_id, title, duration_s, caption, hashtags, voiceover, scenes, qc, engine) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (idea_id, clean_text(data.get("title"), 300), round(duration, 2),
             clean_text(data.get("caption"), 8000), clean_text(data.get("hashtags"), 1000),
             clean_text(data.get("voiceover"), 8000),
             json.dumps(data.get("scenes") or []),
             json.dumps(data.get("qc") or {}), data.get("engine") or creative.ENGINE),
        )
        return int(cursor.lastrowid)

    def _generate_ideas(self) -> None:
        body = self._read_json()
        product_id = _int(body.get("product_id"))
        count = _int(body.get("count"), 3, 1, 6)
        platform = (body.get("platform") or "instagram").lower()
        if platform not in creative.PLATFORM_RULES:
            raise ValueError("Platform must be instagram, youtube, facebook or whatsapp.")
        with connect() as conn:
            brand, product = self._brand_and_product(conn, product_id)
            stored = conn.execute(
                "SELECT analysis_json FROM product_intelligence WHERE product_id = ? ORDER BY id DESC LIMIT 1",
                (product_id,),
            ).fetchone()
        if stored is not None:
            try:
                generated = creative.generate_ideas_from_analysis(
                    brand, product, json.loads(stored["analysis_json"]), platform=platform, count=count,
                )
            except colibri.EngineUnavailable as exc:
                return self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": str(exc)})
        else:
            generated = creative.generate_ideas(
                brand, product, platform=platform,
                angle=(body.get("angle") or "auto"), count=count,
            )
        with connect() as conn:
            ideas = [self._insert_idea(conn, brand, product, idea) for idea in generated]
        if not ideas:
            raise ValueError("Every generated draft broke a brand claim rule; relax the rules or add product detail.")
        engine = ideas[0]["engine"] if stored is not None else creative.ENGINE
        return self._send_json(HTTPStatus.CREATED, {
            "created": len(ideas), "engine": engine, "ideas": ideas,
        })

    def _create_idea(self) -> None:
        body = self._read_json()
        product_id = _int(body.get("product_id"))
        with connect() as conn:
            brand, product = self._brand_and_product(conn, product_id)
            title = clean_text(body.get("title"), 200)
            if not title:
                raise ValueError("An idea needs a title.")
            data = {
                "title": title,
                "hook": clean_text(body.get("hook"), 300),
                "angle": clean_text(body.get("angle"), 80) or "Manual",
                "platform": (body.get("platform") or "instagram").lower(),
                "format": body.get("format") or "reel",
                "source": "manual",
                "engine": "manual",
            }
            if body.get("script"):
                data["script"] = body["script"]
            return self._send_json(HTTPStatus.CREATED, self._insert_idea(conn, brand, product, data))

    def _idea(self, idea_id: int, method: str) -> None:
        with connect() as conn:
            row = conn.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()
            if row is None:
                raise LookupError("Idea not found.")
            if method == "GET":
                return self._send_json(HTTPStatus.OK, self._idea_json(conn, row))
            if method == "PUT":
                body = self._read_json()
                fields, params = [], []
                for key, limit in (("title", 200), ("hook", 300), ("angle", 80), ("status", 20),
                                   ("platform", 20), ("format", 20)):
                    if key in body:
                        fields.append(f"{key} = ?")
                        params.append(clean_text(body.get(key), limit))
                if fields:
                    conn.execute(f"UPDATE ideas SET {', '.join(fields)} WHERE id = ?",
                                 tuple(params) + (idea_id,))
                return self._send_json(HTTPStatus.OK, self._idea_json(conn, conn.execute(
                    "SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()))
            if method == "DELETE":
                conn.execute("DELETE FROM ideas WHERE id = ?", (idea_id,))
                log_activity(conn, f"Idea #{idea_id} deleted.")
                return self._send_json(HTTPStatus.OK, {"deleted": idea_id})
        return self._error(HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed.")

    def _regenerate_script(self, idea_id: int) -> None:
        with connect() as conn:
            row = conn.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()
            if row is None:
                raise LookupError("Idea not found.")
            idea = dict(row)
            if not idea.get("product_id"):
                raise ValueError("This idea is not linked to a product.")
            brand, product = self._brand_and_product(conn, idea["product_id"])
            variant = conn.execute("SELECT COUNT(*) FROM scripts WHERE idea_id = ?", (idea_id,)).fetchone()[0]
            data = creative.regenerate_script(brand, product, idea, variant)
            data["qc"] = quality.review(brand, product, data)
            script_id = self._insert_script(conn, idea_id, data)
            conn.execute("UPDATE ideas SET title = ?, hook = ? WHERE id = ?",
                         (data["title"][:200], data["caption"].split("\n")[0][:300], idea_id))
            log_activity(conn, f"Script #{script_id} regenerated for idea #{idea_id}.")
            script = conn.execute("SELECT * FROM scripts WHERE id = ?", (script_id,)).fetchone()
        return self._send_json(HTTPStatus.CREATED, _script_json(script))

    def _script_row(self, conn, script_id: int):
        row = conn.execute("SELECT * FROM scripts WHERE id = ?", (script_id,)).fetchone()
        if row is None:
            raise LookupError("Script not found.")
        return row

    def _script(self, script_id: int, method: str) -> None:
        with connect() as conn:
            row = self._script_row(conn, script_id)
            if method == "GET":
                return self._send_json(HTTPStatus.OK, _script_json(row))
            if method == "PUT":
                body = self._read_json()
                current = _script_json(row)
                scenes = body.get("scenes", current["scenes"])
                if not isinstance(scenes, list) or not scenes:
                    raise ValueError("A script needs at least one scene.")
                clean_scenes = []
                for index, scene in enumerate(scenes[:12]):
                    if not isinstance(scene, dict):
                        raise ValueError("Each scene must be an object.")
                    clean_scenes.append({
                        "index": index,
                        "role": clean_text(scene.get("role"), 40) or "beat",
                        "text": clean_text(scene.get("text"), 600),
                        "duration": max(1.0, min(12.0, float(scene.get("duration") or 3.0))),
                        "motion": clean_text(scene.get("motion"), 30) or "zoom-in",
                    })
                idea = conn.execute("SELECT * FROM ideas WHERE id = ?",
                                    (row["idea_id"],)).fetchone()
                product = conn.execute("SELECT * FROM products WHERE id = ?",
                                       (idea["product_id"] if idea else 0,)).fetchone()
                brand = dict(conn.execute("SELECT * FROM brand_profile WHERE id = 1").fetchone() or {})
                data = {
                    "title": clean_text(body.get("title", current["title"]), 300),
                    "caption": clean_text(body.get("caption", current["caption"]), 8000),
                    "hashtags": clean_text(body.get("hashtags", current["hashtags"]), 1000),
                    "voiceover": clean_text(body.get("voiceover", current["voiceover"]), 8000),
                    "scenes": clean_scenes,
                    "duration_s": round(sum(s["duration"] for s in clean_scenes), 2),
                    "engine": current["engine"],
                }
                data["qc"] = quality.review(brand, dict(product or {}), data)
                conn.execute(
                    "UPDATE scripts SET title=?, duration_s=?, caption=?, hashtags=?, voiceover=?, "
                    "scenes=?, qc=? WHERE id=?",
                    (data["title"], data["duration_s"], data["caption"], data["hashtags"],
                     data["voiceover"], json.dumps(clean_scenes), json.dumps(data["qc"]), script_id),
                )
                return self._send_json(HTTPStatus.OK, _script_json(self._script_row(conn, script_id)))
        return self._error(HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed.")

    def _review_script(self, script_id: int) -> None:
        with connect() as conn:
            row = self._script_row(conn, script_id)
            script = _script_json(row)
            idea = conn.execute("SELECT * FROM ideas WHERE id = ?", (row["idea_id"],)).fetchone()
            product = conn.execute("SELECT * FROM products WHERE id = ?",
                                   (idea["product_id"] if idea else 0,)).fetchone()
            brand = dict(conn.execute("SELECT * FROM brand_profile WHERE id = 1").fetchone() or {})
            result = quality.review(brand, dict(product or {}), script)
            conn.execute("UPDATE scripts SET qc = ? WHERE id = ?", (json.dumps(result), script_id))
        return self._send_json(HTTPStatus.OK, result)

    # ----- trends -----
    def _seeds(self, method: str) -> None:
        with connect() as conn:
            if method == "GET":
                return self._send_json(HTTPStatus.OK, [
                    {**dict(r), "signals": conn.execute(
                        "SELECT COUNT(*) FROM trend_signals WHERE keyword = ?", (r["keyword"],)).fetchone()[0]}
                    for r in conn.execute("SELECT * FROM trend_seeds ORDER BY id")])
            if method == "POST":
                body = self._read_json()
                keyword = clean_text(body.get("keyword"), 80)
                if not keyword:
                    raise ValueError("A keyword is required.")
                conn.execute("INSERT OR IGNORE INTO trend_seeds (keyword) VALUES (?)", (keyword,))
                log_activity(conn, f"Trend seed added: {keyword}")
                row = conn.execute("SELECT * FROM trend_seeds WHERE keyword = ?", (keyword,)).fetchone()
                return self._send_json(HTTPStatus.CREATED, dict(row))
        return self._error(HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed.")

    def _delete_seed(self, seed_id: int) -> None:
        with connect() as conn:
            row = conn.execute("SELECT keyword FROM trend_seeds WHERE id = ?", (seed_id,)).fetchone()
            if row is None:
                raise LookupError("Seed not found.")
            conn.execute("DELETE FROM trend_seeds WHERE id = ?", (seed_id,))
            conn.execute("DELETE FROM trend_signals WHERE keyword = ?", (row["keyword"],))
        return self._send_json(HTTPStatus.OK, {"deleted": seed_id})

    def _run_content_brain(self) -> None:
        body = self._read_json()
        product_id = int(body.get("product_id") or 0)
        with connect() as conn:
            exists = conn.execute("SELECT 1 FROM products WHERE id = ?", (product_id,)).fetchone()
        if not exists:
            raise ValueError("Pick a product before running the Content Brain.")
        job_id = jobs.create("content_brain", {
            "product_id": product_id,
            "platform": clean_text(body.get("platform"), 20) or "instagram",
            "count": body.get("count") or 3,
            "image_id": body.get("image_id"),
        })
        self._send_json(202, {"job_id": job_id, "status": "queued"})

    def _fetch_trends(self) -> None:
        body = self._read_json()
        keyword = clean_text(body.get("keyword"), 80)
        with connect() as conn:
            seeds = [r["keyword"] for r in conn.execute("SELECT keyword FROM trend_seeds ORDER BY id")]
        if keyword:
            keywords = [keyword]
        elif body.get("all"):
            keywords = seeds
        else:
            keywords = seeds[:3]
        if not keywords:
            raise ValueError("Add a seed keyword first, or send a keyword.")
        job_id = jobs.create("research", {"keywords": keywords})
        return self._send_json(HTTPStatus.ACCEPTED, {"job_id": job_id, "keywords": keywords})

    def _trend_signals(self, query: dict) -> None:
        limit = _int((query.get("limit") or [60])[0], 60, 1, 200)
        with connect() as conn:
            if query.get("keyword"):
                rows = conn.execute(
                    "SELECT * FROM trend_signals WHERE keyword = ? ORDER BY published_at DESC LIMIT ?",
                    (query["keyword"][0], limit)).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM trend_signals ORDER BY published_at DESC LIMIT ?", (limit,)).fetchall()
        return self._send_json(HTTPStatus.OK, [dict(r) for r in rows])

    def _momentum(self) -> None:
        with connect() as conn:
            keywords = [r["keyword"] for r in conn.execute(
                "SELECT DISTINCT keyword FROM trend_signals")]
            result = []
            for keyword in keywords:
                signals = [dict(r) for r in conn.execute(
                    "SELECT * FROM trend_signals WHERE keyword = ?", (keyword,))]
                score = research.momentum(keyword, signals)
                score["top_headline"] = signals[0]["headline"] if signals else None
                score["last_fetched"] = signals[0]["fetched_at"] if signals else None
                result.append(score)
        return self._send_json(HTTPStatus.OK, sorted(result, key=lambda r: -r["score"]))

    def _trends_overview(self) -> None:
        with connect() as conn:
            seeds = [dict(r) for r in conn.execute("SELECT * FROM trend_seeds ORDER BY id")]
            for seed in seeds:
                seed["signal_count"] = conn.execute(
                    "SELECT COUNT(*) FROM trend_signals WHERE keyword = ?", (seed["keyword"],)).fetchone()[0]
            signals = [dict(r) for r in conn.execute(
                "SELECT * FROM trend_signals ORDER BY published_at DESC LIMIT 40")]
            last_job = conn.execute(
                "SELECT * FROM jobs WHERE kind = 'research' ORDER BY id DESC LIMIT 1").fetchone()
        return self._send_json(HTTPStatus.OK, {
            "seeds": seeds,
            "signals": signals,
            "last_job": jobs._serialise(last_job) if last_job else None,
            "sources": [name for name, _ in research.FEEDS],
            "note": "Headlines come from public RSS search feeds. Open a link to read the source.",
        })

    # ----- competitors -----
    def _list_competitors(self) -> None:
        with connect() as conn:
            competitors = []
            for row in conn.execute("SELECT * FROM competitors ORDER BY id DESC"):
                competitor = dict(row)
                obs = [dict(r) for r in conn.execute(
                    "SELECT * FROM competitor_observations WHERE competitor_id = ? "
                    "ORDER BY observed_on DESC", (row["id"],))]
                competitor["observations"] = obs
                competitor["latest"] = obs[0] if obs else None
                competitors.append(competitor)
        return self._send_json(HTTPStatus.OK, competitors)

    def _create_competitor(self) -> None:
        body = self._read_json()
        name = clean_text(body.get("name"), 120)
        if not name:
            raise ValueError("Competitor name is required.")
        with connect() as conn:
            cursor = conn.execute(
                "INSERT INTO competitors (name, handle, platform, url, notes) VALUES (?, ?, ?, ?, ?)",
                (name, clean_text(body.get("handle"), 80),
                 clean_text(body.get("platform"), 30) or "instagram",
                 clean_text(body.get("url"), 500), clean_text(body.get("notes"), 1000)),
            )
            log_activity(conn, f"Competitor added: {name}")
            row = conn.execute("SELECT * FROM competitors WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return self._send_json(HTTPStatus.CREATED, {**dict(row), "observations": [], "latest": None})

    def _competitor(self, competitor_id: int, method: str) -> None:
        with connect() as conn:
            row = conn.execute("SELECT * FROM competitors WHERE id = ?", (competitor_id,)).fetchone()
            if row is None:
                raise LookupError("Competitor not found.")
            if method == "PUT":
                body = self._read_json()
                conn.execute(
                    "UPDATE competitors SET name=?, handle=?, platform=?, url=?, notes=? WHERE id=?",
                    (clean_text(body.get("name", row["name"]), 120),
                     clean_text(body.get("handle", row["handle"]), 80),
                     clean_text(body.get("platform", row["platform"]), 30),
                     clean_text(body.get("url", row["url"]), 500),
                     clean_text(body.get("notes", row["notes"]), 1000), competitor_id),
                )
            elif method == "DELETE":
                conn.execute("DELETE FROM competitors WHERE id = ?", (competitor_id,))
                return self._send_json(HTTPStatus.OK, {"deleted": competitor_id})
            row = conn.execute("SELECT * FROM competitors WHERE id = ?", (competitor_id,)).fetchone()
            obs = [dict(r) for r in conn.execute(
                "SELECT * FROM competitor_observations WHERE competitor_id = ? ORDER BY observed_on DESC",
                (competitor_id,))]
        return self._send_json(HTTPStatus.OK, {**dict(row), "observations": obs,
                                               "latest": obs[0] if obs else None})

    def _observations(self, competitor_id: int, method: str) -> None:
        with connect() as conn:
            if conn.execute("SELECT 1 FROM competitors WHERE id = ?", (competitor_id,)).fetchone() is None:
                raise LookupError("Competitor not found.")
            if method == "GET":
                rows = [dict(r) for r in conn.execute(
                    "SELECT * FROM competitor_observations WHERE competitor_id = ? ORDER BY observed_on DESC",
                    (competitor_id,))]
                return self._send_json(HTTPStatus.OK, rows)
            if method == "POST":
                body = self._read_json()
                conn.execute(
                    "INSERT INTO competitor_observations (competitor_id, observed_on, posts_last_30d, "
                    "reels_share, avg_engagement, price_band, keywords, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (competitor_id,
                     clean_text(body.get("observed_on"), 20) or datetime.now().date().isoformat(),
                     _int(body.get("posts_last_30d"), 0, 0, 5000),
                     _int(body.get("reels_share"), 0, 0, 100),
                     _int(body.get("avg_engagement"), 0, 0, 10 ** 8),
                     clean_text(body.get("price_band"), 80),
                     clean_text(body.get("keywords"), 500),
                     clean_text(body.get("notes"), 1000)),
                )
                log_activity(conn, f"Observation logged for competitor #{competitor_id}.")
                rows = [dict(r) for r in conn.execute(
                    "SELECT * FROM competitor_observations WHERE competitor_id = ? ORDER BY observed_on DESC",
                    (competitor_id,))]
                return self._send_json(HTTPStatus.CREATED, rows)
        return self._error(HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed.")

    def _competitor_analysis(self) -> None:
        with connect() as conn:
            brand = dict(conn.execute("SELECT * FROM brand_profile WHERE id = 1").fetchone() or {})
            products = [dict(r) for r in conn.execute("SELECT * FROM products")]
            competitors = []
            for row in conn.execute("SELECT * FROM competitors ORDER BY id"):
                competitor = dict(row)
                competitor["observations"] = [dict(r) for r in conn.execute(
                    "SELECT * FROM competitor_observations WHERE competitor_id = ? "
                    "ORDER BY observed_on DESC", (row["id"],))]
                competitors.append(competitor)
        return self._send_json(HTTPStatus.OK, competitor_agent.analyse(brand, products, competitors))

    # ----- campaigns & items -----
    def _list_campaigns(self) -> None:
        with connect() as conn:
            campaigns = []
            for row in conn.execute("SELECT * FROM campaigns ORDER BY id DESC"):
                campaign = dict(row)
                stats = conn.execute(
                    "SELECT status, COUNT(*) AS n FROM content_items WHERE campaign_id = ? GROUP BY status",
                    (row["id"],)).fetchall()
                campaign["items"] = sum(s["n"] for s in stats)
                campaign["published"] = sum(s["n"] for s in stats if s["status"] == "published")
                campaigns.append(campaign)
        return self._send_json(HTTPStatus.OK, campaigns)

    def _create_campaign(self) -> None:
        body = self._read_json()
        name = clean_text(body.get("name"), 150)
        if not name:
            raise ValueError("Campaign name is required.")
        with connect() as conn:
            cursor = conn.execute(
                "INSERT INTO campaigns (name, objective, audience, status, starts_on, ends_on, notes) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (name, clean_text(body.get("objective"), 1000),
                 clean_text(body.get("audience"), 500),
                 clean_text(body.get("status"), 20) or "planned",
                 clean_text(body.get("starts_on"), 20), clean_text(body.get("ends_on"), 20),
                 clean_text(body.get("notes"), 1000)),
            )
            log_activity(conn, f"Campaign created: {name}")
            row = conn.execute("SELECT * FROM campaigns WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return self._send_json(HTTPStatus.CREATED, {**dict(row), "items": 0, "published": 0})

    def _campaign(self, campaign_id: int, method: str) -> None:
        with connect() as conn:
            row = conn.execute("SELECT * FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()
            if row is None:
                raise LookupError("Campaign not found.")
            if method == "PUT":
                body = self._read_json()
                conn.execute(
                    "UPDATE campaigns SET name=?, objective=?, audience=?, status=?, starts_on=?, "
                    "ends_on=?, notes=? WHERE id=?",
                    (clean_text(body.get("name", row["name"]), 150),
                     clean_text(body.get("objective", row["objective"]), 1000),
                     clean_text(body.get("audience", row["audience"]), 500),
                     clean_text(body.get("status", row["status"]), 20),
                     clean_text(body.get("starts_on", row["starts_on"]), 20),
                     clean_text(body.get("ends_on", row["ends_on"]), 20),
                     clean_text(body.get("notes", row["notes"]), 1000), campaign_id),
                )
                row = conn.execute("SELECT * FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()
                conn.commit()
            elif method == "DELETE":
                conn.execute("DELETE FROM campaigns WHERE id = ?", (campaign_id,))
                return self._send_json(HTTPStatus.OK, {"deleted": campaign_id})
            items = _items(conn, "WHERE ci.campaign_id = ? ORDER BY ci.id DESC", (campaign_id,))
        return self._send_json(HTTPStatus.OK, {**dict(row), "items_detail": items})

    def _list_items(self, query: dict) -> None:
        clauses, params = [], []
        if query.get("status"):
            status = query["status"][0]
            if status not in ITEM_STATUSES:
                raise ValueError("Unknown status filter.")
            clauses.append("ci.status = ?")
            params.append(status)
        if query.get("campaign_id"):
            clauses.append("ci.campaign_id = ?")
            params.append(_int(query["campaign_id"][0]))
        if query.get("product_id"):
            clauses.append("ci.product_id = ?")
            params.append(_int(query["product_id"][0]))
        if query.get("has_asset") == ["1"]:
            clauses.append("ci.asset_id IS NOT NULL")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        limit = _int((query.get("limit") or [100])[0], 100, 1, 300)
        with connect() as conn:
            return self._send_json(HTTPStatus.OK, _items(
                conn, f"{where} ORDER BY ci.id DESC LIMIT {limit}", tuple(params)))

    def _create_item(self) -> None:
        body = self._read_json()
        with connect() as conn:
            brand = dict(conn.execute("SELECT * FROM brand_profile WHERE id = 1").fetchone() or {})
            script = None
            if body.get("idea_id"):
                idea = conn.execute("SELECT * FROM ideas WHERE id = ?", (_int(body["idea_id"]),)).fetchone()
                if idea is None:
                    raise LookupError("Idea not found.")
                idea = dict(idea)
                script_row = conn.execute(
                    "SELECT * FROM scripts WHERE idea_id = ? ORDER BY id DESC LIMIT 1", (idea["id"],)
                ).fetchone()
                if script_row is None:
                    raise ValueError("Generate a script for this idea before sending it to production.")
                script = _script_json(script_row)
                title = clean_text(body.get("title"), 200) or script["title"] or idea["title"]
                product_id = idea["product_id"]
                platform = idea["platform"]
            else:
                title = clean_text(body.get("title"), 200)
                if not title:
                    raise ValueError("A content item needs a title.")
                product_id = _int(body.get("product_id")) or None
                platform = (body.get("platform") or "instagram").lower()
            cursor = conn.execute(
                "INSERT INTO content_items (campaign_id, product_id, idea_id, script_id, title, format, "
                "platform, status, caption, hashtags) VALUES (?, ?, ?, ?, ?, ?, ?, 'draft', ?, ?)",
                (_int(body.get("campaign_id")) or None, product_id,
                 _int(body.get("idea_id")) or None, script["id"] if script else None,
                 title[:200], (body.get("format") or "reel").lower(), platform,
                 script["caption"] if script else clean_text(body.get("caption"), 8000),
                 script["hashtags"] if script else clean_text(body.get("hashtags"), 1000)),
            )
            item_id = int(cursor.lastrowid)
            log_activity(conn, f"Content item #{item_id} created: {title[:80]}")
            item = _get_item(conn, item_id)
        return self._send_json(HTTPStatus.CREATED, item)

    def _item(self, item_id: int, method: str) -> None:
        with connect() as conn:
            if method == "GET":
                item = _get_item(conn, item_id)
                if item.get("script_id"):
                    script = conn.execute("SELECT * FROM scripts WHERE id = ?",
                                          (item["script_id"],)).fetchone()
                    item["script"] = _script_json(script) if script else None
                if item.get("asset_id"):
                    asset = conn.execute("SELECT * FROM assets WHERE id = ?",
                                         (item["asset_id"],)).fetchone()
                    item["asset"] = dict(asset) if asset else None
                return self._send_json(HTTPStatus.OK, item)
            _get_item(conn, item_id)
            if method == "PUT":
                body = self._read_json()
                fields, params = [], []
                for key, limit in (("title", 200), ("caption", 8000), ("hashtags", 1000),
                                   ("format", 20), ("platform", 20)):
                    if key in body:
                        fields.append(f"{key} = ?")
                        params.append(clean_text(body.get(key), limit))
                if "campaign_id" in body:
                    fields.append("campaign_id = ?")
                    params.append(_int(body.get("campaign_id")) or None)
                if fields:
                    conn.execute(f"UPDATE content_items SET {', '.join(fields)} WHERE id = ?",
                                 tuple(params) + (item_id,))
                return self._send_json(HTTPStatus.OK, _get_item(conn, item_id))
            if method == "DELETE":
                conn.execute("DELETE FROM content_items WHERE id = ?", (item_id,))
                log_activity(conn, f"Content item #{item_id} deleted.")
                return self._send_json(HTTPStatus.OK, {"deleted": item_id})
        return self._error(HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed.")

    def _item_action(self, item_id: int) -> None:
        body = self._read_json()
        action = clean_text(body.get("action"), 30)
        if action not in TRANSITIONS:
            raise ValueError("Unknown action. Use submit, approve, request_changes, schedule, publish, "
                             "archive or restore.")
        allowed, target = TRANSITIONS[action]
        with connect() as conn:
            item = _get_item(conn, item_id)
            if item["status"] not in allowed:
                raise ValueError(
                    f"Cannot {action.replace('_', ' ')} an item that is {item['status'].replace('_', ' ')}.")
            note = clean_text(body.get("note"), 1000)
            if action in ("approve", "publish") and item.get("script_id") and not body.get("force"):
                script_row = conn.execute("SELECT * FROM scripts WHERE id = ?",
                                          (item["script_id"],)).fetchone()
                if script_row:
                    qc = _script_json(script_row)["qc"]
                    if qc and not qc.get("passed", True):
                        raise ValueError("Quality control has blocking issues: "
                                         + qc.get("summary", "") +
                                         " Fix them, or resend with force to override.")
            updates = {"status": target}
            extra_fields = []
            extra_params = []
            if action == "schedule":
                when = clean_text(body.get("scheduled_for"), 40)
                if not when:
                    raise ValueError("Pick a date and time before scheduling.")
                extra_fields.append("scheduled_for = ?")
                extra_params.append(when)
            if action == "publish":
                extra_fields.append("published_at = datetime('now')")
                extra_fields.append("external_url = ?")
                extra_params.append(clean_text(body.get("external_url"), 600))
            if action == "approve":
                extra_fields.append("approved_at = datetime('now')")
            if note:
                extra_fields.append("review_note = ?")
                extra_params.append(note)
            assignments = ", ".join([f"status = ?"] + extra_fields)
            conn.execute(f"UPDATE content_items SET {assignments} WHERE id = ?",
                         tuple([target] + extra_params + [item_id]))
            log_activity(conn, f"Item #{item_id} “{item['title'][:50]}” → {target.replace('_', ' ')}"
                          + (f" ({note[:60]})" if note else ""))
            updated = _get_item(conn, item_id)
        return self._send_json(HTTPStatus.OK, updated)

    def _render_item(self, item_id: int) -> None:
        with connect() as conn:
            item = _get_item(conn, item_id)
        if not item.get("script_id"):
            raise ValueError("This item has no script yet, so there is nothing to render.")
        job_id = jobs.create("render", {"content_item_id": item_id})
        return self._send_json(HTTPStatus.ACCEPTED, {"job_id": job_id, "item_id": item_id})

    def _approvals(self) -> None:
        with connect() as conn:
            queue = _items(conn, "WHERE ci.status IN ('in_review','changes_requested') ORDER BY ci.id", ())
            recent = _items(conn, "WHERE ci.status IN ('approved','scheduled') "
                                  "ORDER BY ci.approved_at DESC LIMIT 8", ())
            counts = {row["status"]: row["n"] for row in conn.execute(
                "SELECT status, COUNT(*) AS n FROM content_items GROUP BY status")}
        return self._send_json(HTTPStatus.OK, {"queue": queue, "recently_approved": recent, "counts": counts})

    def _library(self, query: dict) -> None:
        clauses = ["ci.asset_id IS NOT NULL"]
        params: list = []
        if query.get("format"):
            clauses.append("ci.format = ?")
            params.append(query["format"][0])
        if query.get("q"):
            clauses.append("(ci.title LIKE ? OR ci.caption LIKE ?)")
            needle = f"%{query['q'][0][:60]}%"
            params.extend([needle, needle])
        with connect() as conn:
            items = _items(conn, f"WHERE {' AND '.join(clauses)} ORDER BY ci.id DESC LIMIT 200", tuple(params))
            total = conn.execute("SELECT COUNT(*) FROM assets").fetchone()[0]
            storage = conn.execute("SELECT COALESCE(SUM(size_bytes),0) FROM assets").fetchone()[0]
        return self._send_json(HTTPStatus.OK, {"items": items, "asset_count": total,
                                               "storage_bytes": storage})

    def _delete_asset(self, asset_id: int) -> None:
        with connect() as conn:
            row = conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
            if row is None:
                raise LookupError("Asset not found.")
            conn.execute("UPDATE content_items SET asset_id = NULL WHERE asset_id = ?", (asset_id,))
            conn.execute("DELETE FROM assets WHERE id = ?", (asset_id,))
        (RENDER_DIR / row["stored_name"]).unlink(missing_ok=True)
        (THUMB_DIR / f"asset_{asset_id}.jpg").unlink(missing_ok=True)
        with connect() as conn:
            log_activity(conn, f"Asset #{asset_id} deleted.")
        return self._send_json(HTTPStatus.OK, {"deleted": asset_id})

    # ----- static UI -----
    def _serve_ui(self, path: str) -> None:
        """Serve the built single-page app, falling back to index.html."""
        index = UI_DIR / "index.html"
        if not index.is_file():
            return self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {
                "error": "The interface is not built yet. Run `npm run build` inside frontend/."})
        root = UI_DIR.resolve()
        rel = path.lstrip("/")
        if rel:
            candidate = (root / rel).resolve()
            if root in candidate.parents and candidate.is_file():
                mime = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
                cache = "public, max-age=31536000, immutable" if rel.startswith("assets/") else "no-cache"
                return self._send_file(candidate, mime, cache=cache)
            if Path(rel).suffix:
                return self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found."})
        return self._send_file(index, "text/html; charset=utf-8", cache="no-cache")

    # ----- binary streaming -----
    def _send_file(self, path: Path, mime: str, cache: str = "private, max-age=600") -> None:
        """Serve a file, honouring Range so <video> can seek."""
        size = path.stat().st_size
        range_header = self.headers.get("Range")
        start, end = 0, size - 1
        status = HTTPStatus.OK
        if range_header:
            match = re.match(r"bytes=(\d*)-(\d*)", range_header.strip())
            if match:
                if match.group(1):
                    start = int(match.group(1))
                if match.group(2):
                    end = min(int(match.group(2)), size - 1)
                if start > end or start >= size:
                    self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                status = HTTPStatus.PARTIAL_CONTENT
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", cache)
        if status == HTTPStatus.PARTIAL_CONTENT:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with path.open("rb") as handle:
            handle.seek(start)
            remaining = length
            while remaining > 0:
                chunk = handle.read(min(65536, remaining))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return
                remaining -= len(chunk)

    def _serve_asset(self, asset_id: int, thumb: bool) -> None:
        with connect() as conn:
            row = conn.execute("SELECT * FROM assets WHERE id = ?", (asset_id,)).fetchone()
        if row is None:
            raise LookupError("Asset not found.")
        if thumb:
            path = THUMB_DIR / f"asset_{asset_id}.jpg"
            if path.is_file():
                return self._send_file(path, "image/jpeg")
            if row["kind"] == "image":
                return self._send_file(RENDER_DIR / row["stored_name"], row["mime"] or "image/jpeg")
            raise LookupError("No thumbnail for this asset.")
        path = RENDER_DIR / row["stored_name"]
        if not path.is_file() or RENDER_DIR.resolve() not in path.resolve().parents:
            raise LookupError("Asset file missing.")
        self._send_file(path, row["mime"] or mimetypes.guess_type(path.name)[0] or "application/octet-stream")

    # ----- performance -----
    def _list_performance(self) -> None:
        with connect() as conn:
            rows = [dict(r) for r in conn.execute(
                "SELECT pf.*, ci.title, ci.format, ci.platform FROM performance pf "
                "JOIN content_items ci ON ci.id = pf.content_item_id ORDER BY pf.id DESC")]
        return self._send_json(HTTPStatus.OK, rows)

    def _create_performance(self) -> None:
        body = self._read_json()
        item_id = _int(body.get("content_item_id"))
        with connect() as conn:
            item = _get_item(conn, item_id)
            if item["status"] != "published":
                raise ValueError("Record performance only for published items.")
            cursor = conn.execute(
                "INSERT INTO performance (content_item_id, measured_on, impressions, reach, likes, comments, "
                "saves, shares, follows) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (item_id, clean_text(body.get("measured_on"), 20) or datetime.now().date().isoformat(),
                 _int(body.get("impressions"), 0, 0, 10 ** 9), _int(body.get("reach"), 0, 0, 10 ** 9),
                 _int(body.get("likes"), 0, 0, 10 ** 9), _int(body.get("comments"), 0, 0, 10 ** 9),
                 _int(body.get("saves"), 0, 0, 10 ** 9), _int(body.get("shares"), 0, 0, 10 ** 9),
                 _int(body.get("follows"), 0, 0, 10 ** 9)),
            )
            log_activity(conn, f"Performance logged for “{item['title'][:50]}”.")
            row = conn.execute("SELECT * FROM performance WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return self._send_json(HTTPStatus.CREATED, dict(row))


def main() -> None:
    init_db()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"AI Content Department backend {VERSION} on http://{HOST}:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
