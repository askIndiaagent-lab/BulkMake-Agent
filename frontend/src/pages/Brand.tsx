import { FormEvent, useEffect, useState } from "react";
import { api, Brand as BrandData } from "../api";

const EMPTY: BrandData = { brand_name: "", positioning: "", tone: "", prohibited_claims: "" };

export default function Brand() {
  const [form, setForm] = useState<BrandData>(EMPTY);
  const [loaded, setLoaded] = useState(false);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  useEffect(() => {
    api.brand()
      .then((b) => { setForm(b); setLoaded(true); })
      .catch((e: Error) => setMessage({ kind: "error", text: e.message }));
  }, []);

  const set = (k: keyof BrandData) => (e: { target: { value: string } }) =>
    setForm({ ...form, [k]: e.target.value });

  async function save(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setMessage(null);
    try {
      setForm(await api.saveBrand(form));
      setMessage({ kind: "ok", text: "Brand profile saved." });
    } catch (err) {
      setMessage({ kind: "error", text: (err as Error).message });
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <h1 className="page-title">Brand Brain</h1>
      <p className="page-sub">The identity every idea and Reel will follow. Stored locally.</p>
      {message && <div className={`notice ${message.kind}`}>{message.text}</div>}
      <form className="card" onSubmit={save} style={{ maxWidth: 720 }}>
        <div className="field"><label>Brand name</label>
          <input className="input" value={form.brand_name} onChange={set("brand_name")} disabled={!loaded} /></div>
        <div className="field"><label>Positioning</label>
          <textarea className="textarea" value={form.positioning} onChange={set("positioning")} placeholder="What makes your artificial jewellery different?" disabled={!loaded} /></div>
        <div className="field"><label>Tone of voice</label>
          <input className="input" value={form.tone} onChange={set("tone")} placeholder="Playful, elegant, warm…" disabled={!loaded} /></div>
        <div className="field"><label>Prohibited claims</label>
          <textarea className="textarea" value={form.prohibited_claims} onChange={set("prohibited_claims")} placeholder="e.g. never claim gold or real diamonds" disabled={!loaded} /></div>
        <button className="btn" disabled={saving || !loaded}>{saving ? "Saving…" : "Save brand profile"}</button>
      </form>
    </>
  );
}
