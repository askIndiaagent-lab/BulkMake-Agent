import { FormEvent, useEffect, useState } from "react";
import { api, TrendMomentum, TrendSeed, TrendSignal, when } from "../api";
import { JobLine, useJob } from "../ui";

export default function Trends() {
  const [seeds, setSeeds] = useState<TrendSeed[]>([]);
  const [signals, setSignals] = useState<TrendSignal[]>([]);
  const [momentum, setMomentum] = useState<TrendMomentum[]>([]);
  const [lastFetched, setLastFetched] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [keyword, setKeyword] = useState("");
  const [filter, setFilter] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [jobId, setJobId] = useState<number | null>(null);
  const { job } = useJob(jobId);

  const load = () =>
    api.trends().then((t) => {
      setSeeds(t.seeds);
      setSignals(t.signals);
      setLastFetched(t.last_job?.updated_at ?? null);
      setNote(t.note);
      return api.trendMomentum().then(setMomentum);
    }).catch((e: Error) => setError(e.message));

  useEffect(() => { void load(); }, []);
  useEffect(() => {
    if (job?.status === "succeeded") { void load(); setJobId(null); }
    if (job?.status === "failed") { setError(job.message); setJobId(null); }
  }, [job?.status]);

  async function addSeed(e: FormEvent) {
    e.preventDefault();
    if (!keyword.trim()) return;
    setBusy(true); setError("");
    try {
      await api.addSeed(keyword.trim());
      setKeyword("");
      await load();
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  async function removeSeed(seed: TrendSeed) {
    if (!window.confirm(`Stop tracking “${seed.keyword}”? Its stored headlines are kept.`)) return;
    try { await api.deleteSeed(seed.id); await load(); }
    catch (err) { setError((err as Error).message); }
  }

  async function fetchNow(all: boolean, one?: string) {
    setBusy(true); setError("");
    try {
      const { job_id } = await api.fetchTrends(all ? { all: true } : { keyword: one });
      setJobId(job_id);
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  const visible = filter
    ? signals.filter((s) => s.keyword.toLowerCase() === filter.toLowerCase())
    : signals;

  return (
    <>
      <h1 className="page-title">Trends</h1>
      <p className="page-sub">Keyless public headlines, grouped into keywords you choose to track.</p>
      {error && <div className="notice error">{error}</div>}

      <div className="grid cols-2" style={{ marginBottom: 16 }}>
        <div className="card">
          <h2>Tracked keywords</h2>
          <form className="row" onSubmit={addSeed} style={{ marginBottom: 12 }}>
            <input className="input" value={keyword} onChange={(e) => setKeyword(e.target.value)}
              placeholder="e.g. kundan earrings" maxLength={80} />
            <button className="btn" disabled={busy || !keyword.trim()}>Track</button>
          </form>
          {seeds.length === 0 ? (
            <p className="muted">No keywords yet. Add one, then fetch headlines.</p>
          ) : (
            <ul className="list">
              {seeds.map((seed) => (
                <li key={seed.id}>
                  <span>{seed.keyword} <span className="muted">· {seed.signal_count ?? 0} headlines</span></span>
                  <span className="row">
                    <button className="link" disabled={busy} onClick={() => fetchNow(false, seed.keyword)}>Fetch</button>
                    <button className="link danger" onClick={() => removeSeed(seed)}>Remove</button>
                  </span>
                </li>
              ))}
            </ul>
          )}
          <div className="row" style={{ marginTop: 12 }}>
            <button className="btn ghost" disabled={busy || seeds.length === 0} onClick={() => fetchNow(true)}>
              Fetch all keywords
            </button>
            <span className="muted">Last fetch: {lastFetched ? when(lastFetched) : "never"}</span>
          </div>
          <JobLine job={job} />
        </div>

        <div className="card">
          <h2>How this works</h2>
          <p className="muted" style={{ marginTop: 0 }}>{note}</p>
          <p className="muted">Momentum compares headlines from the last 7 days against the 7 days before. It is a count from public headlines, not a platform API metric.</p>
          <p className="muted" style={{ marginBottom: 0 }}>Sources: Google News, with Bing News as fallback. No key, no account, no cost.</p>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 16 }}>
        <h2>Momentum</h2>
        {momentum.length === 0 ? (
          <p className="muted">Fetch headlines to compute momentum.</p>
        ) : (
          <table className="table">
            <thead>
              <tr><th>Keyword</th><th>Momentum</th><th>Signals</th><th>7d / prior</th><th>Why</th><th>Latest headline</th></tr>
            </thead>
            <tbody>
              {momentum.map((m) => (
                <tr key={m.keyword}>
                  <td><button className="link" onClick={() => setFilter(m.keyword)}>{m.keyword}</button></td>
                  <td><span className={`pill ${m.score >= 60 ? "on" : m.score < 35 ? "off" : "wait"}`}>{m.label} · {m.score}</span></td>
                  <td>{m.signals}</td>
                  <td>{m.fresh_7d} / {m.prior_7d}</td>
                  <td className="muted">{m.explanation}</td>
                  <td className="muted">{m.top_headline ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="toolbar">
        <div className="row">
          <select className="select" value={filter} onChange={(e) => setFilter(e.target.value)}>
            <option value="">All keywords</option>
            {seedKeywords(seeds, signals).map((k) => <option key={k} value={k}>{k}</option>)}
          </select>
        </div>
        <span className="muted">{visible.length} headlines</span>
      </div>

      {visible.length === 0 ? (
        <div className="card empty"><h3>No headlines stored</h3><p>Add a keyword and fetch to fill this list.</p></div>
      ) : (
        <ul className="list card">
          {visible.map((s) => (
            <li key={s.id}>
              <a href={s.url} target="_blank" rel="noreferrer noopener">{s.headline}</a>
              <span className="muted">{s.keyword} · {s.source} · {when(s.published_at)}</span>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function seedKeywords(seeds: TrendSeed[], signals: TrendSignal[]): string[] {
  const set = new Set<string>(seeds.map((s) => s.keyword));
  signals.forEach((s) => set.add(s.keyword));
  return [...set].sort();
}

