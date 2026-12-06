import { useEffect, useState } from "react";
import { api, BackboneStatus, bytes, EngineStatus, Hardware, Job, Library, ModelCatalog, ZeroCost, label, when } from "../api";

export default function Settings() {
  const [hardware, setHardware] = useState<Hardware | null>(null);
  const [zero, setZero] = useState<ZeroCost | null>(null);
  const [engines, setEngines] = useState<EngineStatus | null>(null);
  const [catalog, setCatalog] = useState<ModelCatalog | null>(null);
  const [library, setLibrary] = useState<Library | null>(null);
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [backbone, setBackbone] = useState<BackboneStatus | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.hardware().then(setHardware).catch((e: Error) => setError(e.message));
    api.zeroCost().then(setZero).catch((e: Error) => setError(e.message));
    api.engines().then(setEngines).catch((e: Error) => setError(e.message));
    api.models().then(setCatalog).catch((e: Error) => setError(e.message));
    api.library().then(setLibrary).catch((e: Error) => setError(e.message));
    api.jobs({ limit: 10 }).then(setJobs).catch(() => setJobs([]));
    api.backbone().then(setBackbone).catch(() => setBackbone(null));
  }, []);

  async function toggleZeroCost(enabled: boolean) {
    if (!enabled && !window.confirm(
      "Turn off Zero-Cost Mode? The firewall exists to keep billing at ₹0. Only turn it off if you understand the cost risk.",
    )) return;
    setBusy(true);
    try {
      setZero(await api.setZeroCost(enabled));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const recommended = catalog?.models.find((m) => m.id === catalog.recommended) ?? null;
  const fitModels = catalog?.models.filter((m) => m.fits) ?? [];

  return (
    <>
      <h1 className="page-title">Settings</h1>
      <p className="page-sub">Hardware, engines, cost protection and storage on this computer.</p>
      {error && <div className="notice error">{error}</div>}

      <div className="grid cols-2" style={{ marginBottom: 16 }}>
        <div className="card">
          <h2>Zero-Cost Firewall</h2>
          <p className="muted" style={{ marginTop: 0 }}>
            Blocks paid AI APIs and cloud inference. No automatic provider switching or paid fallback exists.
            If local inference is unavailable, the job stops with a message — nothing is sent anywhere.
          </p>
          {zero && (
            <>
              <div className="row" style={{ marginBottom: 12 }}>
                <span className={`pill ${zero.enabled ? "on" : "off"}`}>{zero.enabled ? "Enabled" : "Disabled"}</span>
                <span className="muted">Paid providers configured: {zero.paid_providers_configured}</span>
              </div>
              <button className="btn ghost" disabled={busy} onClick={() => toggleZeroCost(!zero.enabled)}>
                {zero.enabled ? "Turn off Zero-Cost Mode…" : "Turn on Zero-Cost Mode"}
              </button>
            </>
          )}
        </div>

        <div className="card">
          <h2>Engines</h2>
          {engines ? (
            <dl className="kv">
              <dt>Copy</dt>
              <dd>{engines.creative.name}<div className="muted small">{engines.creative.description}</div></dd>
              <dt>Media</dt>
              <dd>
                {engines.media.available ? `FFmpeg ${engines.media.version ?? ""}` : "Unavailable"}
                <div className="muted small">{engines.media.reason}</div>
              </dd>
              <dt>Local model</dt>
              <dd>
                {engines.model.available ? engines.model.name : "Not installed"}
                <div className="muted small">{engines.model.reason}</div>
              </dd>
              <dt>Trend sources</dt><dd>{engines.trend_sources.join(", ")}</dd>
            </dl>
          ) : <p className="muted">Checking…</p>}
        </div>
      </div>

      <div className="card" style={{ marginBottom: 16 }}>
        <h2>Backbone repositories</h2>
        <p className="muted" style={{ marginTop: 0 }}>
          The six projects this studio was designed around, and what each one contributes. Only Colibri is
          executed here — it runs as a separate local process. The rest are design references: their licences
          (AGPL-3.0, extra commercial terms, non-commercial style docs) do not allow shipping their code.
        </p>
        {backbone ? (
          <>
            {backbone.repos.map((repo) => (
              <details key={repo.id} className="backbone-item" style={{ padding: "10px 0", borderTop: "1px solid var(--line, #e5e2dd)" }}>
                <summary style={{ cursor: "pointer" }}>
                  <strong>{repo.repo}</strong>{" "}
                  <span className={`pill ${repo.decision === "dependency" ? (repo.in_this_build ? "on" : "wait") : "off"}`}>
                    {repo.decision === "dependency" && !repo.in_this_build ? "Installed? not running" : repo.decision_label}
                  </span>{" "}
                  <span className="muted small">{repo.role} · {repo.licence}</span>
                </summary>
                <p className="small" style={{ marginBottom: 6 }}>{repo.how_used}</p>
                {repo.borrowed.length > 0 && (
                  <ul className="list small" style={{ marginTop: 0 }}>
                    {repo.borrowed.map((b) => <li key={b}><span className="muted">{b}</span></li>)}
                  </ul>
                )}
                {repo.runtime && (
                  <p className="muted small" style={{ marginBottom: 0 }}>
                    Engine: {repo.runtime.available ? `running at ${repo.runtime.base_url}` : `not answering at ${repo.runtime.base_url}`}
                    {". "}{repo.runtime.detail}
                  </p>
                )}
                <p className="small" style={{ marginBottom: 0 }}>
                  <a className="link" href={repo.url} target="_blank" rel="noreferrer noopener">Open repository</a>
                </p>
              </details>
            ))}
            <p className="muted small" style={{ marginTop: 10, marginBottom: 0 }}>{backbone.note}</p>
          </>
        ) : <p className="muted">Reading engine status…</p>}
      </div>

      <div className="grid cols-2" style={{ marginBottom: 16 }}>
        <div className="card">
          <h2>Local writing model</h2>
          {!catalog ? <p className="muted">Detecting hardware…</p> : (
            <>
              <p className="muted" style={{ marginTop: 0 }}>{catalog.note}</p>
              {recommended ? (
                <div className="model-card">
                  <div className="row" style={{ justifyContent: "space-between" }}>
                    <strong>{recommended.name}</strong>
                    <span className={`pill ${recommended.fits ? "on" : "off"}`}>{recommended.fits ? "Fits this PC" : "Too large"}</span>
                  </div>
                  <dl className="kv small">
                    <dt>Download</dt><dd>{recommended.download_gb} GB</dd>
                    <dt>Needs</dt><dd>{recommended.ram_gb} GB RAM{recommended.vram_gb ? `, ${recommended.vram_gb} GB VRAM` : " (CPU only)"}</dd>
                    <dt>Quality</dt><dd>{recommended.quality}</dd>
                    <dt>Best for</dt><dd>{recommended.use}</dd>
                    <dt>Licence</dt><dd>{recommended.license}</dd>
                  </dl>
                  <p className="muted small">{recommended.reason}</p>
                  <p className="muted small" style={{ marginBottom: 0 }}>
                    Download it yourself from the model page, then place the <code>.gguf</code> file in{" "}
                    <code>{hardware ? `${hardware.disk.path}/models` : "backend/data/models"}</code> and restart the app.
                    This app never downloads models silently.
                  </p>
                </div>
              ) : <p className="muted">No recommendation available.</p>}

              {fitModels.length > 1 && (
                <details style={{ marginTop: 12 }}>
                  <summary className="muted">All models that fit this computer ({fitModels.length})</summary>
                  <table className="table" style={{ marginTop: 8 }}>
                    <thead><tr><th>Model</th><th>Size</th><th>RAM</th><th>Quality</th><th>Licence</th></tr></thead>
                    <tbody>
                      {fitModels.map((m) => (
                        <tr key={m.id}>
                          <td><a className="link" href={m.source} target="_blank" rel="noreferrer noopener">{m.name}</a></td>
                          <td>{m.download_gb} GB</td><td>{m.ram_gb} GB</td><td>{m.quality}</td><td>{m.license}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </details>
              )}

              {catalog.side_models.length > 0 && (
                <details style={{ marginTop: 8 }}>
                  <summary className="muted">Optional helper models (not installed)</summary>
                  <ul className="list" style={{ marginTop: 8 }}>
                    {catalog.side_models.map((m) => (
                      <li key={m.id}>
                        <div><strong>{m.name}</strong><div className="muted small">{m.use} · {m.download_gb} GB · {m.license}</div>
                          {m.warning && <div className="muted small">{m.warning}</div>}</div>
                      </li>
                    ))}
                  </ul>
                </details>
              )}
            </>
          )}
        </div>

        <div className="card">
          <h2>Hardware</h2>
          {hardware ? (
            <dl className="kv">
              <dt>OS</dt><dd>{hardware.os} ({hardware.architecture})</dd>
              <dt>CPU</dt><dd>{hardware.cpu.name ?? "Unknown"} · {hardware.cpu.logical_cores ?? "?"} threads</dd>
              <dt>RAM</dt><dd>{hardware.ram_gb ? `${hardware.ram_gb} GB` : "Unknown"}</dd>
              <dt>GPU</dt><dd>{hardware.gpu_detected
                ? hardware.gpus.map((g) => `${g.name}${g.vram_mb ? ` (${g.vram_mb} MB VRAM)` : ""}`).join(", ")
                : "Not detected"}</dd>
              <dt>Disk</dt><dd>{hardware.disk.free_gb} GB free of {hardware.disk.total_gb} GB</dd>
              <dt>Data folder</dt><dd className="mono small">{hardware.disk.path}</dd>
              <dt>Media storage</dt><dd>{library ? `${library.asset_count} files · ${bytes(library.storage_bytes)}` : "…"}</dd>
            </dl>
          ) : <p className="muted">Checking hardware…</p>}
          {hardware && <p className="muted small" style={{ marginBottom: 0 }}>{hardware.note}</p>}
        </div>
      </div>

      <div className="card">
        <h2>Recent jobs</h2>
        {jobs === null ? <p className="muted">Loading…</p> : jobs.length === 0 ? (
          <p className="muted">No background jobs have run yet.</p>
        ) : (
          <table className="table">
            <thead><tr><th>Job</th><th>Kind</th><th>Status</th><th>Message</th><th>Updated</th></tr></thead>
            <tbody>
              {jobs.map((j) => (
                <tr key={j.id}>
                  <td>#{j.id}</td>
                  <td>{label(j.kind)}</td>
                  <td><span className={`pill ${j.status === "succeeded" ? "on" : j.status === "failed" ? "off" : "wait"}`}>{label(j.status)}</span></td>
                  <td className="muted">{j.message || "—"}</td>
                  <td className="muted">{when(j.updated_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </>
  );
}
