"""initial schema - plants, users, equipment tree, checklist, tasks, findings, audit (PRD v1.0)

Revision ID: 0001_initial
Revises:
Create Date: 2026-08-12
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Extensions dibutuhkan PRD §7 (ltree utk equipment tree, pg_trgm utk pencarian aset)
    op.execute("CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\"")
    op.execute("CREATE EXTENSION IF NOT EXISTS ltree")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    # --- plants ---------------------------------------------------------
    op.create_table(
        "plants",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(32), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="Asia/Jakarta"),
        sa.Column("address", sa.String(500)),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", pg.UUID(as_uuid=True)),
    )

    # --- users ------------------------------------------------------------
    user_role = pg.ENUM("technician", "supervisor", "planner_manager", name="user_role")
    op.create_table(
        "users",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("role", user_role, nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("plant_id", pg.UUID(as_uuid=True), sa.ForeignKey("plants.id"), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", pg.UUID(as_uuid=True)),
    )
    op.create_foreign_key("fk_plants_deleted_by_users", "plants", "users", ["deleted_by"], ["id"])
    op.create_index("ix_users_plant_id", "users", ["plant_id"])

    # --- asset_nodes (equipment tree) -------------------------------------
    asset_level = pg.ENUM("system", "sub_system", "equipment", "sub_equipment", "spare_part", name="asset_level")
    op.create_table(
        "asset_nodes",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("plant_id", pg.UUID(as_uuid=True), sa.ForeignKey("plants.id"), nullable=False),
        sa.Column("parent_id", pg.UUID(as_uuid=True), sa.ForeignKey("asset_nodes.id"), nullable=True),
        sa.Column("code", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("level", asset_level, nullable=False),
        sa.Column("path", sa.Text, nullable=False),
        sa.Column("location", sa.String(255)),
        sa.Column("status", sa.String(64)),
        sa.Column("node_metadata", pg.JSONB),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", pg.UUID(as_uuid=True), sa.ForeignKey("users.id")),
    )
    op.create_index("ix_asset_nodes_plant_id", "asset_nodes", ["plant_id"])
    op.create_index("ix_asset_nodes_parent_id", "asset_nodes", ["parent_id"])
    op.create_index("ix_asset_nodes_deleted_at", "asset_nodes", ["deleted_at"])
    # SQLAlchemy core tidak punya tipe LTREE bawaan -> kolom dibuat sbg TEXT lalu
    # dikonversi ke ltree via raw SQL (extension sudah dibuat di awal migration).
    op.execute("ALTER TABLE asset_nodes ALTER COLUMN path TYPE ltree USING path::ltree")
    op.execute("CREATE INDEX ix_asset_nodes_path_gist ON asset_nodes USING GIST (path)")
    op.execute("CREATE INDEX ix_asset_nodes_name_trgm ON asset_nodes USING GIN (name gin_trgm_ops)")

    # --- checklist_templates / items / thresholds --------------------------
    op.create_table(
        "checklist_templates",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("plant_id", pg.UUID(as_uuid=True), sa.ForeignKey("plants.id"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("applies_to_level", sa.String(32), nullable=False),
        sa.Column("asset_type", sa.String(128), nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", pg.UUID(as_uuid=True), sa.ForeignKey("users.id")),
    )
    op.create_index("ix_checklist_templates_plant_id", "checklist_templates", ["plant_id"])

    input_type = pg.ENUM("boolean", "numeric", "dropdown", "text", "photo", name="input_type")
    op.create_table(
        "checklist_items",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("plant_id", pg.UUID(as_uuid=True), sa.ForeignKey("plants.id"), nullable=False),
        sa.Column("template_id", pg.UUID(as_uuid=True), sa.ForeignKey("checklist_templates.id"), nullable=False),
        sa.Column("seq", sa.Integer, server_default="0"),
        sa.Column("label", sa.String(255), nullable=False),
        sa.Column("input_type", input_type, nullable=False),
        sa.Column("unit", sa.String(32)),
        sa.Column("options", pg.JSONB),
        sa.Column("is_required", sa.Boolean, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", pg.UUID(as_uuid=True), sa.ForeignKey("users.id")),
    )
    op.create_index("ix_checklist_items_plant_id", "checklist_items", ["plant_id"])
    op.create_index("ix_checklist_items_template_id", "checklist_items", ["template_id"])
    op.create_index("ix_checklist_items_template_deleted", "checklist_items", ["template_id", "deleted_at"])

    threshold_band = pg.ENUM("normal", "critical", "super_critical", name="threshold_band")
    threshold_operator = pg.ENUM("between", "gt", "gte", "lt", "lte", "eq", name="threshold_operator")
    op.create_table(
        "checklist_item_thresholds",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("plant_id", pg.UUID(as_uuid=True), sa.ForeignKey("plants.id"), nullable=False),
        sa.Column("item_id", pg.UUID(as_uuid=True), sa.ForeignKey("checklist_items.id"), nullable=False),
        sa.Column("band", threshold_band, nullable=False),
        sa.Column("operator", threshold_operator, nullable=False),
        sa.Column("min_value", sa.Numeric),
        sa.Column("max_value", sa.Numeric),
        sa.Column("boolean_expected_value", sa.Boolean),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", pg.UUID(as_uuid=True), sa.ForeignKey("users.id")),
    )
    op.create_index("ix_checklist_item_thresholds_plant_id", "checklist_item_thresholds", ["plant_id"])
    op.create_index("ix_checklist_item_thresholds_item_band", "checklist_item_thresholds", ["item_id", "band"])

    # --- inspection_schedules ---------------------------------------------
    op.create_table(
        "inspection_schedules",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("plant_id", pg.UUID(as_uuid=True), sa.ForeignKey("plants.id"), nullable=False),
        sa.Column("asset_node_id", pg.UUID(as_uuid=True), sa.ForeignKey("asset_nodes.id"), nullable=False),
        sa.Column("template_id", pg.UUID(as_uuid=True), sa.ForeignKey("checklist_templates.id"), nullable=False),
        sa.Column("frequency", sa.String(64), nullable=False),
        sa.Column("shift", sa.String(32)),
        sa.Column("assigned_role", sa.String(32)),
        sa.Column("assigned_user_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id")),
        sa.Column("created_by_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("is_active", sa.Boolean, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", pg.UUID(as_uuid=True), sa.ForeignKey("users.id")),
    )
    op.create_index("ix_inspection_schedules_plant_id", "inspection_schedules", ["plant_id"])
    op.create_index("ix_inspection_schedules_asset_node_id", "inspection_schedules", ["asset_node_id"])

    # --- inspection_tasks (TIDAK ada soft delete - retensi 3 tahun) --------
    task_status = pg.ENUM(
        "pending", "in_progress", "submitted", "supervisor_approved",
        "planner_approved", "rejected", "overdue", name="task_status",
    )
    approval_decision = pg.ENUM("approved", "rejected", name="approval_decision")
    approval_decision_planner = pg.ENUM("approved", "rejected", name="approval_decision_planner")
    op.create_table(
        "inspection_tasks",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("plant_id", pg.UUID(as_uuid=True), sa.ForeignKey("plants.id"), nullable=False),
        sa.Column("schedule_id", pg.UUID(as_uuid=True), sa.ForeignKey("inspection_schedules.id"), nullable=False),
        sa.Column("asset_node_id", pg.UUID(as_uuid=True), sa.ForeignKey("asset_nodes.id"), nullable=False),
        sa.Column("template_id", pg.UUID(as_uuid=True), sa.ForeignKey("checklist_templates.id"), nullable=False),
        sa.Column("assigned_user_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("due_date", sa.Date, nullable=False),
        sa.Column("shift", sa.String(32)),
        sa.Column("priority", sa.String(32)),
        sa.Column("status", task_status, nullable=False, server_default="pending"),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("submitted_at", sa.DateTime(timezone=True)),
        sa.Column("supervisor_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id")),
        sa.Column("supervisor_decision", approval_decision),
        sa.Column("supervisor_decided_at", sa.DateTime(timezone=True)),
        sa.Column("supervisor_note", sa.Text),
        sa.Column("planner_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id")),
        sa.Column("planner_decision", approval_decision_planner),
        sa.Column("planner_decided_at", sa.DateTime(timezone=True)),
        sa.Column("planner_note", sa.Text),
        sa.Column("draft_state", pg.JSONB),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_inspection_tasks_plant_assignee_due_status", "inspection_tasks",
                     ["plant_id", "assigned_user_id", "due_date", "status"])
    op.create_index("ix_inspection_tasks_plant_supervisor_status", "inspection_tasks",
                     ["plant_id", "supervisor_id", "status"])
    op.create_index("ix_inspection_tasks_plant_planner_status", "inspection_tasks",
                     ["plant_id", "planner_id", "status"])

    # --- inspection_results / inspection_photos (transaksional) ------------
    result_band = pg.ENUM("normal", "critical", "super_critical", name="result_band")
    op.create_table(
        "inspection_results",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("plant_id", pg.UUID(as_uuid=True), sa.ForeignKey("plants.id"), nullable=False),
        sa.Column("task_id", pg.UUID(as_uuid=True), sa.ForeignKey("inspection_tasks.id"), nullable=False),
        sa.Column("item_id", pg.UUID(as_uuid=True), sa.ForeignKey("checklist_items.id"), nullable=False),
        sa.Column("value_text", sa.Text),
        sa.Column("value_number", sa.Numeric),
        sa.Column("value_bool", sa.Boolean),
        sa.Column("band", result_band),
        sa.Column("note", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_inspection_results_plant_id", "inspection_results", ["plant_id"])
    op.create_index("ix_inspection_results_task_id", "inspection_results", ["task_id"])

    op.create_table(
        "inspection_photos",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("plant_id", pg.UUID(as_uuid=True), sa.ForeignKey("plants.id"), nullable=False),
        sa.Column("task_id", pg.UUID(as_uuid=True), sa.ForeignKey("inspection_tasks.id"), nullable=False),
        sa.Column("item_id", pg.UUID(as_uuid=True), sa.ForeignKey("checklist_items.id")),
        sa.Column("object_key", sa.String(500), nullable=False),
        sa.Column("caption", sa.String(255)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_inspection_photos_plant_id", "inspection_photos", ["plant_id"])
    op.create_index("ix_inspection_photos_task_id", "inspection_photos", ["task_id"])

    # --- findings ------------------------------------------------------------
    finding_severity = pg.ENUM("critical", "super_critical", name="finding_severity")
    finding_status = pg.ENUM("open", "acknowledged", "closed", name="finding_status")
    op.create_table(
        "findings",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("plant_id", pg.UUID(as_uuid=True), sa.ForeignKey("plants.id"), nullable=False),
        sa.Column("task_id", pg.UUID(as_uuid=True), sa.ForeignKey("inspection_tasks.id"), nullable=False),
        sa.Column("asset_node_id", pg.UUID(as_uuid=True), sa.ForeignKey("asset_nodes.id"), nullable=False),
        sa.Column("item_id", pg.UUID(as_uuid=True), sa.ForeignKey("checklist_items.id"), nullable=False),
        sa.Column("severity", finding_severity, nullable=False),
        sa.Column("description", sa.Text),
        sa.Column("status", finding_status, nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_findings_plant_status_severity", "findings", ["plant_id", "status", "severity"])

    # --- import_batches / audit_logs ----------------------------------------
    import_entity = pg.ENUM(
        "asset_nodes", "checklist_items", "checklist_item_thresholds", "inspection_schedules",
        name="import_entity",
    )
    import_status = pg.ENUM("validating", "previewed", "committed", "failed", name="import_status")
    op.create_table(
        "import_batches",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("plant_id", pg.UUID(as_uuid=True), sa.ForeignKey("plants.id"), nullable=False),
        sa.Column("entity", import_entity, nullable=False),
        sa.Column("file_name", sa.String(255), nullable=False),
        sa.Column("uploaded_by", pg.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("total_rows", sa.Integer, server_default="0"),
        sa.Column("success_rows", sa.Integer, server_default="0"),
        sa.Column("failed_rows", sa.Integer, server_default="0"),
        sa.Column("status", import_status, nullable=False, server_default="validating"),
        sa.Column("error_report", pg.JSONB),
    )
    op.create_index("ix_import_batches_plant_id", "import_batches", ["plant_id"])

    audit_action = pg.ENUM(
        "create", "update", "delete", "restore", "import", "approve", "reject", name="audit_action",
    )
    op.create_table(
        "audit_logs",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("plant_id", pg.UUID(as_uuid=True), sa.ForeignKey("plants.id"), nullable=True),
        sa.Column("actor_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("entity", sa.String(64), nullable=False),
        sa.Column("entity_id", pg.UUID(as_uuid=True), nullable=False),
        sa.Column("action", audit_action, nullable=False),
        sa.Column("diff", pg.JSONB),
        sa.Column("import_batch_id", pg.UUID(as_uuid=True), sa.ForeignKey("import_batches.id")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_audit_logs_plant_id", "audit_logs", ["plant_id"])
    op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"])
    op.create_index("ix_audit_logs_entity_entity_id_created", "audit_logs", ["entity", "entity_id", "created_at"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])

    # =========================================================================
    # Row-Level Security (PRD §13.5) - lapisan kedua defense-in-depth.
    # Filter plant_id eksplisit TETAP wajib di query layer aplikasi (app/api/v1/*.py).
    # =========================================================================
    plant_scoped_tables = [
        "asset_nodes", "checklist_templates", "checklist_items", "checklist_item_thresholds",
        "inspection_schedules", "inspection_tasks", "inspection_results", "inspection_photos",
        "findings", "import_batches",
    ]
    for table in plant_scoped_tables:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY plant_isolation ON {table}
            USING (
                plant_id = NULLIF(current_setting('app.current_plant_id', true), '')::uuid
                OR NULLIF(current_setting('app.current_plant_id', true), '') IS NULL
            )
        """)
    # audit_logs.plant_id nullable (actor corporate-level bisa NULL) -> policy sedikit berbeda
    op.execute("ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY plant_isolation ON audit_logs
        USING (
            plant_id IS NULL
            OR plant_id = NULLIF(current_setting('app.current_plant_id', true), '')::uuid
            OR NULLIF(current_setting('app.current_plant_id', true), '') IS NULL
        )
    """)


def downgrade() -> None:
    for table in [
        "audit_logs", "import_batches", "findings", "inspection_photos", "inspection_results",
        "inspection_tasks", "inspection_schedules", "checklist_item_thresholds", "checklist_items",
        "checklist_templates", "asset_nodes", "users", "plants",
    ]:
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")

    for enum_name in [
        "user_role", "asset_level", "input_type", "threshold_band", "threshold_operator",
        "task_status", "approval_decision", "approval_decision_planner", "result_band",
        "finding_severity", "finding_status", "import_entity", "import_status", "audit_action",
    ]:
        op.execute(f"DROP TYPE IF EXISTS {enum_name}")
