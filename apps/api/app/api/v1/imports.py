import csv
import hashlib
import io
import re
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_scoped_db, require_roles
from app.models.plant import UserRole, User
from app.models.asset import AssetNode, AssetLevel
from app.models.checklist import (
    ChecklistItem, ChecklistItemThreshold, ChecklistTemplate,
    InputType, ThresholdBand, ThresholdOperator,
)
from app.models.schedule import InspectionSchedule
from app.models.audit import ImportBatch, ImportEntity, ImportStatus, AuditAction
from app.services.audit import write_audit_log

router = APIRouter(prefix="/imports", tags=["imports"])

# Equipment tree diimpor sebagai baris hierarkis lebar: satu baris = satu jalur penuh
# dari System sampai ke leaf-nya (bisa berhenti di level manapun, mis. Spare Part yang
# tidak punya Specification_Spare_Part di antaranya -- kolom itu boleh dikosongkan).
# Baris dengan System/Sub System/Equipment yang sama akan berbagi node leluhur yang sama
# (idempotent -- tidak membuat duplikat System/Equipment tiap kali diimpor ulang).
ASSET_HIERARCHY_COLUMNS: list[tuple[str, AssetLevel]] = [
    ("System", AssetLevel.system),
    ("Sub System", AssetLevel.sub_system),
    ("Equipment", AssetLevel.equipment),
    ("Sub_Equipment", AssetLevel.sub_equipment),
    ("Specification_Spare_Part", AssetLevel.specification_spare_part),
    ("Spare_Part", AssetLevel.spare_part),
]

# Kolom wajib per entitas (PRD §4.3.1) - dipakai untuk template & validasi.
TEMPLATE_COLUMNS: dict[str, list[str]] = {
    "asset_nodes": [c for c, _ in ASSET_HIERARCHY_COLUMNS] + ["Location", "Status"],
    "checklist_items": ["template_id", "seq", "label", "input_type", "unit", "is_required"],
    "checklist_item_thresholds": ["item_id", "band", "operator", "min_value", "max_value", "boolean_expected_value"],
    "inspection_schedules": ["asset_node_id", "template_id", "frequency", "shift", "assigned_role", "assigned_user_id"],
}


@router.get("/template")
def download_template(
    entity: str,
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    if entity not in TEMPLATE_COLUMNS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Entity import tidak dikenal")
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(TEMPLATE_COLUMNS[entity])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={entity}_template.csv"},
    )


# ============================================================================
# Validators - satu fungsi per entity. Mengembalikan (ok, alasan_error).
# Semua referensi silang (FK) divalidasi ada dan berada di plant yang sama,
# supaya commit_import tidak pernah gagal karena FK yang tidak ditemukan.
# ============================================================================

def _parse_bool(raw: str | None) -> bool | None:
    if raw is None or raw == "":
        return None
    return str(raw).strip().lower() in ("1", "true", "yes", "y", "ya")


def _parse_float(raw: str | None) -> float | None:
    if raw is None or raw == "":
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def _row_hierarchy_path(row: dict) -> list[tuple[str, AssetLevel, str]]:
    """
    Ekstrak jalur (col_name, level, value) dari baris CSV. Kolom yang kosong di TENGAH
    (mis. Specification_Spare_Part kosong tapi Spare_Part terisi) dilewati -- bukan
    dianggap error -- sehingga Spare_Part langsung menempel sebagai anak dari
    Sub_Equipment. Ini konvensi yang dipakai data lapangan sesungguhnya.
    """
    path = []
    for col_name, level in ASSET_HIERARCHY_COLUMNS:
        value = (row.get(col_name) or "").strip()
        if value:
            path.append((col_name, level, value))
    return path


def _validate_asset_nodes_row(row: dict, plant_id, db: Session) -> tuple[bool, str | None]:
    if not (row.get("System") or "").strip():
        return False, "Kolom 'System' wajib diisi (root hierarki)"
    return True, None


