from sqlalchemy.orm import Session

from app.models.checklist import ChecklistItemThreshold, ThresholdBand, ThresholdOperator
from app.models.finding import Finding, FindingSeverity


def evaluate_numeric(value: float, thresholds: list[ChecklistItemThreshold]) -> ThresholdBand:
    """Cocokkan nilai numeric ke pita threshold (PRD §4.3 & §4.5). Default Normal jika tidak ada match."""
    # Urutkan super_critical & critical dulu supaya band yang lebih berat diprioritaskan saat overlap.
    priority = {ThresholdBand.super_critical: 0, ThresholdBand.critical: 1, ThresholdBand.normal: 2}
    for t in sorted(thresholds, key=lambda x: priority.get(x.band, 9)):
        if t.operator == ThresholdOperator.between and t.min_value is not None and t.max_value is not None:
            if t.min_value <= value <= t.max_value:
                return t.band
        elif t.operator == ThresholdOperator.gt and t.min_value is not None and value > t.min_value:
            return t.band
        elif t.operator == ThresholdOperator.gte and t.min_value is not None and value >= t.min_value:
            return t.band
        elif t.operator == ThresholdOperator.lt and t.max_value is not None and value < t.max_value:
            return t.band
        elif t.operator == ThresholdOperator.lte and t.max_value is not None and value <= t.max_value:
            return t.band
        elif t.operator == ThresholdOperator.eq and t.min_value is not None and value == t.min_value:
            return t.band
    return ThresholdBand.normal


def evaluate_boolean(value: bool, thresholds: list[ChecklistItemThreshold]) -> ThresholdBand:
    """Untuk tipe boolean: nilai selain yang diharapkan otomatis masuk band terkait (PRD §4.3)."""
    for t in thresholds:
        if t.boolean_expected_value is not None:
            if value == t.boolean_expected_value:
                return ThresholdBand.normal
            return t.band
    return ThresholdBand.normal


def maybe_create_finding(
    db: Session,
    *,
    plant_id,
    task_id,
    asset_node_id,
    item_id,
    band: ThresholdBand,
    description: str | None,
) -> Finding | None:
    """PRD §4.5: item yang jatuh ke pita Critical/Super Critical otomatis membuat Finding."""
    if band == ThresholdBand.normal:
        return None
    severity = FindingSeverity.super_critical if band == ThresholdBand.super_critical else FindingSeverity.critical
    finding = Finding(
        plant_id=plant_id,
        task_id=task_id,
        asset_node_id=asset_node_id,
        item_id=item_id,
        severity=severity,
        description=description,
    )
    db.add(finding)
    return finding
