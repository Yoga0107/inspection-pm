import { api } from "@/lib/api";
import type { Task, TaskDetail, TaskBundleItem, SubmitPayload, ApprovalDecision } from "@/types";

export interface ResultAnswer {
  item_id: string;
  label: string;
  input_type: string;
  unit: string | null;
  value_text: string | null;
  value_number: number | null;
  value_bool: boolean | null;
  band: string | null;
  note: string | null;
}

export interface TaskResults {
  task: Task;
  general_condition: string | null;
  findings_note: string | null;
  temporary_action: string | null;
  answers: ResultAnswer[];
  photos: { id: string; object_key: string; caption: string | null }[];
}

export const tasksApi = {
  list: (params: { date_?: string; status_?: string; shift?: string } = {}) =>
    api.get<Task[]>("/tasks", { params }),
  bundle: () => api.get<{ tasks: TaskBundleItem[] }>("/tasks/bundle"),
  get: (id: string) => api.get<TaskDetail>(`/tasks/${id}`),
  results: (id: string) => api.get<TaskResults>(`/tasks/${id}/results`),
  start: (id: string) => api.patch<Task>(`/tasks/${id}/start`),
  saveDraft: (id: string, formState: Record<string, unknown>) =>
    api.put<Task>(`/tasks/${id}/draft`, { form_state: formState }),
  submit: (id: string, payload: SubmitPayload, idempotencyKey: string) =>
    api.post<Task>(`/tasks/${id}/submit`, payload, {
      headers: { "Idempotency-Key": idempotencyKey },
    }),
  approveSupervisor: (id: string, decision: ApprovalDecision, note?: string) =>
    api.patch<Task>(`/tasks/${id}/approve/supervisor`, { decision, note }),
  approvePlanner: (id: string, decision: ApprovalDecision, note?: string) =>
    api.patch<Task>(`/tasks/${id}/approve/planner`, { decision, note }),
};