import { useEffect, useState } from "react";
import { api, ContentItem, Script, label, when } from "../api";
import { JobLine, QcPanel, StatusPill, useJob } from "../ui";

const FILTERS = ["", "draft", "in_review", "changes_requested", "approved", "scheduled", "published", "archived"];

export default function Studio() {
  const [items, setItems] = useState<ContentItem[] | null>(null);
  const [filter, setFilter] = useState("");
  const [openId, setOpenId] = useState<number | null>(null);
  const [error, setError] = useState("");

  const load = () =>
    api.items({ status: filter || undefined })
      .then(setItems)
      .catch((e: Error) => setError(e.message));

  useEffect(() => { void load(); }, [filter]);

  return (
    <>
      <h1 className="page-title">Production Studio</h1>
      <p className="page-sub">Edit the script, run quality checks, then render the Reel or still on this computer.</p>
      {error && <div className="notice error">{error}</div>}

      <div className="toolbar">
        <div className="row">
          <select className="select" value={filter} onChange={(e) => setFilter(e.target.value)}>
            {FILTERS.map((f) => <option key={f || "all"} value={f}>{f ? label(f) : "All statuses"}</option>)}
          </select>
        </div>
        <span className="muted">{items ? `${items.length} item${items.length === 1 ? "" : "s"}` : "Loading…"}</span>
      </div>

      {items === null ? <p className="muted">Loading…</p> : items.length === 0 ? (
        <div className="card empty">
          <h3>Nothing in production</h3>
          <p>Send an idea with a script to production from the Ideas page.</p>
        </div>
      ) : (
        <div className="stack">
          {items.map((item) => (
            <ItemCard key={item.id} item={item} open={openId === item.id}
              onToggle={() => setOpenId(openId === item.id ? null : item.id)} onChanged={load} />
          ))}
        </div>
      )}
    </>
  );
}