def _validate_checklist_items_row(row: dict, plant_id, db: Session) -> tuple[bool, str | None]:
    if not row.get("template_id") or not row.get("label") or not row.get("input_type"):
        return False, "template_id, label, dan input_type wajib diisi"
    try:
        template_id = uuid.UUID(row["template_id"])
    except ValueError:
        return False, "template_id bukan UUID yang valid"
    template = db.scalar(
        select(ChecklistTemplate).where(ChecklistTemplate.id == template_id, ChecklistTemplate.plant_id == plant_id,
                                         ChecklistTemplate.deleted_at.is_(None))
    )
    if not template:
        return False, f"template_id '{row['template_id']}' tidak ditemukan di plant ini"
    try:
        InputType(row["input_type"])
    except ValueError:
        return False, f"input_type '{row['input_type']}' tidak valid"
    if row.get("seq") and not row["seq"].strip().lstrip("-").isdigit():
        return False, "seq harus berupa angka"
    return True, None


def _validate_checklist_item_thresholds_row(row: dict, plant_id, db: Session) -> tuple[bool, str | None]:
    if not row.get("item_id") or not row.get("band") or not row.get("operator"):
        return False, "item_id, band, dan operator wajib diisi"
    try:
        item_id = uuid.UUID(row["item_id"])
    except ValueError:
        return False, "item_id bukan UUID yang valid"
    item = db.scalar(
        select(ChecklistItem).where(ChecklistItem.id == item_id, ChecklistItem.plant_id == plant_id,
                                     ChecklistItem.deleted_at.is_(None))
    )
    if not item:
        return False, f"item_id '{row['item_id']}' tidak ditemukan di plant ini"
    try:
        ThresholdBand(row["band"])
    except ValueError:
        return False, f"band '{row['band']}' tidak valid"
    try:
        operator = ThresholdOperator(row["operator"])
    except ValueError:
        return False, f"operator '{row['operator']}' tidak valid"
    if operator == ThresholdOperator.between and (_parse_float(row.get("min_value")) is None or _parse_float(row.get("max_value")) is None):
        return False, "operator 'between' butuh min_value dan max_value"
    if operator in (ThresholdOperator.gt, ThresholdOperator.gte) and _parse_float(row.get("min_value")) is None:
        return False, f"operator '{operator.value}' butuh min_value"
    if operator in (ThresholdOperator.lt, ThresholdOperator.lte) and _parse_float(row.get("max_value")) is None:
        return False, f"operator '{operator.value}' butuh max_value"
    return True, None


def _validate_inspection_schedules_row(row: dict, plant_id, db: Session) -> tuple[bool, str | None]:
    if not row.get("asset_node_id") or not row.get("template_id") or not row.get("frequency"):
        return False, "asset_node_id, template_id, dan frequency wajib diisi"
    try:
        asset_node_id = uuid.UUID(row["asset_node_id"])
        template_id = uuid.UUID(row["template_id"])
    except ValueError:
        return False, "asset_node_id / template_id bukan UUID yang valid"
    asset = db.scalar(select(AssetNode).where(AssetNode.id == asset_node_id, AssetNode.plant_id == plant_id,
                                               AssetNode.deleted_at.is_(None)))
    if not asset:
        return False, f"asset_node_id '{row['asset_node_id']}' tidak ditemukan di plant ini"
    template = db.scalar(select(ChecklistTemplate).where(ChecklistTemplate.id == template_id,
                                                           ChecklistTemplate.plant_id == plant_id,
                                                           ChecklistTemplate.deleted_at.is_(None)))
    if not template:
        return False, f"template_id '{row['template_id']}' tidak ditemukan di plant ini"
    if row.get("assigned_user_id"):
        try:
            assigned_user_id = uuid.UUID(row["assigned_user_id"])
        except ValueError:
            return False, "assigned_user_id bukan UUID yang valid"
        user = db.scalar(select(User).where(User.id == assigned_user_id, User.plant_id == plant_id,
                                             User.deleted_at.is_(None)))
        if not user:
            return False, f"assigned_user_id '{row['assigned_user_id']}' tidak ditemukan di plant ini"
    return True, None


VALIDATORS = {
    "asset_nodes": _validate_asset_nodes_row,
    "checklist_items": _validate_checklist_items_row,
    "checklist_item_thresholds": _validate_checklist_item_thresholds_row,
    "inspection_schedules": _validate_inspection_schedules_row,
}


