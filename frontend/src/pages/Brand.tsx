import { FormEvent, useEffect, useState } from "react";
import { api, Brand as BrandData } from "../api";

const EMPTY: BrandData = {
  brand_name: "", positioning: "", tone: "", prohibited_claims: "", audience: "",
  cta: "", hashtags: "", colors: "", visual_rules: "", fidelity_rules: "",
};

export default function Brand() {
  const [form, setForm] = useState<BrandData>(EMPTY);
  const [loaded, setLoaded] = useState(false);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  useEffect(() => {
    api.brand()
      .then((b) => { setForm({ ...EMPTY, ...b }); setLoaded(true); })
      .catch((e: Error) => setMessage({ kind: "error", text: e.message }));
  }, []);

  const set = (k: keyof BrandData) => (e: { target: { value: string } }) =>
    setForm({ ...form, [k]: e.target.value });

  async function save(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setMessage(null);
    try {
      setForm({ ...EMPTY, ...(await api.saveBrand(form)) });
      setMessage({ kind: "ok", text: "Brand profile saved. New scripts will use it immediately." });
    } catch (err) {
      setMessage({ kind: "error", text: (err as Error).message });
    } finally {
      setSaving(false);
    }
  }

  const colors = form.colors.split(",").map((c) => c.trim()).filter((c) => /^#[0-9a-fA-F]{3,8}$/.test(c));

  return (
    <>
      <h1 className="page-title">Brand Brain</h1>
      <p className="page-sub">The identity every idea, caption and render follows. Stored locally.</p>
      {message && <div className={`notice ${message.kind}`}>{message.text}</div>}

      <form onSubmit={save}>
        <div className="grid cols-2" style={{ marginBottom: 16 }}>
          <div className="card">
            <h2>Identity</h2>
            <div className="field"><label>Brand name</label>
              <input className="input" value={form.brand_name} onChange={set("brand_name")} disabled={!loaded} />
              <span className="hint">Appears in captions and hashtags.</span></div>
            <div className="field"><label>Positioning</label>
              <textarea className="textarea" value={form.positioning} onChange={set("positioning")} disabled={!loaded}
                placeholder="What makes your artificial jewellery different?" /></div>
            <div className="field"><label>Tone of voice</label>
              <input className="input" value={form.tone} onChange={set("tone")} disabled={!loaded}
                placeholder="Warm, precise, confident. Never salesy." /></div>
            <div className="field"><label>Audience</label>
              <textarea className="textarea" value={form.audience} onChange={set("audience")} disabled={!loaded}
                placeholder="Women 25–40 who buy one considered piece." />
              <span className="hint">Written into the middle paragraph of every caption.</span></div>
          </div>

          <div className="card">
            <h2>Guardrails</h2>
            <div className="field"><label>Prohibited claims</label>
              <textarea className="textarea" value={form.prohibited_claims} onChange={set("prohibited_claims")} disabled={!loaded}
                placeholder="cure, heal, guaranteed, real gold" />
              <span className="hint">Comma separated. Any script containing one of these fails quality control.</span></div>
            <div className="field"><label>Product fidelity rules</label>
              <textarea className="textarea" value={form.fidelity_rules} onChange={set("fidelity_rules")} disabled={!loaded}
                placeholder="Never restyle the product; keep stone colour accurate." /></div>
          </div>
        </div>

        <div className="grid cols-2" style={{ marginBottom: 16 }}>
          <div className="card">
            <h2>Caption voice</h2>
            <div className="field"><label>Call to action</label>
              <input className="input" value={form.cta} onChange={set("cta")} disabled={!loaded}
                placeholder="Tap the link to see the full collection." /></div>
            <div className="field"><label>Hashtags</label>
              <input className="input" value={form.hashtags} onChange={set("hashtags")} disabled={!loaded}
                placeholder="#Brand #Collection" />
              <span className="hint">{form.hashtags.trim() ? `${form.hashtags.split(/\s+/).filter(Boolean).length} tags` : "Added to the end of every caption."}</span></div>
          </div>

          <div className="card">
            <h2>Visual identity</h2>
            <div className="field"><label>Brand colours</label>
              <input className="input" value={form.colors} onChange={set("colors")} disabled={!loaded}
                placeholder="#d4b26a,#17140b,#f4efe3" />
              <div className="row" style={{ marginTop: 8 }}>
                {colors.map((c) => (
                  <span key={c} className="swatch" style={{ background: c }} title={c} />
                ))}
                {colors.length === 0 && <span className="muted small">Hex values, comma separated.</span>}
              </div>
              <span className="hint">Used for the wordmark and caption band on rendered media.</span></div>
            <div className="field"><label>Visual rules</label>
              <textarea className="textarea" value={form.visual_rules} onChange={set("visual_rules")} disabled={!loaded}
                placeholder="Warm neutral background, no busy props, product centred." /></div>
          </div>
        </div>

        <div className="row">
          <button className="btn" disabled={saving || !loaded}>{saving ? "Saving…" : "Save brand profile"}</button>
          <span className="muted">{loaded ? "Changes apply to new scripts and renders." : "Loading…"}</span>
        </div>
      </form>
    </>
  );
}
