import { useEffect, useState } from "react";
import { api, Idea, Platform, Product, Script, label, when } from "../api";
import { QcPanel, StatusPill } from "../ui";

const PLATFORMS: Platform[] = ["instagram", "youtube", "facebook", "whatsapp"];

export default function Ideas() {
  const [ideas, setIdeas] = useState<Idea[] | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [productFilter, setProductFilter] = useState("");
  const [platformFilter, setPlatformFilter] = useState("");
  const [openId, setOpenId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const [genProduct, setGenProduct] = useState<number | "">("");
  const [genPlatform, setGenPlatform] = useState<Platform>("instagram");
  const [genCount, setGenCount] = useState(3);

  const load = () =>
    api.ideas({ product_id: productFilter ? Number(productFilter) : undefined,
      platform: platformFilter || undefined })
      .then(setIdeas)
      .catch((e: Error) => setError(e.message));

  useEffect(() => { void load(); }, [productFilter, platformFilter]);
  useEffect(() => {
    api.products().then((p) => {
      setProducts(p);
      if (p.length && genProduct === "") setGenProduct(p[0].id);
    }).catch((e: Error) => setError(e.message));
  }, []);

  async function generate() {
    if (!genProduct) { setError("Add a product first, then generate ideas from it."); return; }
    setBusy(true); setError(""); setMessage("");
    try {
      const made = await api.generateIdeas({
        product_id: genProduct, count: genCount, platform: genPlatform,
      });
      setMessage(`${made.length} idea${made.length === 1 ? "" : "s"} written by the ${made[0]?.engine ?? "local"} rules engine.`);
      await load();
      if (made[0]) setOpenId(made[0].id);
    } catch (e) {
      setError((e as Error).message);
    } finally { setBusy(false); }
  }

  return (
    <>
      <h1 className="page-title">Ideas</h1>
      <p className="page-sub">Content angles written locally from your brand rules and product facts.</p>
      {error && <div className="notice error">{error}</div>}
      {message && <div className="notice ok">{message}</div>}

      <div className="card" style={{ marginBottom: 16 }}>
        <h2>Generate ideas</h2>
        {products.length === 0 ? (
          <p className="muted" style={{ margin: 0 }}>Add a product first — ideas are built from real product details.</p>
        ) : (
          <div className="row" style={{ flexWrap: "wrap", alignItems: "flex-end" }}>
            <div className="field" style={{ margin: 0, minWidth: 220 }}>
              <label>Product</label>
              <select className="select" value={genProduct} onChange={(e) => setGenProduct(Number(e.target.value))}>
                {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </div>
            <div className="field" style={{ margin: 0 }}>
              <label>Platform</label>
              <select className="select" value={genPlatform} onChange={(e) => setGenPlatform(e.target.value as Platform)}>
                {PLATFORMS.map((p) => <option key={p} value={p}>{label(p)}</option>)}
              </select>
            </div>
            <div className="field" style={{ margin: 0 }}>
              <label>How many</label>
              <select className="select" value={genCount} onChange={(e) => setGenCount(Number(e.target.value))}>
                {[1, 2, 3, 4, 5, 6].map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </div>
            <button className="btn" onClick={generate} disabled={busy}>{busy ? "Writing…" : "Generate ideas"}</button>
          </div>
        )}
      </div>

      <div className="toolbar">
        <div className="row">
          <select className="select" value={productFilter} onChange={(e) => setProductFilter(e.target.value)}>
            <option value="">All products</option>
            {products.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          <select className="select" value={platformFilter} onChange={(e) => setPlatformFilter(e.target.value)}>
            <option value="">All platforms</option>
            {PLATFORMS.map((p) => <option key={p} value={p}>{label(p)}</option>)}
          </select>
        </div>
        <span className="muted">{ideas ? `${ideas.length} idea${ideas.length === 1 ? "" : "s"}` : "Loading…"}</span>
      </div>

      {ideas === null ? <p className="muted">Loading…</p> : ideas.length === 0 ? (
        <div className="card empty">
          <h3>No ideas yet</h3>
          <p>Pick a product above and generate your first angles.</p>
        </div>
      ) : (
        <div className="stack">
          {ideas.map((idea) => (
            <IdeaRow key={idea.id} idea={idea} open={openId === idea.id}
              onToggle={() => setOpenId(openId === idea.id ? null : idea.id)} onChanged={load} />
          ))}
        </div>
      )}
    </>
  );
}

function IdeaRow({ idea, open, onToggle, onChanged }: {
  idea: Idea; open: boolean; onToggle: () => void; onChanged: () => Promise<void> | void;
}) {
  const [script, setScript] = useState<Script | null>(idea.script);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  async function regenerate() {
    setBusy(true); setNotice(null);
    try {
      setScript(await api.generateScript(idea.id, { force: true }));
      setNotice({ kind: "ok", text: "Script rewritten locally." });
      await onChanged();
    } catch (e) { setNotice({ kind: "error", text: (e as Error).message }); }
    finally { setBusy(false); }
  }

  async function review() {
    if (!script) return;
    setBusy(true); setNotice(null);
    try { setScript(await api.reviewScript(script.id)); }
    catch (e) { setNotice({ kind: "error", text: (e as Error).message }); }
    finally { setBusy(false); }
  }

  async function toProduction() {
    if (!script) { setNotice({ kind: "error", text: "Write a script before sending this idea to production." }); return; }
    setBusy(true); setNotice(null);
    try {
      const item = await api.createItem({ idea_id: idea.id });
      setNotice({ kind: "ok", text: `Added to Production Studio as item #${item.id} (${label(item.status)}).` });
      await onChanged();
    } catch (e) { setNotice({ kind: "error", text: (e as Error).message }); }
    finally { setBusy(false); }
  }

  async function remove() {
    if (!window.confirm(`Delete the idea “${idea.title}”?`)) return;
    await api.deleteIdea(idea.id);
    await onChanged();
  }

  return (
    <div className="card">
      <div className="toolbar" style={{ margin: 0 }}>
        <button className="bare" onClick={onToggle} style={{ textAlign: "left" }}>
          <div className="row" style={{ marginBottom: 4 }}>
            <strong>{idea.title}</strong>
            <StatusPill status={idea.status} />
            <span className="pill">{label(idea.platform)}</span>
          </div>
          <div className="muted">{idea.product_name ?? "No product"} · {idea.angle} · {idea.hook}</div>
        </button>
        <div className="row">
          <span className="muted">{script ? `Script · ${script.duration_s}s` : "No script"}</span>
          <button className="btn ghost" onClick={onToggle}>{open ? "Close" : "Open"}</button>
        </div>
      </div>

      {open && (
        <div style={{ marginTop: 16 }}>
          {notice && <div className={`notice ${notice.kind}`}>{notice.text}</div>}
          <div className="grid cols-2">
            <div>
              <h2>Script</h2>
              {script ? (
                <>
                  <div className="row" style={{ marginBottom: 8, flexWrap: "wrap" }}>
                    <span className="pill">{script.scenes.length} scenes</span>
                    <span className="pill">{script.duration_s}s</span>
                    <span className="pill">engine {script.engine}</span>
                  </div>
                  <ol className="scenes">
                    {script.scenes.map((s) => (
                      <li key={s.index}>
                        <div className="row" style={{ justifyContent: "space-between" }}>
                          <strong>{label(s.role)}</strong>
                          <span className="muted">{s.duration.toFixed(1)}s · {s.motion}</span>
                        </div>
                        <div>{s.text || <span className="muted">(no on-screen text)</span>}</div>
                      </li>
                    ))}
                  </ol>
                  <div className="field" style={{ marginTop: 12 }}>
                    <label>Caption</label>
                    <textarea className="textarea" readOnly value={script.caption} />
                  </div>
                  <div className="field">
                    <label>Voiceover</label>
                    <textarea className="textarea" readOnly value={script.voiceover} />
                  </div>
                  <p className="muted" style={{ marginTop: 0 }}>{script.hashtags}</p>
                </>
              ) : (
                <p className="muted">No script yet. Write one from this idea's angle.</p>
              )}
              <div className="row" style={{ flexWrap: "wrap", marginTop: 12 }}>
                <button className="btn" onClick={regenerate} disabled={busy}>
                  {script ? "Rewrite script" : "Write script"}
                </button>
                <button className="btn ghost" onClick={toProduction} disabled={busy || !script}>Send to production</button>
                <button className="btn danger" onClick={remove}>Delete idea</button>
              </div>
            </div>
            <div>
              <h2>Quality control</h2>
              <QcPanel qc={script?.qc ?? null} onReview={script ? review : undefined} reviewBusy={busy} />
              <p className="muted" style={{ marginTop: 14 }}>
                Created {when(idea.created_at)} · source {idea.source} · engine {idea.engine}
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
