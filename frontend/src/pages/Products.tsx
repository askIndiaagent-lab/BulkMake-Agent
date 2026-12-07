import { DragEvent, FormEvent, useEffect, useRef, useState } from "react";
import { api, Job, Product, ProductInput } from "../api";

const EMPTY: ProductInput = { name: "", sku: "", category: "", price: "", description: "", notes: "", material: "", occasion: "" };
const ACCEPTED = ["image/jpeg", "image/png", "image/webp"];

export default function Products() {
  const [products, setProducts] = useState<Product[] | null>(null);
  const [selectedId, setSelectedId] = useState<number | "new" | null>(null);
  const [error, setError] = useState("");

  const load = () => api.products().then(setProducts).catch((e: Error) => setError(e.message));
  useEffect(() => { load(); }, []);

  const selected = products?.find((p) => p.id === selectedId) ?? null;

  if (selectedId !== null) {
    return (
      <ProductEditor
        key={selectedId}
        product={selectedId === "new" ? null : selected}
        onBack={() => { setSelectedId(null); load(); }}
        onSaved={(p) => { setSelectedId(p.id); load(); }}
      />
    );
  }

  return (
    <>
      <div className="toolbar">
        <div>
          <h1 className="page-title">Products</h1>
          <p className="page-sub" style={{ margin: 0 }}>Your jewellery catalogue. Upload real product photos.</p>
        </div>
        <button className="btn" onClick={() => setSelectedId("new")}>Add product</button>
      </div>
      {error && <div className="notice error">{error}</div>}
      {products === null ? (
        <p className="muted">Loading…</p>
      ) : products.length === 0 ? (
        <div className="card empty">
          <h3>No products yet</h3>
          <p>Add your first jewellery product, then upload its photos.</p>
          <button className="btn" onClick={() => setSelectedId("new")}>Add your first product</button>
        </div>
      ) : (
        <div className="product-grid">
          {products.map((p) => (
            <div key={p.id} className="card product-card" onClick={() => setSelectedId(p.id)}>
              <div className="thumb">
                {p.images[0] ? <img src={api.imageUrl(p.images[0].id)} alt={p.name} /> : "No photo yet"}
              </div>
              <div className="body">
                <div className="title">{p.name}</div>
                <div className="muted">{[p.category, p.sku].filter(Boolean).join(" · ") || "—"}</div>
                <div className="muted">{p.images.length} photo{p.images.length === 1 ? "" : "s"}</div>
              </div>
            </div>
          ))}
        </div>
      )}
    </>
  );
}