@router.post("/{entity}/validate")
async def validate_import(
    entity: str,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
    file: UploadFile = File(...),
):
    if entity not in TEMPLATE_COLUMNS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Entity import tidak dikenal")
    if current_user.plant_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Pilih plant target sebelum import (corporate-level)")

    content = (await file.read()).decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content))
    rows = list(reader)

    validator = VALIDATORS.get(entity)
    valid_rows, error_rows = [], []
    for idx, row in enumerate(rows, start=2):  # baris 1 = header
        if validator:
            ok, reason = validator(row, current_user.plant_id, db)
        else:
            ok, reason = True, None
        if ok:
            valid_rows.append(row)
        else:
            error_rows.append({"row": idx, "data": row, "error": reason})

    batch = ImportBatch(
        plant_id=current_user.plant_id,
        entity=ImportEntity(entity),
        file_name=file.filename or "upload.csv",
        uploaded_by=current_user.id,
        total_rows=len(rows),
        success_rows=len(valid_rows),
        failed_rows=len(error_rows),
        status=ImportStatus.previewed,
        error_report={"errors": error_rows, "preview_valid_rows": valid_rows},
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)

    return {
        "batch_id": str(batch.id),
        "total_rows": batch.total_rows,
        "valid_rows": len(valid_rows),
        "error_rows": error_rows,
        "preview": valid_rows[:50],
    }


# ============================================================================
# Commit - upsert per entity. Semua baris di sini sudah lolos validate(),
# sehingga FK yang dirujuk dijamin ada (kecuali diubah/dihapus di antara
# waktu validate dan commit - kasus ini ditangani per-row dengan skip + catat).
# ============================================================================

def _slugify_code(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip()).strip("-").upper()
    return slug or "NODE"


def _generate_asset_code(value: str, parent: AssetNode | None) -> str:
    """
    Kode dibuat otomatis dari nama node + hash pendek dari parent, karena format CSV
    hierarkis tidak menyediakan kolom 'code' eksplisit per node (beda dari baris
    System/Sub System/Equipment yang sama akan menghasilkan kode yang sama pula secara
    deterministik -- konsisten dengan get-or-create di bawah, aman untuk re-import).
    """
    slug = _slugify_code(value)
    parent_key = str(parent.id) if parent else "root"
    suffix = hashlib.md5(parent_key.encode()).hexdigest()[:6].upper()
    return f"{slug}-{suffix}"[:64]


def _commit_asset_nodes(rows: list[dict], batch: ImportBatch, db: Session, actor_id) -> tuple[int, int, list[dict]]:
    created = updated = 0
    skipped = []

    for row in rows:
        path = _row_hierarchy_path(row)
        if not path:
            skipped.append({"data": row, "error": "Tidak ada level hierarki terisi"})
            continue

        parent: AssetNode | None = None
        parent_path = ""
        for idx, (_col_name, level, value) in enumerate(path):
            is_leaf = idx == len(path) - 1

            existing = db.scalar(
                select(AssetNode).where(
                    AssetNode.plant_id == batch.plant_id,
                    AssetNode.parent_id == (parent.id if parent else None),
                    AssetNode.name == value,
                    AssetNode.level == level,
                    AssetNode.deleted_at.is_(None),
                )
            )

            if existing:
                node = existing
                if is_leaf and (row.get("Location") or row.get("Status")):
                    if row.get("Location"):
                        node.location = row["Location"]
                    if row.get("Status"):
                        node.status = row["Status"]
                    updated += 1
                    write_audit_log(db, actor_id=actor_id, plant_id=batch.plant_id, entity="asset_nodes",
                                     entity_id=node.id, action=AuditAction.update, diff={"after": row},
                                     import_batch_id=batch.id)
                # Node perantara (System/Sub System/dst) yang sudah ada dan node leaf
                # tanpa perubahan Location/Status tidak dihitung update -- hanya dipakai
                # ulang sebagai parent untuk level berikutnya (idempotent, tanpa noise).
            else:
                code = _generate_asset_code(value, parent)
                new_path = f"{parent_path}.{code}" if parent_path else code
                node = AssetNode(
                    plant_id=batch.plant_id, parent_id=parent.id if parent else None,
                    code=code, name=value, level=level, path=new_path,
                    location=row.get("Location") if is_leaf else None,
                    status=row.get("Status") if is_leaf else None,
                )
                db.add(node)
                db.flush()
                created += 1
                write_audit_log(db, actor_id=actor_id, plant_id=batch.plant_id, entity="asset_nodes",
                                 entity_id=node.id, action=AuditAction.create, diff={"after": row},
                                 import_batch_id=batch.id)

            parent = node
            parent_path = node.path

    return created, updated, skipped


