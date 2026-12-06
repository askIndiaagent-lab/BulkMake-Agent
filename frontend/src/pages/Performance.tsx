import { FormEvent, useEffect, useState } from "react";
import { api, ContentItem, label, PerformanceSummary } from "../api";

export default function Performance() {
  const [summary, setSummary] = useState<PerformanceSummary | null>(null);
  const [published, setPublished] = useState<ContentItem[]>([]);
  const [error, setError] = useState("");

  const load = () =>
    Promise.all([api.performanceSummary(), api.items({ status: "published" })])
      .then(([s, p]) => { setSummary(s); setPublished(p); })
      .catch((e: Error) => setError(e.message));

  useEffect(() => { void load(); }, []);

  const s = summary;
  const empty = !s || s.entries === 0;

  return (
    <>
      <h1 className="page-title">Performance</h1>
      <p className="page-sub">Numbers you copy in from Instagram or YouTube Insights. Nothing is fetched from an ad account.</p>
      {error && <div className="notice error">{error}</div>}

      {empty ? (
        <div className="card empty" style={{ marginBottom: 16 }}>
          <h3>No numbers recorded yet</h3>
          <p>{s?.by_format.length === 0 ? "Publish a piece, then add its real reach and interactions below." : ""}</p>
        </div>
      ) : (
        <>
          <div className="grid cols-4" style={{ marginBottom: 18 }}>
            <Stat label="Reach" value={num(s!.reach)} />
            <Stat label="Impressions" value={num(s!.impressions)} />
            <Stat label="Interactions" value={num(s!.interactions)} />
            <Stat label="Engagement rate" value={`${s!.engagement_rate}%`} note={`${s!.entries} entries`} />
          </div>
          <div className="grid cols-2" style={{ marginBottom: 18 }}>
            <div className="card">
              <h2>By format</h2>
              <table className="table">
                <thead><tr><th>Format</th><th>Entries</th><th>Reach</th><th>Interactions</th><th>Rate</th></tr></thead>
                <tbody>
                  {s!.by_format.map((f) => (
                    <tr key={f.format}>
                      <td>{label(f.format)}</td><td>{f.entries}</td><td>{num(f.reach)}</td>
                      <td>{num(f.interactions)}</td><td>{f.engagement_rate}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="card">
              <h2>Best performer</h2>
              {s!.best ? (
                <>
                  <p style={{ marginTop: 0 }}><strong>{s!.best.title}</strong></p>
                  <dl className="kv">
                    <dt>Interactions</dt><dd>{num(s!.best.interactions)}</dd>
                    <dt>Reach</dt><dd>{num(s!.best.reach)}</dd>
                  </dl>
                </>
              ) : <p className="muted">No data yet.</p>}
              <p className="muted" style={{ marginBottom: 0 }}>Engagement rate is interactions (likes, comments, saves, shares) divided by reach.</p>
            </div>
          </div>
        </>
      )}

      <div className="grid cols-2">
        <EntryForm published={published} onSaved={load} />
        <div className="card">
          <h2>Recorded entries</h2>
          {!s || s.entries_detail.length === 0 ? (
            <p className="muted">Nothing recorded yet.</p>
          ) : (
            <table className="table">
              <thead><tr><th>Date</th><th>Item</th><th>Reach</th><th>Int.</th><th></th></tr></thead>
              <tbody>
                {s.entries_detail.map((e) => (
                  <tr key={e.id}>
                    <td>{e.measured_on}</td>
                    <td>{e.title}<div className="muted" style={{ fontSize: 12 }}>{label(e.format)} · {label(e.platform)}</div></td>
                    <td>{num(e.reach)}</td>
                    <td>{num(e.likes + e.comments + e.saves + e.shares)}</td>
                    <td><button className="link danger" onClick={async () => {
                      if (!window.confirm("Delete this performance entry?")) return;
                      await api.deletePerformance(e.id); await load();
                    }}>Delete</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </>
  );
}

function EntryForm({ published, onSaved }: { published: ContentItem[]; onSaved: () => Promise<void> }) {
  const [form, setForm] = useState({
    content_item_id: "", measured_on: new Date().toISOString().slice(0, 10),
    impressions: "", reach: "", likes: "", comments: "", saves: "", shares: "", follows: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      await api.recordPerformance({
        content_item_id: Number(form.content_item_id),
        measured_on: form.measured_on,
        impressions: Number(form.impressions) || 0,
        reach: Number(form.reach) || 0,
        likes: Number(form.likes) || 0,
        comments: Number(form.comments) || 0,
        saves: Number(form.saves) || 0,
        shares: Number(form.shares) || 0,
        follows: Number(form.follows) || 0,
      });
      setForm({ ...form, content_item_id: "", impressions: "", reach: "", likes: "", comments: "", saves: "", shares: "", follows: "" });
      await onSaved();
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  const set = (k: keyof typeof form) => (ev: { target: { value: string } }) => setForm({ ...form, [k]: ev.target.value });

  return (
    <form className="card" onSubmit={submit}>
      <h2>Add numbers</h2>
      {error && <div className="notice error">{error}</div>}
      <div className="field"><label>Published item</label>
        <select className="select" value={form.content_item_id} onChange={set("content_item_id")} required>
          <option value="">Choose…</option>
          {published.map((i) => <option key={i.id} value={i.id}>{i.title}</option>)}
        </select>
        {published.length === 0 && <p className="muted">No published items yet. Mark one published in the Approval Queue.</p>}
      </div>
      <div className="field"><label>Measured on</label>
        <input className="input" type="date" value={form.measured_on} onChange={set("measured_on")} /></div>
      <div className="grid cols-2">
        {([["impressions", "Impressions"], ["reach", "Reach"], ["likes", "Likes"], ["comments", "Comments"],
          ["saves", "Saves"], ["shares", "Shares"], ["follows", "New follows"]] as const).map(([k, l]) => (
          <div className="field" key={k}><label>{l}</label>
            <input className="input" type="number" min={0} value={form[k]} onChange={set(k)} /></div>
        ))}
      </div>
      <button className="btn" disabled={busy || !form.content_item_id}>{busy ? "Saving…" : "Save entry"}</button>
    </form>
  );
}

function Stat({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="card">
      <div className="stat-value">{value}</div>
      <div className="stat-label">{label}</div>
      {note && <div className="muted" style={{ fontSize: 12 }}>{note}</div>}
    </div>
  );
}

function num(n: number): string {
  return n.toLocaleString("en-IN");
}
