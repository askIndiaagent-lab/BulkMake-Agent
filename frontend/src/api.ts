export interface Hardware {
  os: string;
  architecture: string;
  cpu: { name: string | null; logical_cores: number | null };
  ram_gb: number | null;
  gpus: { name: string; vram_mb: number | null; driver: string }[];
  gpu_detected: boolean;
  disk: { path: string; total_gb: number; free_gb: number };
  note: string;
}

export interface ProductImage {
  id: number;
  original_name: string;
  size_bytes: number;
  mime_type?: string;
  url?: string;
}

export interface Product {
  id: number;
  name: string;
  sku: string;
  category: string;
  price: string;
  description: string;
  notes: string;
  material: string;
  occasion: string;
  created_at: string;
  images: ProductImage[];
  idea_count: number;
}

export type ProductInput = Pick<
  Product,
  "name" | "sku" | "category" | "price" | "description" | "notes" | "material" | "occasion"
>;

export interface Brand {
  brand_name: string;
  positioning: string;
  tone: string;
  prohibited_claims: string;
  audience: string;
  cta: string;
  hashtags: string;
  colors: string;
  visual_rules: string;
  fidelity_rules: string;
}

export interface ZeroCost {
  enabled: boolean;
  paid_providers_configured: number;
}

export interface ActivityItem {
  message: string;
  created_at: string;
}

export type Platform = "instagram" | "youtube" | "facebook" | "whatsapp";
export type ItemStatus =
  | "draft"
  | "in_review"
  | "changes_requested"
  | "approved"
  | "scheduled"
  | "published"
  | "archived";

export interface Scene {
  index: number;
  role: string;
  text: string;
  duration: number;
  motion: string;
}

export interface QcCheck {
  id: string;
  label: string;
  status: "pass" | "warn" | "fail";
  detail: string;
}

export interface Qc {
  passed: boolean;
  blocking: number;
  warnings: number;
  score: number;
  summary: string;
  checks: QcCheck[];
}

export interface Script {
  id: number;
  idea_id: number | null;
  title: string;
  duration_s: number;
  caption: string;
  hashtags: string;
  voiceover: string;
  scenes: Scene[];
  qc: Qc | null;
  engine: string;
  created_at: string;
}

export interface Idea {
  id: number;
  product_id: number | null;
  platform: Platform;
  title: string;
  hook: string;
  angle: string;
  format: string;
  status: string;
  source: string;
  engine: string;
  created_at: string;
  product_name: string | null;
  script: Script | null;
}

export interface TrendSignal {
  id: number;
  keyword: string;
  headline: string;
  url: string;
  source: string;
  published_at: string;
}

export interface TrendSeed {
  id: number;
  keyword: string;
  created_at: string;
  signal_count?: number;
}

export interface TrendMomentum {
  keyword: string;
  score: number;
  label: string;
  signals: number;
  fresh_7d: number;
  prior_7d: number;
  sources: string[];
  explanation: string;
  top_headline: string | null;
  last_fetched: string | null;
}

export interface TrendsOverview {
  seeds: TrendSeed[];
  signals: TrendSignal[];
  last_job: Job | null;
  sources: { name: string; url: string }[];
  note: string;
}

export interface Observation {
  id: number;
  competitor_id: number;
  observed_on: string;
  posts_last_30d: number;
  reels_share: number;
  avg_engagement: number;
  price_band: string;
  keywords: string;
  notes: string;
}

export interface Competitor {
  id: number;
  name: string;
  handle: string;
  platform: string;
  url: string;
  notes: string;
  observations: Observation[];
  latest: Observation | null;
}

export interface CompetitorAnalysis {
  rows: { name: string; handle: string; platform: string; posts_last_30d: number;
    reels_share: number; avg_engagement: number; price_band: string; keywords: string;
    observed_on: string }[];
  gaps: { keyword: string; competitors: number }[];
  shared_keywords: string[];
  price_bands: { band: string; competitors: number }[];
  insights: string[];
  measured: number;
  tracked: number;
}

export interface Campaign {
  id: number;
  name: string;
  objective: string;
  audience: string;
  status: string;
  starts_on: string;
  ends_on: string;
  notes: string;
  items: number;
  published: number;
}

export type CampaignInput = Omit<Campaign, "id" | "items" | "published">;