def _commit_checklist_items(rows: list[dict], batch: ImportBatch, db: Session, actor_id) -> tuple[int, int, list[dict]]:
    created = updated = 0
    skipped = []
    for row in rows:
        template_id = uuid.UUID(row["template_id"])
        template = db.get(ChecklistTemplate, template_id)
        if not template or template.deleted_at is not None or template.plant_id != batch.plant_id:
            skipped.append({"data": row, "error": "template_id tidak ditemukan lagi saat commit"})
            continue
        # Upsert key: (template_id, label) -- tidak ada kolom kode unik utk checklist item.
        existing = db.scalar(
            select(ChecklistItem).where(
                ChecklistItem.template_id == template_id, ChecklistItem.label == row["label"],
                ChecklistItem.deleted_at.is_(None),
            )
        )
        is_required = _parse_bool(row.get("is_required"))
        seq = int(row["seq"]) if row.get("seq") else 0
        if existing:
            existing.seq = seq
            existing.input_type = InputType(row["input_type"])
            existing.unit = row.get("unit") or None
            if is_required is not None:
                existing.is_required = is_required
            updated += 1
            write_audit_log(db, actor_id=actor_id, plant_id=batch.plant_id, entity="checklist_items",
                             entity_id=existing.id, action=AuditAction.update, diff={"after": row},
                             import_batch_id=batch.id)
        else:
            item = ChecklistItem(
                plant_id=batch.plant_id, template_id=template_id, seq=seq, label=row["label"],
                input_type=InputType(row["input_type"]), unit=row.get("unit") or None,
                is_required=is_required if is_required is not None else True,
            )
            db.add(item)
            db.flush()
            created += 1
            write_audit_log(db, actor_id=actor_id, plant_id=batch.plant_id, entity="checklist_items",
                             entity_id=item.id, action=AuditAction.create, diff={"after": row},
                             import_batch_id=batch.id)
    return created, updated, skipped


def _commit_checklist_item_thresholds(rows: list[dict], batch: ImportBatch, db: Session, actor_id) -> tuple[int, int, list[dict]]:
    created = updated = 0
    skipped = []
    for row in rows:
        item_id = uuid.UUID(row["item_id"])
        item = db.get(ChecklistItem, item_id)
        if not item or item.deleted_at is not None or item.plant_id != batch.plant_id:
            skipped.append({"data": row, "error": "item_id tidak ditemukan lagi saat commit"})
            continue
        band = ThresholdBand(row["band"])
        # Upsert key: (item_id, band) -- satu pita per item digantikan, band lain tetap.
        existing = db.scalar(
            select(ChecklistItemThreshold).where(
                ChecklistItemThreshold.item_id == item_id, ChecklistItemThreshold.band == band,
                ChecklistItemThreshold.deleted_at.is_(None),
            )
        )
        values = dict(
            operator=ThresholdOperator(row["operator"]),
            min_value=_parse_float(row.get("min_value")),
            max_value=_parse_float(row.get("max_value")),
            boolean_expected_value=_parse_bool(row.get("boolean_expected_value")),
        )
        if existing:
            for field, value in values.items():
                setattr(existing, field, value)
            updated += 1
            write_audit_log(db, actor_id=actor_id, plant_id=batch.plant_id, entity="checklist_item_thresholds",
                             entity_id=existing.id, action=AuditAction.update, diff={"after": row},
                             import_batch_id=batch.id)
        else:
            threshold = ChecklistItemThreshold(plant_id=batch.plant_id, item_id=item_id, band=band, **values)
            db.add(threshold)
            db.flush()
            created += 1
            write_audit_log(db, actor_id=actor_id, plant_id=batch.plant_id, entity="checklist_item_thresholds",
                             entity_id=threshold.id, action=AuditAction.create, diff={"after": row},
                             import_batch_id=batch.id)
    return created, updated, skipped