function ProductEditor({
  product, onBack, onSaved,
}: {
  product: Product | null;
  onBack: () => void;
  onSaved: (p: Product) => void;
}) {
  const [form, setForm] = useState<ProductInput>(
    product ? { name: product.name, sku: product.sku, category: product.category,
      price: product.price, description: product.description, notes: product.notes,
      material: product.material, occasion: product.occasion } : EMPTY,
  );
  const [current, setCurrent] = useState<Product | null>(product);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [uploads, setUploads] = useState<string[]>([]);
  const [dragging, setDragging] = useState(false);
  const [stage, setStage] = useState<string | null>(null);
  const [video, setVideo] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  async function waitForJob(id: number): Promise<Job> {
    for (;;) {
      const job = await api.job(id);
      if (job.status === "succeeded" || job.status === "failed") return job;
      await new Promise((r) => setTimeout(r, 1500));
    }
  }

  async function proceed() {
    if (!current) return;
    setMessage(null);
    setVideo(null);
    try {
      setStage("Content Brain: trends, competitors, product analysis and ideas…");
      const brain = await waitForJob((await api.runContentBrain({ product_id: current.id, count: 3 })).job_id);
      if (brain.status === "failed") throw new Error(brain.message);
      const steps = (brain.result?.steps ?? []) as { agent: string; status: string; idea_ids?: number[]; error?: string }[];
      const creative = steps.find((s) => s.agent === "creative_director");
      const ideaId = creative?.idea_ids?.[0];
      if (!ideaId) throw new Error(creative?.error ?? "The Creative Director made no idea for this product.");

      setStage("Writing the script…");
      await api.generateScript(ideaId);
      setStage("Creating the content item…");
      const item = await api.createItem({ idea_id: ideaId });

      setStage("Rendering the 9:16 video…");
      const render = await waitForJob((await api.renderItem(item.id)).job_id);
      if (render.status === "failed") throw new Error(render.message);
      setVideo(String(render.result?.url ?? ""));
      setStage(null);
      setMessage({ kind: "ok", text: "Video ready." });
    } catch (err) {
      setStage(null);
      setMessage({ kind: "error", text: (err as Error).message });
    }
  }

  const set = (k: keyof ProductInput) => (e: { target: { value: string } }) =>
    setForm({ ...form, [k]: e.target.value });

  async function save(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setMessage(null);
    try {
      const saved = current
        ? await api.updateProduct(current.id, form)
        : await api.createProduct(form);
      setCurrent(saved);
      setMessage({ kind: "ok", text: "Product saved." });
      onSaved(saved);
    } catch (err) {
      setMessage({ kind: "error", text: (err as Error).message });
    } finally {
      setSaving(false);
    }
  }

  async function uploadFiles(files: FileList | File[]) {
    if (!current) {
      setMessage({ kind: "error", text: "Save the product first, then add its photos." });
      return;
    }
    const list = Array.from(files);
    const log: string[] = [];
    for (const file of list) {
      if (!ACCEPTED.includes(file.type)) {
        log.push(`✗ ${file.name}: only JPEG, PNG and WebP are accepted.`);
        continue;
      }
      try {
        await api.uploadImage(current.id, file);
        log.push(`✓ ${file.name} uploaded.`);
      } catch (err) {
        log.push(`✗ ${file.name}: ${(err as Error).message}`);
      }
    }
    setUploads(log);
    const refreshed = await api.product(current.id);
    setCurrent(refreshed);
  }

  function onDrop(e: DragEvent<HTMLLabelElement>) {
    e.preventDefault();
    setDragging(false);
    if (e.dataTransfer.files.length) void uploadFiles(e.dataTransfer.files);
  }

  async function remove() {
    if (!current) return;
    if (!window.confirm(`Delete "${current.name}" and its photos?`)) return;
    await api.deleteProduct(current.id);
    onBack();
  }

  return (
    <>
      <div className="toolbar">
        <div>
          <h1 className="page-title">{current ? current.name : "New product"}</h1>
          <p className="page-sub" style={{ margin: 0 }}>Product details and photos.</p>
        </div>
        <div className="row">
          <button className="btn ghost" onClick={onBack}>Back to products</button>
          {current && <button className="btn danger" onClick={remove}>Delete</button>}
        </div>
      </div>
      {message && <div className={`notice ${message.kind}`}>{message.text}</div>}

      <div className="grid cols-2">
        <form className="card" onSubmit={save}>
          <h2>Details</h2>
          <div className="field"><label>Name *</label>
            <input className="input" value={form.name} onChange={set("name")} maxLength={150} required /></div>
          <div className="grid cols-2">
            <div className="field"><label>SKU</label>
              <input className="input" value={form.sku} onChange={set("sku")} /></div>
            <div className="field"><label>Category</label>
              <input className="input" value={form.category} onChange={set("category")} placeholder="Necklace, earrings…" /></div>
          </div>
          <div className="grid cols-2">
            <div className="field"><label>Price</label>
              <input className="input" value={form.price} onChange={set("price")} placeholder="e.g. ₹1,499" /></div>
            <div className="field"><label>Material</label>
              <input className="input" value={form.material} onChange={set("material")} placeholder="Brass, kundan glass…" /></div>
          </div>
          <div className="field"><label>Occasion</label>
            <input className="input" value={form.occasion} onChange={set("occasion")} placeholder="Wedding, everyday, gifting…" /></div>
          <div className="field"><label>Description</label>
            <textarea className="textarea" value={form.description} onChange={set("description")} /></div>
          <div className="field"><label>Notes</label>
            <textarea className="textarea" value={form.notes} onChange={set("notes")} /></div>
          <button className="btn" disabled={saving}>{saving ? "Saving…" : "Save product"}</button>
        </form>

        <div className="card">
          <h2>Product photos</h2>
          {current ? (
            <>
              <div className="row" style={{ marginBottom: 12 }}>
                <button className="btn" type="button" onClick={() => fileInput.current?.click()}>Upload photo</button>
                <button className="btn" type="button" onClick={proceed}
                  disabled={!!stage || current.images.length === 0}>
                  {stage ? "Working…" : "Proceed"}
                </button>
              </div>
              {stage && <p className="muted">{stage}</p>}
              {video && <video src={video} controls style={{ width: "100%", marginBottom: 12 }} />}
              <label
                className={`dropzone ${dragging ? "over" : ""}`}
                onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
                onDragLeave={() => setDragging(false)}
                onDrop={onDrop}
              >
                Drag photos here, or click to choose (JPEG, PNG, WebP · max 15 MB each)
                <input
                  ref={fileInput}
                  type="file"
                  multiple
                  accept="image/jpeg,image/png,image/webp"
                  onChange={(e) => e.target.files && uploadFiles(e.target.files)}
                />
              </label>
              {uploads.length > 0 && (
                <ul className="activity" style={{ marginTop: 12 }}>
                  {uploads.map((u, i) => <li key={i}>{u}</li>)}
                </ul>
              )}
              {current.images.length === 0 ? (
                <p className="muted" style={{ marginTop: 12 }}>No photos yet.</p>
              ) : (
                <div className="image-strip">
                  {current.images.map((img) => (
                    <img key={img.id} src={api.imageUrl(img.id)} alt={img.original_name} />
                  ))}
                </div>
              )}
            </>
          ) : (
            <p className="muted">Save the product first, then you can add its photos.</p>
          )}
        </div>
      </div>
    </>
  );
}