export interface ContentItem {
  id: number;
  campaign_id: number | null;
  product_id: number | null;
  idea_id: number | null;
  script_id: number | null;
  title: string;
  format: string;
  platform: Platform;
  status: ItemStatus;
  scheduled_for: string;
  caption: string;
  hashtags: string;
  asset_id: number | null;
  review_note: string;
  approved_at: string | null;
  published_at: string | null;
  external_url: string;
  created_at: string;
  product_name: string | null;
  campaign_name: string | null;
  asset_kind: string | null;
  asset_duration: number | null;
  asset_width: number | null;
  asset_height: number | null;
  asset_url: string | null;
  thumb_url: string | null;
  qc: Qc | null;
}

export interface Approvals {
  queue: ContentItem[];
  recently_approved: ContentItem[];
  counts: Partial<Record<ItemStatus, number>>;
}

export interface Asset {
  id: number;
  kind: string;
  stored_name: string;
  original_name: string;
  mime: string;
  width: number | null;
  height: number | null;
  duration_s: number | null;
  size_bytes: number;
  created_at: string;
  url: string;
  thumb_url: string;
}

export interface Library {
  items: ContentItem[];
  asset_count: number;
  storage_bytes: number;
}

export interface PerformanceEntry {
  id: number;
  content_item_id: number;
  measured_on: string;
  impressions: number;
  reach: number;
  likes: number;
  comments: number;
  saves: number;
  shares: number;
  follows: number;
  created_at: string;
  title: string;
  format: string;
  platform: string;
  item_status?: string;
}

export interface PerformanceSummary {
  entries: number;
  reach: number;
  impressions: number;
  interactions: number;
  engagement_rate: number;
  follows: number;
  best: { id: number; title: string; interactions: number; reach: number } | null;
  by_format: { format: string; entries: number; reach: number; interactions: number;
    engagement_rate: number }[];
  entries_detail: PerformanceEntry[];
}

export interface Job {
  id: number;
  kind: string;
  status: "queued" | "running" | "succeeded" | "failed";
  progress: number;
  message: string;
  payload: Record<string, unknown>;
  result: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface EngineStatus {
  creative: {
    name: string;
    description: string;
    local_model: boolean;
    fallback: string;
    detail: string;
    base_url: string;
  };
  media: { available: boolean; path: string | null; version: string | null; reason: string };
  model: { available: boolean; name: string | null; reason: string };
  trend_sources: string[];
}

export interface BackboneRepo {
  id: string;
  repo: string;
  url: string;
  licence: string;
  decision: "dependency" | "inspire-only" | "rejected";
  decision_label: string;
  role: string;
  how_used: string;
  borrowed: string[];
  in_this_build: boolean;
  runtime?: { available: boolean; base_url: string; model: string | null; detail: string; mode: string };
}

export interface BackboneStatus {
  repos: BackboneRepo[];
  local_engine: { available: boolean; base_url: string; model: string | null; detail: string; mode: string };
  note: string;
}

export interface ModelOption {
  id: string;
  name: string;
  params: string;
  download_gb: number;
  ram_gb: number;
  vram_gb: number;
  quality: string;
  use: string;
  license: string;
  source: string;
  fits: boolean;
  reason: string;
}

export interface SideModel {
  id: string;
  name: string;
  download_gb: number;
  use: string;
  license: string;
  warning?: string;
}

export interface ModelCatalog {
  hardware: Hardware;
  models: ModelOption[];
  recommended: string;
  side_models: SideModel[];
  note: string;
}

export interface Overview {
  version: string;
  brand: Brand;
  counts: {
    products: number; product_images: number; ideas: number; campaigns: number;
    assets: number; trend_signals: number; competitors: number; published: number;
    approvals: number; drafts: number;
  };
  by_status: Partial<Record<ItemStatus, number>>;
  recent_items: ContentItem[];
  activity: ActivityItem[];
  performance: PerformanceSummary;
  engines: EngineStatus;
  readiness: { id: string; label: string; ok: boolean; hint: string }[];
  next_actions: { title: string; page: string; why: string }[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error((data as { error?: string }).error ?? `Request failed (${res.status})`);
  }
  return data as T;
}

const post = <T,>(path: string, body?: unknown) =>
  request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });
const put = <T,>(path: string, body: unknown) =>
  request<T>(path, { method: "PUT", body: JSON.stringify(body) });
const del = <T,>(path: string) => request<T>(path, { method: "DELETE" });

