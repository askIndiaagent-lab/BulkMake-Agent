import { FormEvent, useEffect, useState } from "react";
import { api, Competitor, CompetitorAnalysis } from "../api";

const EMPTY = { name: "", handle: "", platform: "instagram", url: "", notes: "" };

export default function Competitors() {
  const [rows, setRows] = useState<Competitor[] | null>(null);
  const [analysis, setAnalysis] = useState<CompetitorAnalysis | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () =>
    Promise.all([api.competitors(), api.competitorAnalysis()])
      .then(([c, a]) => { setRows(c); setAnalysis(a); })
      .catch((e: Error) => setError(e.message));

  useEffect(() => { void load(); }, []);

  async function add(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      await api.createCompetitor(form);
      setForm(EMPTY);
      await load();
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  const set = (k: keyof typeof EMPTY) => (ev: { target: { value: string } }) =>
    setForm({ ...form, [k]: ev.target.value });

  return (
    <>
      <h1 className="page-title">Competitors</h1>
      <p className="page-sub">Manual observations of rival jewellery accounts, turned into content gaps.</p>
      {error && <div className="notice error">{error}</div>}

      <div className="grid cols-2" style={{ marginBottom: 16 }}>
        <form className="card" onSubmit={add}>
          <h2>Track an account</h2>
          <div className="field"><label>Name *</label>
            <input className="input" value={form.name} onChange={set("name")} required maxLength={120} /></div>
          <div className="grid cols-2">
            <div className="field"><label>Handle</label>
              <input className="input" value={form.handle} onChange={set("handle")} placeholder="@handle" /></div>
            <div className="field"><label>Platform</label>
              <select className="select" value={form.platform} onChange={set("platform")}>
                {["instagram", "youtube", "facebook", "whatsapp"].map((p) => <option key={p} value={p}>{p}</option>)}
              </select></div>
          </div>
          <div className="field"><label>Profile URL</label>
            <input className="input" value={form.url} onChange={set("url")} placeholder="https://…" /></div>
          <div className="field"><label>Notes</label>
            <textarea className="textarea" value={form.notes} onChange={set("notes")} /></div>
          <button className="btn" disabled={busy || !form.name.trim()}>Add competitor</button>
          <p className="muted" style={{ marginBottom: 0 }}>Nothing is scraped. You enter what you can see yourself.</p>
        </form>

        <div className="card">
          <h2>Content gaps</h2>
          {!analysis || analysis.measured === 0 ? (
            <p className="muted">Log at least one observation to compare keywords and price bands.</p>
          ) : (
            <>
              <dl className="kv">
                <dt>Accounts tracked</dt><dd>{analysis.tracked}</dd>
                <dt>With observations</dt><dd>{analysis.measured}</dd>
              </dl>
              {analysis.insights.map((text, i) => <div key={i} className="notice warn" style={{ marginTop: 10 }}>{text}</div>)}
              <h2 style={{ marginTop: 16 }}>Keywords nobody covers</h2>
              {analysis.gaps.length === 0 ? (
                <p className="muted">Every observed keyword is already used by someone you track.</p>
              ) : (
                <div className="row" style={{ flexWrap: "wrap" }}>
                  {analysis.gaps.map((g) => (
                    <span key={g.keyword} className="pill">{g.keyword} · {g.competitors}</span>
                  ))}
                </div>
              )}
              <h2 style={{ marginTop: 16 }}>Price bands</h2>
              <div className="row" style={{ flexWrap: "wrap" }}>
                {analysis.price_bands.map((b) => (
                  <span key={b.band} className="pill">{b.band} · {b.competitors}</span>
                ))}
              </div>
            </>
          )}
        </div>
      </div>

      {rows === null ? <p className="muted">Loading…</p> : rows.length === 0 ? (
        <div className="card empty"><h3>No competitors tracked</h3><p>Add one above to start comparing.</p></div>
      ) : (
        <div className="stack">
          {rows.map((c) => <CompetitorCard key={c.id} competitor={c} onChanged={load} />)}
        </div>
      )}
    </>
  );
}

function CompetitorCard({ competitor, onChanged }: { competitor: Competitor; onChanged: () => Promise<void> }) {
  const [open, setOpen] = useState(false);
  const [obs, setObs] = useState({
    observed_on: new Date().toISOString().slice(0, 10),
    posts_last_30d: "", reels_share: "", avg_engagement: "",
    price_band: "", keywords: "", notes: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function addObservation(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      await api.addObservation(competitor.id, {
        observed_on: obs.observed_on,
        posts_last_30d: Number(obs.posts_last_30d) || 0,
        reels_share: Number(obs.reels_share) || 0,
        avg_engagement: Number(obs.avg_engagement) || 0,
        price_band: obs.price_band,
        keywords: obs.keywords,
        notes: obs.notes,
      });
      setObs({ ...obs, posts_last_30d: "", reels_share: "", avg_engagement: "", keywords: "", notes: "" });
      await onChanged();
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  async function remove() {
    if (!window.confirm(`Stop tracking “${competitor.name}” and delete its observations?`)) return;
    await api.deleteCompetitor(competitor.id);
    await onChanged();
  }

  const latest = competitor.latest;

  return (
    <div className="card">
      <div className="toolbar" style={{ margin: 0 }}>
        <button className="bare" onClick={() => setOpen(!open)} style={{ textAlign: "left" }}>
          <div className="row" style={{ marginBottom: 4 }}>
            <strong>{competitor.name}</strong>
            <span className="pill">{competitor.platform}</span>
            {competitor.handle && <span className="muted">{competitor.handle}</span>}
          </div>
          <div className="muted">
            {latest
              ? `${latest.posts_last_30d} posts/30d · ${latest.reels_share}% reels · engagement ${latest.avg_engagement} · ${latest.price_band || "no price band"}`
              : "No observations yet"}
          </div>
        </button>
        <div className="row">
          {competitor.url && <a className="link" href={competitor.url} target="_blank" rel="noreferrer noopener">Open profile</a>}
          <button className="btn ghost" onClick={() => setOpen(!open)}>{open ? "Close" : "Log observation"}</button>
        </div>
      </div>

      {open && (
        <div style={{ marginTop: 16 }}>
          {error && <div className="notice error">{error}</div>}
          <form onSubmit={addObservation}>
            <div className="grid cols-3">
              <div className="field"><label>Observed on</label>
                <input className="input" type="date" value={obs.observed_on}
                  onChange={(e) => setObs({ ...obs, observed_on: e.target.value })} /></div>
              <div className="field"><label>Posts in last 30 days</label>
                <input className="input" type="number" min={0} value={obs.posts_last_30d}
                  onChange={(e) => setObs({ ...obs, posts_last_30d: e.target.value })} /></div>
              <div className="field"><label>Reels share (%)</label>
                <input className="input" type="number" min={0} max={100} value={obs.reels_share}
                  onChange={(e) => setObs({ ...obs, reels_share: e.target.value })} /></div>
              <div className="field"><label>Avg engagement</label>
                <input className="input" type="number" min={0} value={obs.avg_engagement}
                  onChange={(e) => setObs({ ...obs, avg_engagement: e.target.value })} /></div>
              <div className="field"><label>Price band</label>
                <input className="input" value={obs.price_band} placeholder="₹500–₹1,500"
                  onChange={(e) => setObs({ ...obs, price_band: e.target.value })} /></div>
              <div className="field"><label>Keywords</label>
                <input className="input" value={obs.keywords} placeholder="comma,separated"
                  onChange={(e) => setObs({ ...obs, keywords: e.target.value })} /></div>
            </div>
            <div className="field"><label>Notes</label>
              <textarea className="textarea" value={obs.notes}
                onChange={(e) => setObs({ ...obs, notes: e.target.value })} /></div>
            <div className="row">
              <button className="btn" disabled={busy}>{busy ? "Saving…" : "Save observation"}</button>
              <button type="button" className="btn danger" onClick={remove}>Stop tracking</button>
            </div>
          </form>

          {competitor.observations.length > 0 && (
            <>
              <h2 style={{ marginTop: 20 }}>Observation history</h2>
              <table className="table">
                <thead>
                  <tr><th>Date</th><th>Posts</th><th>Reels %</th><th>Engagement</th><th>Price</th><th>Keywords</th><th>Notes</th></tr>
                </thead>
                <tbody>
                  {competitor.observations.map((o) => (
                    <tr key={o.id}>
                      <td>{o.observed_on}</td>
                      <td>{o.posts_last_30d}</td>
                      <td>{o.reels_share}</td>
                      <td>{o.avg_engagement}</td>
                      <td>{o.price_band || "—"}</td>
                      <td className="muted">{o.keywords || "—"}</td>
                      <td className="muted">{o.notes || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}
        </div>
      )}
    </div>
  );
}
