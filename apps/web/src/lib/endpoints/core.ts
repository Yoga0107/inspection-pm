import { api } from "@/lib/api";
import type { Me, Plant, DailySummary } from "@/types";

export const authApi = {
  login: (email: string, password: string) =>
    api.post<{ access_token: string; refresh_token: string }>("/auth/login", { email, password }),
  me: () => api.get<Me>("/me"),
  logout: () => api.post("/auth/logout"),
};

export const uploadsApi = {
  presign: (fileName: string, contentType: string) =>
    api.post<{ upload_url: string; object_key: string; expires_in: number }>("/uploads/presign", {
      file_name: fileName,
      content_type: contentType,
    }),
};

export const plantsApi = {
  list: () => api.get<Plant[]>("/plants"),
  create: (payload: { code: string; name: string; timezone?: string; address?: string }) =>
    api.post<Plant>("/plants", payload),
  update: (id: string, payload: Partial<{ name: string; timezone: string; address: string; is_active: boolean }>) =>
    api.patch<Plant>(`/plants/${id}`, payload),
};

export const reportsApi = {
  dailySummary: (date?: string) =>
    api.get<DailySummary>("/reports/daily-summary", { params: date ? { date_: date } : {} }),
  approvalQueue: (role: "supervisor" | "planner_manager") =>
    api.get<Array<{ id: string; asset_node_id: string; due_date: string; status: string }>>(
      "/reports/approval-queue",
      { params: { role } }
    ),
};