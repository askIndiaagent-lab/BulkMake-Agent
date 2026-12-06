import { useEffect, useState } from "react";
import { api, Overview } from "../api";
import { StatusPill } from "../ui";
import type { PageId } from "../App";

export default function Dashboard({ onNavigate }: { onNavigate: (p: PageId) => void }) {
  const [data, setData] = useState<Overview | null>(null);
  const [zero, setZero] = useState<boolean | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.overview().then(setData).catch((e: Error) => setError(e.message));
    api.zeroCost().then((z) => setZero(z.enabled)).catch(() => setZero(null));
  }, []);

  const c = data?.counts;
  const perf = data?.performance;

  return (
    <>
      <h1 className="page-title">Dashboard</h1>
      <p className="page-sub">
        {data ? `${data.brand.brand_name || "Your brand"} · everything runs on this computer.` : "Your creative department at a glance."}
      </p>
      {error && <div className="notice error">Could not reach the local backend: {error}</div>}

      <div className="grid cols-4" style={{ marginBottom: 16 }}>
        <button className="card stat-card" onClick={() => onNavigate("products")}>
          <div className="stat-value">{c?.products ?? "—"}</div>
          <div className="stat-label">Products</div>
          <div className="muted small">{c ? `${c.product_images} photos` : "Loading…"}</div>
        </button>
        <button className="card stat-card" onClick={() => onNavigate("ideas")}>
          <div className="stat-value">{c?.ideas ?? "—"}</div>
          <div className="stat-label">Ideas</div>
          <div className="muted small">{c ? `${c.drafts} not in production` : "Loading…"}</div>
        </button>
        <button className="card stat-card" onClick={() => onNavigate("approvals")}>
          <div className="stat-value">{c?.approvals ?? "—"}</div>
          <div className="stat-label">Awaiting approval</div>
          <div className="muted small">Nothing publishes without you</div>
        </button>
        <button className="card stat-card" onClick={() => onNavigate("library")}>
          <div className="stat-value">{c?.assets ?? "—"}</div>
          <div className="stat-label">Rendered files</div>
          <div className="muted small">{c ? `${c.published} published` : "Loading…"}</div>
        </button>
      </div>

      <div className="grid cols-2" style={{ marginBottom: 16 }}>
        <div className="card">
          <h2>Setup readiness</h2>
          {data ? (
            <ul className="checks">
              {data.readiness.map((r) => (
                <li key={r.id}>
                  <span className={`dot ${r.ok ? "ok" : "no"}`} />
                  <div>
                    <strong>{r.label}</strong>
                    <div className="muted small">{r.hint}</div>
                  </div>
                </li>
              ))}
            </ul>
          ) : <p className="muted">Checking…</p>}
          {data && data.next_actions.length > 0 && (
            <>
              <h2 style={{ marginTop: 16 }}>Next up</h2>
              <ul className="list">
                {data.next_actions.map((a, i) => (
                  <li key={i}>
                    <div><strong>{a.title}</strong><div className="muted small">{a.why}</div></div>
                    <button className="link" onClick={() => onNavigate(a.page as PageId)}>Open</button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>

        <div className="card">
          <h2>This computer</h2>
          {data ? (
            <dl className="kv">
              <dt>Copy engine</dt><dd>{data.engines.creative.name} — {data.engines.creative.description}</dd>
              <dt>Media engine</dt>
              <dd>{data.engines.media.available ? `FFmpeg ${data.engines.media.version ?? ""}` : "Unavailable"}</dd>
              <dt>Local model</dt><dd>{data.engines.model.available ? data.engines.model.name : "Not installed"}</dd>
              <dt>Zero-Cost Mode</dt>
              <dd>
                <span className={`pill ${zero ? "on" : "off"}`}>{zero === null ? "…" : zero ? "On" : "Off"}</span>
              </dd>
            </dl>
          ) : <p className="muted">Checking…</p>}
          {data && !data.engines.model.available && (
            <p className="muted small">Copy comes from the deterministic rules engine. Install a GGUF model in Settings to add a second engine.</p>
          )}
          <div className="row" style={{ marginTop: 12 }}>
            <button className="btn ghost" onClick={() => onNavigate("settings")}>Settings</button>
            <button className="btn ghost" onClick={() => onNavigate("brand")}>Brand Brain</button>
          </div>
        </div>
      </div>

      <div className="grid cols-2">
        <div className="card">
          <h2>Recent content</h2>
          {!data ? <p className="muted">Loading…</p> : data.recent_items.length === 0 ? (
            <p className="muted">Nothing in the pipeline yet. Generate an idea, then send it to production.</p>
          ) : (
            <ul className="list">
              {data.recent_items.slice(0, 6).map((i) => (
                <li key={i.id}>
                  <button className="bare" onClick={() => onNavigate("studio")} style={{ textAlign: "left" }}>
                    <strong>{i.title}</strong>
                    <div className="muted small">{i.campaign_name ?? "No campaign"} · {i.product_name ?? "No product"}</div>
                  </button>
                  <StatusPill status={i.status} />
                </li>
              ))}
            </ul>
          )}
          <div className="row" style={{ marginTop: 12 }}>
            <button className="btn" onClick={() => onNavigate("ideas")}>Generate ideas</button>
            <button className="btn ghost" onClick={() => onNavigate("studio")}>Open studio</button>
          </div>
        </div>

        <div className="card">
          <h2>Activity</h2>
          {!data ? <p className="muted">Loading…</p> : data.activity.length === 0 ? (
            <p className="muted">No activity recorded yet.</p>
          ) : (
            <ul className="activity">
              {data.activity.slice(0, 8).map((a, i) => (
                <li key={i}>{a.message}<time>{a.created_at}</time></li>
              ))}
            </ul>
          )}
          <h2 style={{ marginTop: 16 }}>Performance</h2>
          {!perf || perf.entries === 0 ? (
            <p className="muted">No published metrics recorded yet.</p>
          ) : (
            <div className="row" style={{ flexWrap: "wrap", gap: 18 }}>
              <div><div className="stat-value small-value">{perf.reach.toLocaleString("en-IN")}</div><div className="stat-label">Reach</div></div>
              <div><div className="stat-value small-value">{perf.interactions.toLocaleString("en-IN")}</div><div className="stat-label">Interactions</div></div>
              <div><div className="stat-value small-value">{perf.engagement_rate}%</div><div className="stat-label">Engagement</div></div>
            </div>
          )}
          <div className="row" style={{ marginTop: 12 }}>
            <button className="link" onClick={() => onNavigate("performance")}>Open performance</button>
          </div>
        </div>
      </div>
    </>
  );
}

