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
}

export interface Product {
  id: number;
  name: string;
  sku: string;
  category: string;
  price: string;
  description: string;
  notes: string;
  created_at: string;
  images: ProductImage[];
}

export type ProductInput = Pick<Product, "name" | "sku" | "category" | "price" | "description" | "notes">;

export interface Brand {
  brand_name: string;
  positioning: string;
  tone: string;
  prohibited_claims: string;
}

export interface ZeroCost {
  enabled: boolean;
  paid_providers_configured: number;
}

export interface ActivityItem {
  message: string;
  created_at: string;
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

export const api = {
  health: () => request<{ status: string }>("/api/health"),
  hardware: () => request<Hardware>("/api/hardware"),
  zeroCost: () => request<ZeroCost>("/api/settings/zero-cost"),
  setZeroCost: (enabled: boolean) =>
    request<ZeroCost>("/api/settings/zero-cost", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    }),
  brand: () => request<Brand>("/api/brand"),
  saveBrand: (brand: Brand) =>
    request<Brand>("/api/brand", { method: "PUT", body: JSON.stringify(brand) }),
  products: () => request<Product[]>("/api/products"),
  product: (id: number) => request<Product>(`/api/products/${id}`),
  createProduct: (input: ProductInput) =>
    request<Product>("/api/products", { method: "POST", body: JSON.stringify(input) }),
  updateProduct: (id: number, input: ProductInput) =>
    request<Product>(`/api/products/${id}`, { method: "PUT", body: JSON.stringify(input) }),
  deleteProduct: (id: number) =>
    request<{ deleted: number }>(`/api/products/${id}`, { method: "DELETE" }),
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
};
