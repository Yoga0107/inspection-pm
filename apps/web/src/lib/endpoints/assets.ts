import { api } from "@/lib/api";
import type { AssetNode } from "@/types";

export const assetsApi = {
  tree: (rootId?: string) => api.get<AssetNode[]>("/assets/tree", { params: rootId ? { root_id: rootId } : {} }),
  search: (q: string) => api.get<AssetNode[]>("/assets/search", { params: { q } }),
  get: (id: string) => api.get<AssetNode>(`/assets/${id}`),
  create: (payload: Partial<AssetNode> & { code: string; name: string; level: string }) =>
    api.post<AssetNode>("/assets", payload),
  remove: (id: string) => api.delete(`/assets/${id}`),
  restore: (id: string) => api.post<AssetNode>(`/assets/${id}/restore`),
};
