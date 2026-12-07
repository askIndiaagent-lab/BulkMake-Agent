"""Local SQLite storage for the AI Content Department.

Schema version 2 adds the research, creative, campaign, production and
analytics tables. Migrations are additive and idempotent so an existing
Phase 1 database upgrades in place without losing products or brand data.
"""
from __future__ import annotations

import contextlib
import os
import sqlite3
import threading
from pathlib import Path

DATA_DIR = Path(os.environ.get("ACD_DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
DB_PATH = DATA_DIR / "content_department.db"
UPLOAD_DIR = DATA_DIR / "uploads"
RENDER_DIR = DATA_DIR / "renders"
THUMB_DIR = DATA_DIR / "thumbs"

SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS brand_profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    brand_name TEXT NOT NULL DEFAULT '',
    positioning TEXT NOT NULL DEFAULT '',
    tone TEXT NOT NULL DEFAULT '',
    prohibited_claims TEXT NOT NULL DEFAULT '',
    audience TEXT NOT NULL DEFAULT '',
    cta TEXT NOT NULL DEFAULT '',
    hashtags TEXT NOT NULL DEFAULT '',
    colors TEXT NOT NULL DEFAULT '#d4b26a,#17140b,#f4efe3',
    visual_rules TEXT NOT NULL DEFAULT '',
    fidelity_rules TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    sku TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT '',
    price TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    material TEXT NOT NULL DEFAULT '',
    occasion TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS product_images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    stored_name TEXT NOT NULL,
    original_name TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS ideas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
    platform TEXT NOT NULL DEFAULT 'instagram',
    title TEXT NOT NULL,
    hook TEXT NOT NULL DEFAULT '',
    angle TEXT NOT NULL DEFAULT '',
    format TEXT NOT NULL DEFAULT 'reel',
    status TEXT NOT NULL DEFAULT 'draft',
    source TEXT NOT NULL DEFAULT 'local-engine',
    engine TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS scripts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    idea_id INTEGER NOT NULL REFERENCES ideas(id) ON DELETE CASCADE,
    title TEXT NOT NULL DEFAULT '',
    duration_s REAL NOT NULL DEFAULT 0,
    caption TEXT NOT NULL DEFAULT '',
    hashtags TEXT NOT NULL DEFAULT '',
    voiceover TEXT NOT NULL DEFAULT '',
    scenes TEXT NOT NULL DEFAULT '[]',
    qc TEXT NOT NULL DEFAULT '{}',
    engine TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS trend_seeds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS trend_signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword TEXT NOT NULL,
    headline TEXT NOT NULL,
    url TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT '',
    published_at TEXT NOT NULL DEFAULT '',
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(keyword, headline)
);

CREATE TABLE IF NOT EXISTS competitors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    handle TEXT NOT NULL DEFAULT '',
    platform TEXT NOT NULL DEFAULT 'instagram',
    url TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS competitor_observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    competitor_id INTEGER NOT NULL REFERENCES competitors(id) ON DELETE CASCADE,
    observed_on TEXT NOT NULL DEFAULT (date('now')),
    posts_last_30d INTEGER NOT NULL DEFAULT 0,
    reels_share INTEGER NOT NULL DEFAULT 0,
    avg_engagement INTEGER NOT NULL DEFAULT 0,
    price_band TEXT NOT NULL DEFAULT '',
    keywords TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS campaigns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    objective TEXT NOT NULL DEFAULT '',
    audience TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'planned',
    starts_on TEXT NOT NULL DEFAULT '',
    ends_on TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL DEFAULT 'video',
    stored_name TEXT NOT NULL,
    original_name TEXT NOT NULL DEFAULT '',
    mime TEXT NOT NULL DEFAULT '',
    width INTEGER NOT NULL DEFAULT 0,
    height INTEGER NOT NULL DEFAULT 0,
    duration_s REAL NOT NULL DEFAULT 0,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS content_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER REFERENCES campaigns(id) ON DELETE SET NULL,
    product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
    idea_id INTEGER REFERENCES ideas(id) ON DELETE SET NULL,
    script_id INTEGER REFERENCES scripts(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    format TEXT NOT NULL DEFAULT 'reel',
    platform TEXT NOT NULL DEFAULT 'instagram',
    status TEXT NOT NULL DEFAULT 'draft',
    scheduled_for TEXT NOT NULL DEFAULT '',
    caption TEXT NOT NULL DEFAULT '',
    hashtags TEXT NOT NULL DEFAULT '',
    asset_id INTEGER REFERENCES assets(id) ON DELETE SET NULL,
    review_note TEXT NOT NULL DEFAULT '',
    approved_at TEXT NOT NULL DEFAULT '',
    published_at TEXT NOT NULL DEFAULT '',
    external_url TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    progress REAL NOT NULL DEFAULT 0,
    message TEXT NOT NULL DEFAULT '',
    payload TEXT NOT NULL DEFAULT '{}',
    result TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS performance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content_item_id INTEGER NOT NULL REFERENCES content_items(id) ON DELETE CASCADE,
    measured_on TEXT NOT NULL DEFAULT (date('now')),
    impressions INTEGER NOT NULL DEFAULT 0,
    reach INTEGER NOT NULL DEFAULT 0,
    likes INTEGER NOT NULL DEFAULT 0,
    comments INTEGER NOT NULL DEFAULT 0,
    saves INTEGER NOT NULL DEFAULT 0,
    shares INTEGER NOT NULL DEFAULT 0,
    follows INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS activity_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS product_intelligence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    image_id INTEGER REFERENCES product_images(id) ON DELETE SET NULL,
    analysis_json TEXT NOT NULL,
    engine TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_signals_keyword ON trend_signals(keyword);
CREATE INDEX IF NOT EXISTS idx_items_status ON content_items(status);
CREATE INDEX IF NOT EXISTS idx_perf_item ON performance(content_item_id);
"""

SCHEMA_VERSION = 3

# Columns added after the first release, applied to existing databases.
MIGRATIONS = {
    "brand_profile": {
        "audience": "TEXT NOT NULL DEFAULT ''",
        "cta": "TEXT NOT NULL DEFAULT ''",
        "hashtags": "TEXT NOT NULL DEFAULT ''",
        "colors": "TEXT NOT NULL DEFAULT '#d4b26a,#17140b,#f4efe3'",
        "visual_rules": "TEXT NOT NULL DEFAULT ''",
        "fidelity_rules": "TEXT NOT NULL DEFAULT ''",
    },
    "products": {
        "material": "TEXT NOT NULL DEFAULT ''",
        "occasion": "TEXT NOT NULL DEFAULT ''",
    },
}


# The connection open on this request's thread, so a handler can commit its
# transaction before the response is written. Without that ordering a client can
# receive "201 Created" and immediately act on a row no other connection sees yet.
_local = threading.local()


@contextlib.contextmanager
def connect():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    previous = getattr(_local, "conn", None)
    _local.conn = conn
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        _local.conn = previous
        conn.close()


def commit_pending() -> None:
    """Commit the open transaction on this thread, if any. Safe to call often."""
    conn = getattr(_local, "conn", None)
    if conn is not None and conn.in_transaction:
        conn.commit()


def _add_missing_columns(conn: sqlite3.Connection) -> None:
    for table, columns in MIGRATIONS.items():
        existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        for name, declaration in columns.items():
            if name not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {declaration}")


def init_db() -> None:
    for directory in (DATA_DIR, UPLOAD_DIR, RENDER_DIR, THUMB_DIR):
        directory.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        conn.executescript(SCHEMA)
        _add_missing_columns(conn)
        conn.execute("INSERT OR IGNORE INTO schema_migrations (version) VALUES (?)", (SCHEMA_VERSION,))
        conn.execute("INSERT OR IGNORE INTO brand_profile (id) VALUES (1)")
        conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('zero_cost_mode', 'on')")
        conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('local_engine', 'rules-v2')")
