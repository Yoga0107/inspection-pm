import uuid
from sqlalchemy.orm import Session

from app.models.audit import AuditLog, AuditAction


def write_audit_log(
    db: Session,
    *,
    actor_id: uuid.UUID,
    plant_id: uuid.UUID | None,
    entity: str,
    entity_id: uuid.UUID,
    action: AuditAction,
    diff: dict | None = None,
    import_batch_id: uuid.UUID | None = None,
) -> None:
    """
    PRD §4.8: setiap create/update/delete/restore/import pada data master, dan setiap
    submit/approval pada data transaksional, wajib tercatat di audit_logs.
    """
    log = AuditLog(
        actor_id=actor_id,
        plant_id=plant_id,
        entity=entity,
        entity_id=entity_id,
        action=action,
        diff=diff,
        import_batch_id=import_batch_id,
    )
    db.add(log)