def _commit_inspection_schedules(rows: list[dict], batch: ImportBatch, db: Session, actor_id) -> tuple[int, int, list[dict]]:
    created = updated = 0
    skipped = []
    for row in rows:
        asset_node_id = uuid.UUID(row["asset_node_id"])
        template_id = uuid.UUID(row["template_id"])
        asset = db.get(AssetNode, asset_node_id)
        template = db.get(ChecklistTemplate, template_id)
        if not asset or asset.deleted_at is not None or asset.plant_id != batch.plant_id:
            skipped.append({"data": row, "error": "asset_node_id tidak ditemukan lagi saat commit"})
            continue
        if not template or template.deleted_at is not None or template.plant_id != batch.plant_id:
            skipped.append({"data": row, "error": "template_id tidak ditemukan lagi saat commit"})
            continue
        assigned_user_id = uuid.UUID(row["assigned_user_id"]) if row.get("assigned_user_id") else None

        # Upsert key: (asset_node_id, template_id) -- satu jadwal aktif per pasangan aset+template.
        existing = db.scalar(
            select(InspectionSchedule).where(
                InspectionSchedule.asset_node_id == asset_node_id, InspectionSchedule.template_id == template_id,
                InspectionSchedule.deleted_at.is_(None),
            )
        )
        if existing:
            existing.frequency = row["frequency"]
            existing.shift = row.get("shift") or None
            existing.assigned_role = row.get("assigned_role") or None
            existing.assigned_user_id = assigned_user_id
            updated += 1
            write_audit_log(db, actor_id=actor_id, plant_id=batch.plant_id, entity="inspection_schedules",
                             entity_id=existing.id, action=AuditAction.update, diff={"after": row},
                             import_batch_id=batch.id)
        else:
            schedule = InspectionSchedule(
                plant_id=batch.plant_id, asset_node_id=asset_node_id, template_id=template_id,
                frequency=row["frequency"], shift=row.get("shift") or None,
                assigned_role=row.get("assigned_role") or None, assigned_user_id=assigned_user_id,
                created_by_id=actor_id,
            )
            db.add(schedule)
            db.flush()
            created += 1
            write_audit_log(db, actor_id=actor_id, plant_id=batch.plant_id, entity="inspection_schedules",
                             entity_id=schedule.id, action=AuditAction.create, diff={"after": row},
                             import_batch_id=batch.id)
    return created, updated, skipped


COMMIT_HANDLERS = {
    "asset_nodes": _commit_asset_nodes,
    "checklist_items": _commit_checklist_items,
    "checklist_item_thresholds": _commit_checklist_item_thresholds,
    "inspection_schedules": _commit_inspection_schedules,
}


@router.post("/{entity}/commit")
def commit_import(
    entity: str,
    batch_id: uuid.UUID,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    batch = db.get(ImportBatch, batch_id)
    if not batch or batch.status != ImportStatus.previewed:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Batch tidak ditemukan atau belum divalidasi")

    handler = COMMIT_HANDLERS.get(entity)
    if not handler:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Entity import tidak dikenal")

    valid_rows = (batch.error_report or {}).get("preview_valid_rows", [])
    created, updated, skipped = handler(valid_rows, batch, db, current_user.id)

    batch.status = ImportStatus.committed
    # Simpan baris yang di-skip saat commit (FK hilang di antara validate & commit) agar terlihat di riwayat.
    report = dict(batch.error_report or {})
    if skipped:
        report["skipped_at_commit"] = skipped
    batch.error_report = report
    db.commit()

    return {
        "batch_id": str(batch.id), "created": created, "updated": updated,
        "skipped_at_commit": len(skipped), "failed_at_validate": batch.failed_rows,
    }


@router.get("")
def list_import_batches(
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    stmt = select(ImportBatch).order_by(ImportBatch.uploaded_at.desc())
    batches = db.scalars(stmt).all()
    return [
        {"id": str(b.id), "entity": b.entity.value, "file_name": b.file_name, "status": b.status.value,
         "total_rows": b.total_rows, "success_rows": b.success_rows, "failed_rows": b.failed_rows,
         "uploaded_at": b.uploaded_at.isoformat() if b.uploaded_at else None}
        for b in batches
    ]


@router.get("/{batch_id}")
def get_import_batch(
    batch_id: uuid.UUID,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    batch = db.get(ImportBatch, batch_id)
    if not batch:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Batch tidak ditemukan")
    return {
        "id": str(batch.id), "entity": batch.entity.value, "file_name": batch.file_name,
        "status": batch.status.value, "total_rows": batch.total_rows,
        "success_rows": batch.success_rows, "failed_rows": batch.failed_rows,
        "error_report": batch.error_report,
    }