function ItemCard({ item, open, onToggle, onChanged }: {
  item: ContentItem; open: boolean; onToggle: () => void; onChanged: () => Promise<void>;
}) {
  const [script, setScript] = useState<Script | null>(null);
  const [draft, setDraft] = useState<{ caption: string; hashtags: string; voiceover: string;
    scenes: { index: number; role: string; text: string; duration: number; motion: string }[] } | null>(null);
  const [jobId, setJobId] = useState<number | null>(null);
  const { job } = useJob(jobId);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  useEffect(() => {
    if (!open || !item.script_id) return;
    api.script(item.script_id).then((s) => {
      setScript(s);
      setDraft({ caption: s.caption, hashtags: s.hashtags, voiceover: s.voiceover,
        scenes: s.scenes.map((x) => ({ ...x })) });
    }).catch((e: Error) => setNotice({ kind: "error", text: e.message }));
  }, [open, item.script_id]);

  useEffect(() => {
    if (job?.status === "succeeded") {
      void onChanged();
      setJobId(null);
    }
    if (job?.status === "failed") setJobId(null);
  }, [job?.status]);

  async function saveScript() {
    if (!draft || !item.script_id) return;
    setBusy(true); setNotice(null);
    try {
      const saved = await api.updateScript(item.script_id, draft);
      setScript(saved);
      setNotice({ kind: "ok", text: "Script saved and re-checked." });
      await onChanged();
    } catch (e) { setNotice({ kind: "error", text: (e as Error).message }); }
    finally { setBusy(false); }
  }

  async function review() {
    if (!item.script_id) return;
    setBusy(true); setNotice(null);
    try {
      const saved = await api.reviewScript(item.script_id);
      setScript(saved);
      await onChanged();
    } catch (e) { setNotice({ kind: "error", text: (e as Error).message }); }
    finally { setBusy(false); }
  }

  async function render() {
    setBusy(true); setNotice(null);
    try {
      const { job_id } = await api.renderItem(item.id);
      setJobId(job_id);
    } catch (e) { setNotice({ kind: "error", text: (e as Error).message }); }
    finally { setBusy(false); }
  }

  async function submit() {
    setBusy(true); setNotice(null);
    try {
      await api.itemAction(item.id, "submit");
      setNotice({ kind: "ok", text: "Sent to the approval queue." });
      await onChanged();
    } catch (e) { setNotice({ kind: "error", text: (e as Error).message }); }
    finally { setBusy(false); }
  }

  async function remove() {
    if (!window.confirm(`Delete content item “${item.title}”? The rendered file is kept in the Content Library.`)) return;
    await api.deleteItem(item.id);
    await onChanged();
  }

  const setScene = (i: number, patch: Partial<{ text: string; role: string; duration: number; motion: string }>) => {
    if (!draft) return;
    setDraft({ ...draft, scenes: draft.scenes.map((s, idx) => idx === i ? { ...s, ...patch } : s) });
  };

  const totalSeconds = draft ? draft.scenes.reduce((sum, s) => sum + (Number(s.duration) || 0), 0) : 0;

  return (
    <div className="card">
      <div className="toolbar" style={{ margin: 0 }}>
        <button className="bare" onClick={onToggle} style={{ textAlign: "left" }}>
          <div className="row" style={{ marginBottom: 4 }}>
            <strong>{item.title}</strong>
            <StatusPill status={item.status} />
            <span className="pill">{label(item.format)}</span>
            <span className="pill">{label(item.platform)}</span>
          </div>
          <div className="muted">
            {item.product_name ?? "No product"} · {item.campaign_name ?? "No campaign"}
            {item.asset_id ? " · rendered" : " · not rendered"}
          </div>
        </button>
        <div className="row">
          {item.asset_url && <a className="link" href={item.asset_url} target="_blank" rel="noreferrer noopener">Open file</a>}
          <button className="btn ghost" onClick={onToggle}>{open ? "Close" : "Open"}</button>
        </div>
      </div>

      {open && (
        <div style={{ marginTop: 16 }}>
          {notice && <div className={`notice ${notice.kind}`}>{notice.text}</div>}
          <div className="grid cols-2">
            <div>
              <h2>Script</h2>
              {draft ? (
                <>
                  <div className="field">
                    <label>Caption</label>
                    <textarea className="textarea" value={draft.caption}
                      onChange={(e) => setDraft({ ...draft, caption: e.target.value })} />
                  </div>
                  <div className="field">
                    <label>Hashtags</label>
                    <input className="input" value={draft.hashtags}
                      onChange={(e) => setDraft({ ...draft, hashtags: e.target.value })} />
                  </div>
                  <div className="field">
                    <label>Voiceover</label>
                    <textarea className="textarea" value={draft.voiceover}
                      onChange={(e) => setDraft({ ...draft, voiceover: e.target.value })} />
                  </div>
                  <h2 style={{ marginTop: 18 }}>Scenes <span className="muted">· {totalSeconds.toFixed(1)}s total</span></h2>
                  {draft.scenes.map((s, i) => (
                    <div key={s.index} className="scene-edit">
                      <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                        <strong>{i + 1}. {label(s.role)}</strong>
                        <span className="muted">{s.motion}</span>
                      </div>
                      <textarea className="textarea" value={s.text} placeholder="On-screen text (leave empty for none)"
                        onChange={(e) => setScene(i, { text: e.target.value })} />
                      <div className="row" style={{ marginTop: 6 }}>
                        <label className="muted">Seconds</label>
                        <input className="input" type="number" min={0.5} step={0.5} value={s.duration}
                          onChange={(e) => setScene(i, { duration: Number(e.target.value) })} style={{ width: 90 }} />
                        <label className="muted">Motion</label>
                        <input className="input" value={s.motion} placeholder="zoom-in"
                          onChange={(e) => setScene(i, { motion: e.target.value })} style={{ width: 130 }} />
                      </div>
                    </div>
                  ))}
                  <div className="row" style={{ marginTop: 12 }}>
                    <button className="btn" onClick={saveScript} disabled={busy}>Save script</button>
                  </div>
                </>
              ) : item.script_id ? (
                <p className="muted">Loading script…</p>
              ) : (
                <p className="muted">This item has no script attached.</p>
              )}
            </div>

            <div>
              <h2>Quality control</h2>
              <QcPanel qc={script?.qc ?? item.qc} onReview={item.script_id ? review : undefined} reviewBusy={busy} />

              <h2 style={{ marginTop: 20 }}>Render</h2>
              <p className="muted" style={{ marginTop: 0 }}>
                Rendered with the bundled FFmpeg on this machine. Nothing is uploaded.
              </p>
              <div className="row" style={{ flexWrap: "wrap" }}>
                <button className="btn" onClick={render} disabled={busy || !item.script_id || !!jobId}>
                  {item.asset_id ? "Re-render" : "Render asset"}
                </button>
                {(item.status === "draft" || item.status === "changes_requested") && (
                  <button className="btn ghost" onClick={submit} disabled={busy}>Send to approval</button>
                )}
                <button className="btn danger" onClick={remove}>Delete item</button>
              </div>
              <JobLine job={job} />

              {item.asset_url && (
                <div style={{ marginTop: 14 }}>
                  {item.asset_kind === "video" ? (
                    <video className="asset-preview" src={item.asset_url} controls poster={item.thumb_url ?? undefined} />
                  ) : (
                    <img className="asset-preview" src={item.asset_url} alt={item.title} />
                  )}
                  <p className="muted" style={{ marginBottom: 0 }}>
                    {item.asset_width}×{item.asset_height}
                    {item.asset_duration ? ` · ${item.asset_duration}s` : ""}
                  </p>
                </div>
              )}

              {item.review_note && (
                <div className="notice warn" style={{ marginTop: 14 }}>
                  <strong>Reviewer note:</strong> {item.review_note}
                </div>
              )}
              <p className="muted">Updated {when(item.scheduled_for || item.approved_at || item.published_at || null)}</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

