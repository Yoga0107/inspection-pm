// Tipe-tipe ini dijaga sinkron manual dengan schema Pydantic backend (app/schemas/*.py).
// PRD §7.1 menyarankan generate otomatis dari OpenAPI (openapi-typescript) ke
// packages/shared-contracts; untuk rilis ini tipe ditulis manual agar cepat jalan,
// TODO: gantikan dengan generator OpenAPI di iterasi berikutnya.

export type UserRole = "technician" | "supervisor" | "planner_manager" | "superadmin";

export interface Me {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  plant_id: string | null;
}

export interface ManagedUser {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  plant_id: string | null;
  // Atasan langsung: technician -> supervisor, supervisor -> planner_manager.
  // null untuk planner_manager & superadmin (tidak punya atasan).
  supervisor_id: string | null;
  is_active: boolean;
}

export interface Plant {
  id: string;
  code: string;
  name: string;
  timezone: string;
  address: string | null;
  is_active: boolean;
}

export type AssetLevel =
  | "system"
  | "sub_system"
  | "equipment"
  | "sub_equipment"
  | "specification_spare_part"
  | "spare_part";

// Urutan hierarki wajib: System > Sub System > Equipment > Sub Equipment >
// Specification/Spare Part > Spare Part. Dipakai untuk dropdown berjenjang
// (lihat admin/schedules/page.tsx) & label tampilan.
export const ASSET_LEVEL_ORDER: AssetLevel[] = [
  "system",
  "sub_system",
  "equipment",
  "sub_equipment",
  "specification_spare_part",
  "spare_part",
];

export const ASSET_LEVEL_LABEL: Record<AssetLevel, string> = {
  system: "System",
  sub_system: "Sub System",
  equipment: "Equipment",
  sub_equipment: "Sub Equipment",
  specification_spare_part: "Specification / Spare Part",
  spare_part: "Spare Part",
};

export interface AssetNode {
  id: string;
  plant_id: string;
  parent_id: string | null;
  code: string;
  name: string;
  level: AssetLevel;
  path: string;
  location: string | null;
  status: string | null;
}

export type InputType = "boolean" | "numeric" | "dropdown" | "text" | "photo";
export type ThresholdBand = "normal" | "critical" | "super_critical";
export type ThresholdOperator = "between" | "gt" | "gte" | "lt" | "lte" | "eq";

export interface ChecklistItem {
  id: string;
  template_id: string;
  seq: number;
  label: string;
  input_type: InputType;
  unit: string | null;
  options: { choices?: string[] } | null;
  is_required: boolean;
}

export interface Threshold {
  id: string;
  item_id: string;
  band: ThresholdBand;
  operator: ThresholdOperator;
  min_value: number | null;
  max_value: number | null;
  boolean_expected_value: boolean | null;
}

export type TaskStatus =
  | "pending"
  | "in_progress"
  | "submitted"
  | "supervisor_approved"
  | "planner_approved"
  | "rejected"
  | "overdue";

export type ApprovalDecision = "approved" | "rejected";

export interface Task {
  id: string;
  asset_node_id: string;
  template_id: string;
  assigned_user_id: string;
  due_date: string;
  shift: string | null;
  priority: string | null;
  status: TaskStatus;
  started_at: string | null;
  submitted_at: string | null;
}

export interface TaskDetail extends Task {
  draft_state: Record<string, unknown> | null;
  general_condition: string | null;
  findings_note: string | null;
  temporary_action: string | null;
  supervisor_decision: ApprovalDecision | null;
  supervisor_note: string | null;
  planner_decision: ApprovalDecision | null;
  planner_note: string | null;
}

export interface TaskBundleItem {
  task: Task;
  template_id: string;
  checklist_items: ChecklistItem[];
  thresholds: Threshold[];
}

export interface ChecklistAnswer {
  item_id: string;
  value_text?: string | null;
  value_number?: number | null;
  value_bool?: boolean | null;
  note?: string | null;
}

export interface SubmitPayload {
  answers: ChecklistAnswer[];
  general_condition: string;
  findings_note?: string;
  temporary_action?: string;
}

export type FindingSeverity = "critical" | "super_critical";
export type FindingStatus = "open" | "acknowledged" | "solution_proposed" | "closed";
export type FindingResolutionDecision = "pending_feedback" | "approved" | "needs_revision";

export interface Finding {
  id: string;
  task_id: string;
  asset_node_id: string;
  item_id: string;
  severity: FindingSeverity;
  description: string | null;
  status: FindingStatus;
  created_at: string;
  closed_at: string | null;
}

export interface FindingResultContext {
  value_text: string | null;
  value_number: number | null;
  value_bool: boolean | null;
  note: string | null;
}

export interface FindingTaskContext {
  id: string;
  due_date: string;
  submitted_at: string | null;
  assigned_user_id: string;
  assigned_user_name: string;
  general_condition: string | null;
  findings_note: string | null;
  temporary_action: string | null;
}

export interface FindingResolution {
  id: string;
  finding_id: string;
  proposed_by: string;
  proposed_by_name: string;
  proposed_solution: string;
  decision: FindingResolutionDecision;
  reviewed_by: string | null;
  reviewed_by_name: string | null;
  reviewed_at: string | null;
  feedback_note: string | null;
  created_at: string;
}

export interface FindingDetail {
  id: string;
  severity: FindingSeverity;
  description: string | null;
  status: FindingStatus;
  created_at: string;
  closed_at: string | null;
  asset_node_id: string;
  asset_path_label: string;
  item_id: string;
  item_label: string;
  item_unit: string | null;
  result: FindingResultContext | null;
  photo_urls: string[];
  task: FindingTaskContext;
  resolutions: FindingResolution[];
}

export interface DailySummary {
  date: string;
  total_tasks: number;
  completed_tasks: number;
  overdue_tasks: number;
  findings_critical: number;
  findings_super_critical: number;
  pending_supervisor_approval: number;
  pending_planner_approval: number;
}

export interface AuditLogEntry {
  id: string;
  plant_id: string | null;
  actor_id: string;
  entity: string;
  entity_id: string;
  action: string;
  diff: Record<string, unknown> | null;
  created_at: string;
}

export interface ImportBatch {
  id: string;
  entity: string;
  file_name: string;
  status: "validating" | "previewed" | "committed" | "failed";
  total_rows: number;
  success_rows: number;
  failed_rows: number;
  uploaded_at: string | null;
}

export interface Schedule {
  id: string;
  asset_node_id: string;
  template_id: string;
  frequency: string;
  shift: string | null;
  assigned_role: string | null;
  assigned_user_id: string | null;
  is_active: boolean;
}