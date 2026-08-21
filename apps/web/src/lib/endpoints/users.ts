import { api } from "@/lib/api";
import type { ManagedUser, UserRole } from "@/types";

export const usersApi = {
  list: (params: { plant_id?: string; role?: UserRole } = {}) => api.get<ManagedUser[]>("/users", { params }),
  create: (payload: {
    email: string;
    password: string;
    full_name: string;
    role: UserRole;
    plant_id?: string | null;
    supervisor_id?: string | null;
  }) => api.post<ManagedUser>("/users", payload),
  update: (
    id: string,
    payload: Partial<{
      full_name: string;
      role: UserRole;
      plant_id: string | null;
      supervisor_id: string | null;
      is_active: boolean;
    }>
  ) => api.patch<ManagedUser>(`/users/${id}`, payload),
  resetPassword: (id: string, newPassword: string) => api.post(`/users/${id}/reset-password`, { new_password: newPassword }),
  deactivate: (id: string) => api.delete(`/users/${id}`),
  restore: (id: string) => api.post<ManagedUser>(`/users/${id}/restore`),
  // Dipakai halaman Jadwal Inspeksi (planner_manager/supervisor) untuk memilih penerima tugas.
  technicians: () => api.get<ManagedUser[]>("/users/technicians"),
  supervisors: () => api.get<ManagedUser[]>("/users/supervisors"),
};