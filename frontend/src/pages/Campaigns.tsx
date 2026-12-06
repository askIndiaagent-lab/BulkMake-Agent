import { FormEvent, useEffect, useState } from "react";
import { api, Campaign, CampaignInput, ContentItem, Idea, label, when } from "../api";
import { StatusPill } from "../ui";

const EMPTY: CampaignInput = {
  name: "", objective: "", audience: "", status: "planned",
  starts_on: "", ends_on: "", notes: "",
};
const STATUSES = ["planned", "active", "paused", "complete"];

export default function Campaigns() {
  const [campaigns, setCampaigns] = useState<Campaign[] | null>(null);
  const [ideas, setIdeas] = useState<Idea[]>([]);
  const [form, setForm] = useState<CampaignInput>(EMPTY);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () =>
    Promise.all([api.campaigns(), api.ideas()])
      .then(([c, i]) => { setCampaigns(c); setIdeas(i); })
      .catch((e: Error) => setError(e.message));

  useEffect(() => { void load(); }, []);

  async function create(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      await api.createCampaign(form);
      setForm(EMPTY);
      await load();
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  const set = (k: keyof CampaignInput) => (ev: { target: { value: string } }) =>
    setForm({ ...form, [k]: ev.target.value });

  return (
    <>
      <h1 className="page-title">Campaigns</h1>
      <p className="page-sub">Group content into pushes, then move each piece through approval.</p>
      {error && <div className="notice error">{error}</div>}

      <form className="card" onSubmit={create} style={{ marginBottom: 16 }}>
        <h2>New campaign</h2>
        <div className="grid cols-3">
          <div className="field"><label>Name *</label>
            <input className="input" value={form.name} onChange={set("name")} required maxLength={150} /></div>
          <div className="field"><label>Status</label>
            <select className="select" value={form.status} onChange={set("status")}>
              {STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}
            </select></div>
          <div className="field"><label>Audience</label>
            <input className="input" value={form.audience} onChange={set("audience")} placeholder="25–34, gifting" /></div>
          <div className="field"><label>Starts</label>
            <input className="input" type="date" value={form.starts_on} onChange={set("starts_on")} /></div>
          <div className="field"><label>Ends</label>
            <input className="input" type="date" value={form.ends_on} onChange={set("ends_on")} /></div>
        </div>
        <div className="field"><label>Objective</label>
          <input className="input" value={form.objective} onChange={set("objective")} /></div>
        <div className="field"><label>Notes</label>
          <textarea className="textarea" value={form.notes} onChange={set("notes")} /></div>
        <button className="btn" disabled={busy || !form.name.trim()}>{busy ? "Saving…" : "Create campaign"}</button>
      </form>

      {campaigns === null ? <p className="muted">Loading…</p> : campaigns.length === 0 ? (
        <div className="card empty"><h3>No campaigns yet</h3><p>Create one above to plan a content push.</p></div>
      ) : (
        <div className="stack">
          {campaigns.map((c) => (
            <CampaignCard key={c.id} campaign={c} ideas={ideas} onChanged={load} />
          ))}
        </div>
      )}
    </>
  );
}

function CampaignCard({ campaign, ideas, onChanged }: {
  campaign: Campaign; ideas: Idea[]; onChanged: () => Promise<void>;
}) {
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<CampaignInput>({
    name: campaign.name, objective: campaign.objective, audience: campaign.audience,
    status: campaign.status, starts_on: campaign.starts_on, ends_on: campaign.ends_on, notes: campaign.notes,
  });
  const [items, setItems] = useState<ContentItem[] | null>(null);
  const [open, setOpen] = useState(false);
  const [ideaId, setIdeaId] = useState<number | "">("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const loadItems = () => api.campaignItems(campaign.id).then(setItems).catch((e: Error) => setError(e.message));

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      await api.updateCampaign(campaign.id, form);
      setEditing(false);
      await onChanged();
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  async function toggle() {
    setOpen(!open);
    if (!open) await loadItems();
  }

  async function addItem() {
    if (!ideaId) return;
    setBusy(true); setError("");
    try {
      await api.createItem({ idea_id: ideaId, campaign_id: campaign.id });
      setIdeaId("");
      await loadItems();
      await onChanged();
    } catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  }

  async function remove() {
    if (!window.confirm(`Delete campaign “${campaign.name}”? Content items stay, but lose their campaign.`)) return;
    await api.deleteCampaign(campaign.id);
    await onChanged();
  }

  const set = (k: keyof CampaignInput) => (ev: { target: { value: string } }) =>
    setForm({ ...form, [k]: ev.target.value });

  return (
    <div className="card">
      <div className="toolbar" style={{ margin: 0 }}>
        <button className="bare" onClick={toggle} style={{ textAlign: "left" }}>
          <div className="row" style={{ marginBottom: 4 }}>
            <strong>{campaign.name}</strong>
            <span className="pill">{label(campaign.status)}</span>
            <span className="muted">{campaign.items} item{campaign.items === 1 ? "" : "s"} · {campaign.published} published</span>
          </div>
          <div className="muted">
            {[campaign.starts_on, campaign.ends_on].filter(Boolean).join(" → ") || "No dates"}
            {campaign.audience ? ` · ${campaign.audience}` : ""}
          </div>
        </button>
        <div className="row">
          <button className="btn ghost" onClick={() => setEditing(!editing)}>{editing ? "Cancel edit" : "Edit"}</button>
          <button className="btn ghost" onClick={toggle}>{open ? "Close" : "Items"}</button>
        </div>
      </div>

      {error && <div className="notice error" style={{ marginTop: 12 }}>{error}</div>}

      {editing && (
        <form onSubmit={save} style={{ marginTop: 16 }}>
          <div className="grid cols-3">
            <div className="field"><label>Name</label>
              <input className="input" value={form.name} onChange={set("name")} required /></div>
            <div className="field"><label>Status</label>
              <select className="select" value={form.status} onChange={set("status")}>
                {STATUSES.map((s) => <option key={s} value={s}>{label(s)}</option>)}
              </select></div>
            <div className="field"><label>Audience</label>
              <input className="input" value={form.audience} onChange={set("audience")} /></div>
            <div className="field"><label>Starts</label>
              <input className="input" type="date" value={form.starts_on} onChange={set("starts_on")} /></div>
            <div className="field"><label>Ends</label>
              <input className="input" type="date" value={form.ends_on} onChange={set("ends_on")} /></div>
          </div>
          <div className="field"><label>Objective</label>
            <input className="input" value={form.objective} onChange={set("objective")} /></div>
          <div className="field"><label>Notes</label>
            <textarea className="textarea" value={form.notes} onChange={set("notes")} /></div>
          <div className="row">
            <button className="btn" disabled={busy}>{busy ? "Saving…" : "Save campaign"}</button>
            <button type="button" className="btn danger" onClick={remove}>Delete campaign</button>
          </div>
        </form>
      )}

      {open && (
        <div style={{ marginTop: 16 }}>
          <div className="row" style={{ marginBottom: 10, flexWrap: "wrap" }}>
            <select className="select" value={ideaId} onChange={(e) => setIdeaId(e.target.value ? Number(e.target.value) : "")}>
              <option value="">Pick an idea with a script…</option>
              {ideas.filter((i) => i.script).map((i) => (
                <option key={i.id} value={i.id}>{i.title}</option>
              ))}
            </select>
            <button className="btn" onClick={addItem} disabled={busy || !ideaId}>Add to campaign</button>
          </div>
          {items === null ? <p className="muted">Loading items…</p> : items.length === 0 ? (
            <p className="muted">No items in this campaign yet.</p>
          ) : (
            <table className="table">
              <thead><tr><th>Title</th><th>Format</th><th>Status</th><th>Asset</th><th>Scheduled</th></tr></thead>
              <tbody>
                {items.map((i) => (
                  <tr key={i.id}>
                    <td>{i.title}</td>
                    <td>{label(i.format)} · {label(i.platform)}</td>
                    <td><StatusPill status={i.status} /></td>
                    <td>{i.asset_id ? "Rendered" : "—"}</td>
                    <td className="muted">{i.scheduled_for ? when(i.scheduled_for) : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
}
