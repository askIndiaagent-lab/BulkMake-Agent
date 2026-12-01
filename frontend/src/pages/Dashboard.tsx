import { useEffect, useState } from "react";
import { api, ActivityItem, Hardware, Product, ZeroCost } from "../api";
import type { PageId } from "../App";

export default function Dashboard({ onNavigate }: { onNavigate: (p: PageId) => void }) {
  const [products, setProducts] = useState<Product[] | null>(null);
  const [hardware, setHardware] = useState<Hardware | null>(null);
  const [zero, setZero] = useState<ZeroCost | null>(null);
  const [activity, setActivity] = useState<ActivityItem[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.products(), api.hardware(), api.zeroCost(), api.activity()])
      .then(([p, h, z, a]) => {
        setProducts(p);
        setHardware(h);
        setZero(z);
        setActivity(a);
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  const withImages = products?.filter((p) => p.images.length > 0).length ?? 0;

  return (
    <>
      <h1 className="page-title">Dashboard</h1>
      <p className="page-sub">Your creative department at a glance.</p>
      {error && <div className="notice error">Could not reach the local backend: {error}</div>}

      <div className="grid cols-3" style={{ marginBottom: 16 }}>
        <div className="card">
          <div className="stat-value">{products ? products.length : "—"}</div>
          <div className="stat-label">Products in catalogue</div>
          <div className="muted" style={{ marginTop: 8 }}>
            {products ? `${withImages} with product photos` : "Loading…"}
          </div>
        </div>
        <div className="card">
          <div className="stat-value">0</div>
          <div className="stat-label">Reels in production</div>
          <div className="muted" style={{ marginTop: 8 }}>Production arrives in a later phase.</div>
        </div>
        <div className="card">
          <div className="stat-value">
            <span className={`pill ${zero?.enabled ? "on" : "off"}`}>
              {zero ? (zero.enabled ? "Zero-Cost on" : "Zero-Cost off") : "…"}
            </span>
          </div>
          <div className="stat-label">Paid AI providers configured: {zero?.paid_providers_configured ?? "—"}</div>
        </div>
      </div>

      <div className="grid cols-2">
        <div className="card">
          <h2>This computer</h2>
          {hardware ? (
            <dl className="kv">
              <dt>System</dt><dd>{hardware.os}</dd>
              <dt>CPU</dt><dd>{hardware.cpu.name ?? "Unknown"} ({hardware.cpu.logical_cores} threads)</dd>
              <dt>RAM</dt><dd>{hardware.ram_gb ? `${hardware.ram_gb} GB` : "Unknown"}</dd>
              <dt>GPU</dt><dd>{hardware.gpu_detected ? hardware.gpus.map((g) => g.name).join(", ") : "Not detected"}</dd>
              <dt>Free disk</dt><dd>{hardware.disk.free_gb} GB</dd>
            </dl>
          ) : (
            <p className="muted">Checking hardware…</p>
          )}
          <div className="row" style={{ marginTop: 14 }}>
            <button className="btn ghost" onClick={() => onNavigate("settings")}>Hardware & settings</button>
          </div>
        </div>
        <div className="card">
          <h2>Recent activity</h2>
          {activity.length === 0 ? (
            <p className="muted">No activity yet. Add a product to get started.</p>
          ) : (
            <ul className="activity">
              {activity.map((a, i) => (
                <li key={i}>
                  {a.message}
                  <time>{a.created_at}</time>
                </li>
              ))}
            </ul>
          )}
          <div className="row" style={{ marginTop: 14 }}>
            <button className="btn" onClick={() => onNavigate("products")}>Add a product</button>
          </div>
        </div>
      </div>
    </>
  );
}
