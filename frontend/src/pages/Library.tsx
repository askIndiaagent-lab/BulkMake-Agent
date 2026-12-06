import { useEffect, useState } from "react";
import { api, bytes, ContentItem, label, Library as LibraryData, when } from "../api";
import { StatusPill } from "../ui";

const FORMATS = ["", "reel", "still", "story"];

export default function Library() {
  const [data, setData] = useState<LibraryData | null>(null);
  const [format, setFormat] = useState("");
  const [q, setQ] = useState("");
  const [error, setError] = useState("");

  const load = () =>
    api.library({ format: format || undefined, q: q || undefined })
      .then(setData)
      .catch((e: Error) => setError(e.message));

  useEffect(() => {
    const t = setTimeout(() => { void load(); }, q ? 250 : 0);
    return () => clearTimeout(t);
  }, [format, q]);

  return (
    <>
      <h1 className="page-title">Content Library</h1>
      <p className="page-sub">Every rendered file, kept on this computer.</p>
      {error && <div className="notice error">{error}</div>}

      <div className="toolbar">
        <div className="row">
          <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search title or caption" style={{ width: 260 }} />
          <select className="select" value={format} onChange={(e) => setFormat(e.target.value)}>
            {FORMATS.map((f) => <option key={f || "all"} value={f}>{f ? label(f) : "All formats"}</option>)}
          </select>
        </div>
        <span className="muted">
          {data ? `${data.items.length} rendered · ${data.asset_count} files · ${bytes(data.storage_bytes)}` : "Loading…"}
        </span>
      </div>

      {data === null ? <p className="muted">Loading…</p> : data.items.length === 0 ? (
        <div className="card empty">
          <h3>No rendered content yet</h3>
          <p>Render an item in the Production Studio and it will appear here.</p>
        </div>
      ) : (
        <div className="media-grid">
          {data.items.map((item) => <LibraryCard key={item.id} item={item} onChanged={load} />)}
        </div>
      )}
    </>
  );
}

function LibraryCard({ item, onChanged }: { item: ContentItem; onChanged: () => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);

  async function remove() {
    if (!item.asset_id) return;
    if (!window.confirm("Delete this rendered file? The content item and its script stay.")) return;
    setBusy(true);
    try { await api.deleteAsset(item.asset_id); await onChanged(); }
    finally { setBusy(false); }
  }

  return (
    <div className="card media-card">
      {item.asset_url && (
        item.asset_kind === "video" && !open ? (
          <button className="thumb" onClick={() => setOpen(true)} aria-label={`Play ${item.title}`}>
            {item.thumb_url ? <img src={item.thumb_url} alt="" /> : null}
            <span className="play">▶</span>
          </button>
        ) : item.asset_kind === "video" ? (
          <video className="thumb video" src={item.asset_url} controls autoPlay />
        ) : (
          <a className="thumb" href={item.asset_url} target="_blank" rel="noreferrer noopener">
            <img src={item.asset_url} alt={item.title} />
          </a>
        )
      )}
      <div className="media-body">
        <div className="row" style={{ justifyContent: "space-between", alignItems: "flex-start" }}>
          <strong>{item.title}</strong>
          <StatusPill status={item.status} />
        </div>
        <div className="muted" style={{ fontSize: 13, marginTop: 4 }}>
          {label(item.format)} · {label(item.platform)} · {item.asset_width}×{item.asset_height}
          {item.asset_duration ? ` · ${item.asset_duration}s` : ""}
        </div>
        <div className="muted" style={{ fontSize: 12, marginTop: 2 }}>
          {item.published_at ? `Published ${when(item.published_at)}` : `Created ${when(item.created_at)}`}
        </div>
        <div className="row" style={{ marginTop: 10, flexWrap: "wrap" }}>
          {item.asset_url && <a className="link" href={item.asset_url} download>Download</a>}
          {item.external_url && <a className="link" href={item.external_url} target="_blank" rel="noreferrer noopener">Live post</a>}
          <button className="link danger" onClick={remove} disabled={busy}>Delete file</button>
        </div>
      </div>
    </div>
  );
}
