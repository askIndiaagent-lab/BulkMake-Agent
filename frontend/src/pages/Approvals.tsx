import { useEffect, useState } from "react";
import { api, Approvals as ApprovalsData, ContentItem, label, when } from "../api";
import { StatusPill } from "../ui";

export default function Approvals() {
  const [data, setData] = useState<ApprovalsData | null>(null);
  const [error, setError] = useState("");

  const load = () => api.approvals().then(setData).catch((e: Error) => setError(e.message));
  useEffect(() => { void load(); }, []);

  return (
    <>
      <h1 className="page-title">Approval Queue</h1>
      <p className="page-sub">Everything waiting on your judgement. Nothing publishes without this step.</p>
      {error && <div className="notice error">{error}</div>}

      {data === null ? <p className="muted">Loading…</p> : (
        <>
          <div className="grid cols-3" style={{ marginBottom: 18 }}>
            <div className="card">
              <div className="stat-value">{data.queue.length}</div>
              <div className="stat-label">Waiting for review</div>
            </div>
            <div className="card">
              <div className="stat-value">{data.recently_approved.length}</div>
              <div className="stat-label">Approved or scheduled</div>
            </div>
            <div className="card">
              <div className="stat-value">{data.counts.published ?? 0}</div>
              <div className="stat-label">Published so far</div>
            </div>
          </div>

          {data.queue.length === 0 ? (
            <div className="card empty">
              <h3>Queue is clear</h3>
              <p>Send a content item for approval from the Production Studio.</p>
            </div>
          ) : (
            <div className="stack">
              {data.queue.map((item) => <ReviewCard key={item.id} item={item} onChanged={load} />)}
            </div>
          )}

          <h2 style={{ marginTop: 28 }}>Recently approved</h2>
          {data.recently_approved.length === 0 ? (
            <p className="muted">Nothing approved yet.</p>
          ) : (
            <ul className="list card">
              {data.recently_approved.map((i) => (
                <li key={i.id}>
                  <span>{i.title} <span className="muted">· {label(i.format)}</span></span>
                  <span className="row"><StatusPill status={i.status} />
                    <span className="muted">{i.approved_at ? when(i.approved_at) : ""}</span></span>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </>
  );
}

function ReviewCard({ item, onChanged }: { item: ContentItem; onChanged: () => Promise<void> }) {
  const [note, setNote] = useState(item.review_note);
  const [when_, setWhen] = useState(item.scheduled_for || "");
  const [url, setUrl] = useState(item.external_url || "");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [force, setForce] = useState(false);

  async function act(action: string) {
    setBusy(true); setNotice(null);
    try {
      await api.itemAction(item.id, action, {
        note: note || undefined,
        scheduled_for: action === "schedule" ? when_ : undefined,
        external_url: action === "publish" ? url : undefined,
        force: force || undefined,
      });
      setNotice({ kind: "ok", text: `${label(action)} applied.` });
      setForce(false);
      await onChanged();
    } catch (e) { setNotice({ kind: "error", text: (e as Error).message }); }
    finally { setBusy(false); }
  }

  const qc = item.qc;

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: "space-between", marginBottom: 10, flexWrap: "wrap" }}>
        <div>
          <div className="row" style={{ marginBottom: 4 }}>
            <strong>{item.title}</strong>
            <StatusPill status={item.status} />
            <span className="pill">{label(item.format)} · {label(item.platform)}</span>
          </div>
          <div className="muted">{item.product_name ?? "No product"} · {item.campaign_name ?? "No campaign"}</div>
        </div>
        {item.asset_url && <a className="link" href={item.asset_url} target="_blank" rel="noreferrer noopener">Open rendered file</a>}
      </div>

      {notice && <div className={`notice ${notice.kind}`}>{notice.text}</div>}

      <div className="grid cols-2">
        <div>
          {item.asset_url && (
            item.asset_kind === "video"
              ? <video className="asset-preview" src={item.asset_url} controls poster={item.thumb_url ?? undefined} />
              : <img className="asset-preview" src={item.asset_url} alt={item.title} />
          )}
          {!item.asset_url && (
            <div className="thumb" style={{ height: 220 }}>No rendered file yet — render it in Production Studio.</div>
          )}
        </div>
        <div>
          <h2>Caption</h2>
          <p style={{ whiteSpace: "pre-wrap", marginTop: 0 }}>{item.caption || <span className="muted">No caption.</span>}</p>
          {item.hashtags && <p className="muted">{item.hashtags}</p>}

          <h2 style={{ marginTop: 16 }}>Quality control</h2>
          {qc ? (
            <>
              <div className="row" style={{ marginBottom: 6 }}>
                <span className={`pill ${qc.passed ? "on" : "off"}`}>{qc.passed ? "Passed" : `${qc.blocking} blocking`}</span>
                <span className="muted">{qc.summary}</span>
              </div>
              {!qc.passed && (
                <label className="row muted" style={{ marginBottom: 8 }}>
                  <input type="checkbox" checked={force} onChange={(e) => setForce(e.target.checked)} />
                  Override blocking checks for this approval
                </label>
              )}
            </>
          ) : <p className="muted">No QC record for this item.</p>}

          <div className="field" style={{ marginTop: 12 }}>
            <label>Reviewer note</label>
            <textarea className="textarea" value={note} onChange={(e) => setNote(e.target.value)}
              placeholder="What should change, or why this is approved" />
          </div>

          <div className="row" style={{ flexWrap: "wrap", marginBottom: 10 }}>
            <button className="btn" onClick={() => act("approve")} disabled={busy}>Approve</button>
            <button className="btn ghost" onClick={() => act("request_changes")} disabled={busy}>Request changes</button>
          </div>

          {item.status === "approved" && (
            <div className="field">
              <label>Schedule for</label>
              <div className="row">
                <input className="input" type="datetime-local" value={when_} onChange={(e) => setWhen(e.target.value)} />
                <button className="btn ghost" onClick={() => act("schedule")} disabled={busy || !when_}>Schedule</button>
              </div>
            </div>
          )}

          {(item.status === "scheduled" || item.status === "approved") && (
            <div className="field">
              <label>Published post URL (optional)</label>
              <div className="row">
                <input className="input" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://instagram.com/p/…" />
                <button className="btn ghost" onClick={() => act("publish")} disabled={busy}>Mark published</button>
              </div>
            </div>
          )}

          <button className="link" onClick={() => act("archive")} disabled={busy} style={{ marginTop: 8 }}>Archive instead</button>
        </div>
      </div>
    </div>
  );
}