export const api = {
  overview: () => request<Overview>("/api/overview"),
  health: () => request<{ status: string; version: string; zero_cost: boolean; engines: EngineStatus }>("/api/health"),
  hardware: () => request<Hardware>("/api/hardware"),
  engines: () => request<EngineStatus>("/api/engines"),
  backbone: () => request<BackboneStatus>("/api/engines/backbone"),
  models: () => request<ModelCatalog>("/api/models"),

  zeroCost: () => request<ZeroCost>("/api/settings/zero-cost"),
  setZeroCost: (enabled: boolean) => post<ZeroCost>("/api/settings/zero-cost", { enabled }),

  brand: () => request<Brand>("/api/brand"),
  saveBrand: (brand: Brand) => put<Brand>("/api/brand", brand),

  products: () => request<Product[]>("/api/products"),
  product: (id: number) => request<Product>(`/api/products/${id}`),
  createProduct: (input: ProductInput) => post<Product>("/api/products", input),
  updateProduct: (id: number, input: ProductInput) => put<Product>(`/api/products/${id}`, input),
  deleteProduct: (id: number) => del<{ deleted: number }>(`/api/products/${id}`),
  uploadImage: async (productId: number, file: File) => {
    const res = await fetch(
      `/api/products/${productId}/images?filename=${encodeURIComponent(file.name)}`,
      { method: "POST", body: file, headers: { "Content-Type": file.type || "application/octet-stream" } },
    );
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error((data as { error?: string }).error ?? "Upload failed.");
    return data as ProductImage;
  },
  imageUrl: (imageId: number) => `/api/products/images/${imageId}`,
  activity: () => request<ActivityItem[]>("/api/activity"),

  ideas: (filter: { product_id?: number; status?: string; platform?: string } = {}) => {
    const q = new URLSearchParams();
    if (filter.product_id) q.set("product_id", String(filter.product_id));
    if (filter.status) q.set("status", filter.status);
    if (filter.platform) q.set("platform", filter.platform);
    const s = q.toString();
    return request<Idea[]>(`/api/ideas${s ? `?${s}` : ""}`);
  },
  generateIdeas: (input: { product_id: number; count: number; platform: Platform; angle?: string }) =>
    post<Idea[]>("/api/ideas/generate", input),
  updateIdea: (id: number, input: Partial<Pick<Idea, "title" | "hook" | "angle" | "platform" | "format" | "status">>) =>
    put<Idea>(`/api/ideas/${id}`, input),
  deleteIdea: (id: number) => del<{ deleted: number }>(`/api/ideas/${id}`),
  runContentBrain: (input: { product_id: number; count?: number; platform?: Platform; image_id?: number }) =>
    post<{ job_id: number; status: string }>("/api/content-brain", input),
  generateScript: (ideaId: number, body: { tone?: string; force?: boolean } = {}) =>
    post<Script>(`/api/ideas/${ideaId}/script`, body),
  script: (id: number) => request<Script>(`/api/scripts/${id}`),
  updateScript: (id: number, input: Partial<Pick<Script, "title" | "caption" | "hashtags" | "voiceover" | "scenes">>) =>
    put<Script>(`/api/scripts/${id}`, input),
  reviewScript: (id: number) => post<Script>(`/api/scripts/${id}/review`, {}),

  trends: () => request<TrendsOverview>("/api/trends"),
  trendSignals: (filter: { keyword?: string; limit?: number } = {}) => {
    const q = new URLSearchParams();
    if (filter.keyword) q.set("keyword", filter.keyword);
    if (filter.limit) q.set("limit", String(filter.limit));
    const s = q.toString();
    return request<TrendSignal[]>(`/api/trends/signals${s ? `?${s}` : ""}`);
  },
  trendMomentum: () => request<TrendMomentum[]>("/api/trends/momentum"),
  trendSeeds: () => request<TrendSeed[]>("/api/trends/seeds"),
  addSeed: (keyword: string) => post<TrendSeed>("/api/trends/seeds", { keyword }),
  deleteSeed: (id: number) => del<{ deleted: number }>(`/api/trends/seeds/${id}`),
  fetchTrends: (body: { keyword?: string; all?: boolean } = {}) => post<{ job_id: number }>("/api/trends/fetch", body),

  competitors: () => request<Competitor[]>("/api/competitors"),
  competitorAnalysis: () => request<CompetitorAnalysis>("/api/competitors/analysis"),
  createCompetitor: (input: { name: string; handle?: string; platform?: string; url?: string; notes?: string }) =>
    post<Competitor>("/api/competitors", input),
  updateCompetitor: (id: number, input: { name: string; handle?: string; platform?: string; url?: string; notes?: string }) =>
    put<Competitor>(`/api/competitors/${id}`, input),
  deleteCompetitor: (id: number) => del<{ deleted: number }>(`/api/competitors/${id}`),
  addObservation: (id: number, input: {
    observed_on?: string; posts_last_30d?: number; reels_share?: number; avg_engagement?: number;
    price_band?: string; keywords?: string; notes?: string;
  }) => post<Observation>(`/api/competitors/${id}/observations`, input),

  campaigns: () => request<Campaign[]>("/api/campaigns"),
  createCampaign: (input: Partial<CampaignInput> & { name: string }) => post<Campaign>("/api/campaigns", input),
  updateCampaign: (id: number, input: Partial<CampaignInput>) => put<Campaign>(`/api/campaigns/${id}`, input),
  deleteCampaign: (id: number) => del<{ deleted: number }>(`/api/campaigns/${id}`),
  campaignItems: (id: number) => request<ContentItem[]>(`/api/campaigns/${id}/items`),

  items: (filter: { status?: string; campaign_id?: number; product_id?: number; has_asset?: boolean; limit?: number } = {}) => {
    const q = new URLSearchParams();
    if (filter.status) q.set("status", filter.status);
    if (filter.campaign_id) q.set("campaign_id", String(filter.campaign_id));
    if (filter.product_id) q.set("product_id", String(filter.product_id));
    if (filter.has_asset) q.set("has_asset", "1");
    if (filter.limit) q.set("limit", String(filter.limit));
    const s = q.toString();
    return request<ContentItem[]>(`/api/items${s ? `?${s}` : ""}`);
  },
  createItem: (input: { idea_id?: number; campaign_id?: number | null; product_id?: number | null;
    title?: string; format?: string; platform?: Platform }) => post<ContentItem>("/api/items", input),
  updateItem: (id: number, input: { title?: string; caption?: string; hashtags?: string;
    campaign_id?: number | null; scheduled_for?: string; format?: string; platform?: Platform }) =>
    put<ContentItem>(`/api/items/${id}`, input),
  deleteItem: (id: number) => del<{ deleted: number }>(`/api/items/${id}`),
  itemAction: (id: number, action: string, options: { note?: string; scheduled_for?: string;
    external_url?: string; force?: boolean } = {}) =>
    post<ContentItem>(`/api/items/${id}/action`, { action, ...options }),
  renderItem: (id: number) => post<{ job_id: number; item_id: number }>(`/api/items/${id}/render`),

  approvals: () => request<Approvals>("/api/approvals"),
  library: (filter: { format?: string; q?: string } = {}) => {
    const q = new URLSearchParams();
    if (filter.format) q.set("format", filter.format);
    if (filter.q) q.set("q", filter.q);
    const s = q.toString();
    return request<Library>(`/api/library${s ? `?${s}` : ""}`);
  },

  assets: () => request<Asset[]>("/api/assets"),
  deleteAsset: (id: number) => del<{ deleted: number }>(`/api/assets/${id}`),

  performance: () => request<PerformanceEntry[]>("/api/performance"),
  performanceSummary: () => request<PerformanceSummary>("/api/performance/summary"),
  recordPerformance: (input: { content_item_id: number; measured_on?: string; impressions?: number;
    reach?: number; likes?: number; comments?: number; saves?: number; shares?: number; follows?: number }) =>
    post<PerformanceEntry>("/api/performance", input),
  deletePerformance: (id: number) => del<{ deleted: number }>(`/api/performance/${id}`),

  job: (id: number) => request<Job>(`/api/jobs/${id}`),
  jobs: (filter: { kind?: string; limit?: number } = {}) => {
    const q = new URLSearchParams();
    if (filter.kind) q.set("kind", filter.kind);
    if (filter.limit) q.set("limit", String(filter.limit));
    const s = q.toString();
    return request<Job[]>(`/api/jobs${s ? `?${s}` : ""}`);
  },
};

export function bytes(n: number): string {
  if (!n) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const i = Math.min(units.length - 1, Math.floor(Math.log(n) / Math.log(1024)));
  return `${(n / 1024 ** i).toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

export function when(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value.includes("T") ? value : value.replace(" ", "T") + "Z");
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export function label(value: string): string {
  return value.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}
