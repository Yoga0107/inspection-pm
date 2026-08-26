import { api } from "@/lib/api";
import type {
  Finding,
  FindingStatus,
  FindingDetail,
  FindingResolution,
  FindingResolutionDecision,
  ChecklistItem,
  Threshold,
  Schedule,
  AuditLogEntry,
  ImportBatch,
} from "@/types";

export interface ChecklistTemplate {
  id: string;
  name: string;
  applies_to_level: string;
  asset_type: string;
  is_active: boolean;
  version: number;
}

export const checklistTemplatesApi = {
  list: () => api.get<ChecklistTemplate[]>("/checklist-templates"),
  create: (payload: { name: string; applies_to_level: string; asset_type: string; is_active?: boolean }) =>
    api.post<ChecklistTemplate>("/checklist-templates", payload),
  update: (id: string, payload: Partial<Omit<ChecklistTemplate, "id">>) =>
    api.patch<ChecklistTemplate>(`/checklist-templates/${id}`, payload),
  remove: (id: string) => api.delete(`/checklist-templates/${id}`),
  restore: (id: string) => api.post<ChecklistTemplate>(`/checklist-templates/${id}/restore`),
};

export const findingsApi = {
  list: (params: { status_?: string; severity?: string } = {}) => api.get<Finding[]>("/findings", { params }),
  detail: (id: string) => api.get<FindingDetail>(`/findings/${id}`),
  updateStatus: (id: string, status: FindingStatus) => api.patch<Finding>(`/findings/${id}`, { status }),
  // Supervisor mengajukan usulan solusi -> finding pindah ke status solution_proposed.
  proposeResolution: (findingId: string, proposed_solution: string) =>
    api.post<FindingResolution>(`/findings/${findingId}/resolutions`, { proposed_solution }),
  // Daftar usulan solusi dari bawahan langsung yang menunggu feedback planner/manager ini.
  feedbackInbox: () => api.get<FindingResolution[]>("/findings/resolutions/inbox"),
  // Atasan memberi feedback: approved -> finding closed, needs_revision -> kembali ke acknowledged.
  giveFeedback: (resolutionId: string, decision: FindingResolutionDecision, feedback_note?: string) =>
    api.post<FindingResolution>(`/findings/resolutions/${resolutionId}/feedback`, { decision, feedback_note }),
};

export const checklistApi = {
  listItems: (assetType?: string) =>
    api.get<ChecklistItem[]>("/checklist-items", { params: assetType ? { asset_type: assetType } : {} }),
  createItem: (payload: {
    template_id: string;
    seq?: number;
    label: string;
    input_type: string;
    unit?: string | null;
    options?: Record<string, unknown> | null;
    is_required?: boolean;
  }) => api.post<ChecklistItem>("/checklist-items", payload),
  updateItem: (id: string, payload: Partial<ChecklistItem>) => api.patch<ChecklistItem>(`/checklist-items/${id}`, payload),
  removeItem: (id: string) => api.delete(`/checklist-items/${id}`),
  restoreItem: (id: string) => api.post<ChecklistItem>(`/checklist-items/${id}/restore`),
  getThresholds: (itemId: string) => api.get<Threshold[]>(`/checklist-items/${itemId}/thresholds`),
  replaceThresholds: (itemId: string, thresholds: Omit<Threshold, "id" | "item_id">[]) =>
    api.put<Threshold[]>(`/checklist-items/${itemId}/thresholds`, { thresholds }),
};

export const schedulesApi = {
  list: (assetNodeId?: string) => api.get<Schedule[]>("/schedules", { params: assetNodeId ? { asset_node_id: assetNodeId } : {} }),
  create: (payload: {
    asset_node_id: string;
    template_id: string;
    frequency: string;
    shift?: string;
    assigned_role?: string;
    assigned_user_id?: string;
  }) => api.post<Schedule>("/schedules", payload),
  update: (id: string, payload: Partial<Schedule>) => api.patch<Schedule>(`/schedules/${id}`, payload),
  remove: (id: string) => api.delete(`/schedules/${id}`),
};

export const importsApi = {
  // Tidak boleh dipakai lewat <a href> biasa -- endpoint ini butuh Bearer token,
  // sedangkan navigasi anchor browser tidak menyertakan Authorization header (401).
  // Gunakan downloadTemplate() di bawah, yang fetch via axios (interceptor JWT ikut)
  // lalu trigger download manual dari blob.
  downloadTemplate: async (entity: string) => {
    const res = await api.get(`/imports/template`, { params: { entity }, responseType: "blob" });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement("a");
    link.href = url;
    link.download = `${entity}_template.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
  validate: (entity: string, file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return api.post<{
      batch_id: string;
      total_rows: number;
      valid_rows: number;
      error_rows: { row: number; data: Record<string, string>; error: string }[];
      preview: Record<string, string>[];
    }>(`/imports/${entity}/validate`, formData, { headers: { "Content-Type": "multipart/form-data" } });
  },
  commit: (entity: string, batchId: string) =>
    api.post<{ created: number; updated: number; skipped_at_commit: number }>(
      `/imports/${entity}/commit`,
      null,
      { params: { batch_id: batchId } }
    ),
  history: () => api.get<ImportBatch[]>("/imports"),
};

export const auditLogsApi = {
  list: (params: { entity?: string; entity_id?: string; actor_id?: string } = {}) =>
    api.get<AuditLogEntry[]>("/audit-logs", { params }),
};