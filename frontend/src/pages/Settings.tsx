import { useEffect, useState } from "react";
import { api, Hardware, ZeroCost } from "../api";

export default function Settings() {
  const [hardware, setHardware] = useState<Hardware | null>(null);
  const [zero, setZero] = useState<ZeroCost | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.hardware().then(setHardware).catch((e: Error) => setError(e.message));
    api.zeroCost().then(setZero).catch((e: Error) => setError(e.message));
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

  return (
    <>
      <h1 className="page-title">Settings</h1>
      <p className="page-sub">Hardware, cost protection and storage on this computer.</p>
      {error && <div className="notice error">{error}</div>}

      <div className="grid cols-2">
        <div className="card">
          <h2>Zero-Cost Firewall</h2>
          <p className="muted" style={{ marginTop: 0 }}>
            Blocks paid AI APIs and cloud inference. No automatic provider switching or paid fallback exists.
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
          <h2>Hardware</h2>
          {hardware ? (
            <dl className="kv">
              <dt>OS</dt><dd>{hardware.os} ({hardware.architecture})</dd>
              <dt>CPU</dt><dd>{hardware.cpu.name ?? "Unknown"}</dd>
              <dt>Threads</dt><dd>{hardware.cpu.logical_cores ?? "Unknown"}</dd>
              <dt>RAM</dt><dd>{hardware.ram_gb ? `${hardware.ram_gb} GB` : "Unknown"}</dd>
              <dt>GPU</dt><dd>{hardware.gpu_detected
                ? hardware.gpus.map((g) => `${g.name}${g.vram_mb ? ` (${g.vram_mb} MB VRAM)` : ""}`).join(", ")
                : "Not detected"}</dd>
              <dt>Disk</dt><dd>{hardware.disk.free_gb} GB free of {hardware.disk.total_gb} GB</dd>
              <dt>Data folder</dt><dd className="muted">{hardware.disk.path}</dd>
            </dl>
          ) : <p className="muted">Checking hardware…</p>}
          {hardware && <p className="muted" style={{ marginBottom: 0 }}>{hardware.note}</p>}
        </div>
      </div>
    </>
  );
}
