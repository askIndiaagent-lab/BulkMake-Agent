"""Local API for the AI Content Department. Standard library HTTP server + SQLite.

Endpoints:
  GET  /api/health
  GET  /api/hardware
  GET  /api/settings/zero-cost        POST /api/settings/zero-cost
  GET  /api/brand                     PUT  /api/brand
  GET  /api/products                  POST /api/products
  GET  /api/products/{id}             PUT  /api/products/{id}     DELETE /api/products/{id}
  POST /api/products/{id}/images      (raw image body, ?filename=...)
  GET  /api/products/images/{image_id}
  GET  /api/activity
"""
import json
import mimetypes
import re
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import hardware
from .db import UPLOAD_DIR, connect, init_db

HOST = "127.0.0.1"
PORT = 8787
MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_JSON_BYTES = 256 * 1024

# Magic-byte signatures for accepted image types (content is checked, not just the extension).
IMAGE_SIGNATURES = {
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/webp": (),  # checked specially below (RIFF....WEBP)
}
EXT_FOR_MIME = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}

SAFE_TEXT_FIELDS = ("name", "sku", "category", "price", "description", "notes")
BRAND_FIELDS = ("brand_name", "positioning", "tone", "prohibited_claims")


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


def log_activity(conn, message: str) -> None:
    conn.execute("INSERT INTO activity_log (message) VALUES (?)", (message,))


def zero_cost_enabled(conn) -> bool:
    row = conn.execute("SELECT value FROM settings WHERE key = 'zero_cost_mode'").fetchone()
    return (row["value"] if row else "on") == "on"


class Handler(BaseHTTPRequestHandler):
    server_version = "ACD-Local/0.1"

    # ----- helpers -----
    def _send_json(self, status: int, payload) -> None:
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

    def log_message(self, format, *args):  # keep the console quiet
        return

    # ----- dispatch -----
    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def _dispatch(self, method: str) -> None:
        path, query = self._route()
        try:
            if path == "/api/health" and method == "GET":
                return self._send_json(HTTPStatus.OK, {"status": "ok"})
            if path == "/api/hardware" and method == "GET":
                return self._send_json(HTTPStatus.OK, hardware.detect())
            if path == "/api/settings/zero-cost":
                return self._zero_cost(method)
            if path == "/api/brand":
                return self._brand(method)
            if path == "/api/activity" and method == "GET":
                return self._activity()
            if path == "/api/products" and method == "GET":
                return self._list_products()
            if path == "/api/products" and method == "POST":
                return self._create_product()
            m = re.fullmatch(r"/api/products/(\d+)", path)
            if m:
                return self._product(int(m.group(1)), method)
            m = re.fullmatch(r"/api/products/(\d+)/images", path)
            if m and method == "POST":
                return self._upload_image(int(m.group(1)), query)
            m = re.fullmatch(r"/api/products/images/(\d+)", path)
            if m and method == "GET":
                return self._serve_image(int(m.group(1)))
            return self._error(HTTPStatus.NOT_FOUND, "Not found.")
        except ValueError as exc:
            return self._error(HTTPStatus.BAD_REQUEST, str(exc))
        except LookupError as exc:
            return self._error(HTTPStatus.NOT_FOUND, str(exc))

    # ----- settings -----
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
                values = {k: clean_text(body.get(k), 2000) for k in BRAND_FIELDS}
                conn.execute(
                    "UPDATE brand_profile SET brand_name=?, positioning=?, tone=?, "
                    "prohibited_claims=?, updated_at=datetime('now') WHERE id = 1",
                    tuple(values[k] for k in BRAND_FIELDS),
                )
                log_activity(conn, "Brand profile saved.")
                return self._send_json(HTTPStatus.OK, values)
        return self._error(HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed.")

    def _activity(self) -> None:
        with connect() as conn:
            rows = conn.execute(
                "SELECT message, created_at FROM activity_log ORDER BY id DESC LIMIT 20"
            ).fetchall()
            return self._send_json(HTTPStatus.OK, [dict(r) for r in rows])

    # ----- products -----
    def _product_payload(self, body: dict) -> dict:
        values = {k: clean_text(body.get(k), 2000) for k in SAFE_TEXT_FIELDS}
        if not values["name"]:
            raise ValueError("Product name is required.")
        if len(values["name"]) > 150:
            raise ValueError("Product name is too long.")
        return values

    def _list_products(self) -> None:
        with connect() as conn:
            products = [dict(r) for r in conn.execute(
                "SELECT * FROM products ORDER BY id DESC").fetchall()]
            images = conn.execute(
                "SELECT id, product_id, original_name, size_bytes FROM product_images ORDER BY id"
            ).fetchall()
            by_product: dict[int, list] = {}
            for img in images:
                by_product.setdefault(img["product_id"], []).append(
                    {"id": img["id"], "original_name": img["original_name"],
                     "size_bytes": img["size_bytes"]})
            for p in products:
                p["images"] = by_product.get(p["id"], [])
            return self._send_json(HTTPStatus.OK, products)

    def _get_product(self, conn, product_id: int) -> dict:
        row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if row is None:
            raise LookupError("Product not found.")
        product = dict(row)
        product["images"] = [dict(r) for r in conn.execute(
            "SELECT id, original_name, mime_type, size_bytes FROM product_images "
            "WHERE product_id = ? ORDER BY id", (product_id,)).fetchall()]
        return product

    def _create_product(self) -> None:
        values = self._product_payload(self._read_json())
        with connect() as conn:
            cur = conn.execute(
                "INSERT INTO products (name, sku, category, price, description, notes) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                tuple(values[k] for k in SAFE_TEXT_FIELDS),
            )
            log_activity(conn, f"Product added: {values['name']}")
            return self._send_json(HTTPStatus.CREATED, self._get_product(conn, cur.lastrowid))

    def _product(self, product_id: int, method: str) -> None:
        with connect() as conn:
            if method == "GET":
                return self._send_json(HTTPStatus.OK, self._get_product(conn, product_id))
            if method == "PUT":
                self._get_product(conn, product_id)
                values = self._product_payload(self._read_json())
                conn.execute(
                    "UPDATE products SET name=?, sku=?, category=?, price=?, description=?, notes=? "
                    "WHERE id = ?",
                    tuple(values[k] for k in SAFE_TEXT_FIELDS) + (product_id,),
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
            cur = conn.execute(
                "INSERT INTO product_images (product_id, stored_name, original_name, mime_type, size_bytes) "
                "VALUES (?, ?, ?, ?, ?)",
                (product_id, stored, original, mime, len(data)),
            )
            log_activity(conn, f"Image uploaded for product #{product_id}: {original}")
            return self._send_json(HTTPStatus.CREATED, {"id": cur.lastrowid,
                                                        "original_name": original,
                                                        "mime_type": mime,
                                                        "size_bytes": len(data)})

    def _serve_image(self, image_id: int) -> None:
        with connect() as conn:
            row = conn.execute("SELECT * FROM product_images WHERE id = ?", (image_id,)).fetchone()
        if row is None:
            raise LookupError("Image not found.")
        path = UPLOAD_DIR / row["stored_name"]
        if not path.is_file() or UPLOAD_DIR.resolve() not in path.resolve().parents:
            raise LookupError("Image file missing.")
        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mimetypes.types_map.get(path.suffix, row["mime_type"]))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "private, max-age=3600")
        self.end_headers()
        self.wfile.write(data)


def main() -> None:
    init_db()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"AI Content Department backend on http://{HOST}:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
