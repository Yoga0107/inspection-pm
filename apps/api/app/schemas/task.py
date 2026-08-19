import uuid
from datetime import date, datetime
from pydantic import BaseModel

from app.models.task import TaskStatus, ApprovalDecision


class TaskOut(BaseModel):
    id: uuid.UUID
    asset_node_id: uuid.UUID
    template_id: uuid.UUID
    assigned_user_id: uuid.UUID
    due_date: date
    shift: str | None
    priority: str | None
    status: TaskStatus
    started_at: datetime | None
    submitted_at: datetime | None

    model_config = {"from_attributes": True}


class TaskDetailOut(TaskOut):
    draft_state: dict | None
    general_condition: str | None
    findings_note: str | None
    temporary_action: str | None
    supervisor_decision: ApprovalDecision | None
    supervisor_note: str | None
    planner_decision: ApprovalDecision | None
    planner_note: str | None


class DraftUpdateRequest(BaseModel):
    form_state: dict


class ChecklistAnswer(BaseModel):
    item_id: uuid.UUID
    value_text: str | None = None
    value_number: float | None = None
    value_bool: bool | None = None
    note: str | None = None


class SubmitRequest(BaseModel):
    answers: list[ChecklistAnswer]
    general_condition: str
    findings_note: str | None = None
    temporary_action: str | None = None


class ApprovalRequest(BaseModel):
    decision: ApprovalDecision
    note: str | None = None


class TaskBundleItem(BaseModel):
    task: TaskOut
    template_id: uuid.UUID
    checklist_items: list[dict]
    thresholds: list[dict]


class TaskBundleOut(BaseModel):
    tasks: list[TaskBundleItem]


class ResultAnswerOut(BaseModel):
    item_id: uuid.UUID
    label: str
    input_type: str
    unit: str | None
    value_text: str | None
    value_number: float | None
    value_bool: bool | None
    band: str | None
    note: str | None


class TaskResultsOut(BaseModel):
    task: TaskOut
    general_condition: str | None
    findings_note: str | None
    temporary_action: str | None
    answers: list[ResultAnswerOut]
    photos: list[dict]