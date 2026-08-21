import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_current_user, get_scoped_db, require_roles, enforce_plant_scope
from app.models.plant import UserRole
from app.models.asset import AssetNode, ASSET_LEVEL_ORDER
from app.models.audit import AuditAction
from app.schemas.common import AssetNodeCreate, AssetNodeOut
from app.services.audit import write_audit_log

router = APIRouter(prefix="/assets", tags=["assets"])


@router.get("/tree", response_model=list[AssetNodeOut])
def get_tree(
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    root_id: uuid.UUID | None = None,
    depth: int | None = None,
):
    """
    PRD §4.2: equipment tree query cepat lewat materialized path (`path` -- gunakan tipe
    `ltree` + operator `<@` di Postgres untuk query subtree; di sini query sederhana by parent/prefix).
    """
    stmt = select(AssetNode).where(AssetNode.deleted_at.is_(None))
    if current_user.plant_id is not None:
        stmt = stmt.where(AssetNode.plant_id == current_user.plant_id)
    if root_id:
        root = db.get(AssetNode, root_id)
        if not root:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Node root tidak ditemukan")
        enforce_plant_scope(current_user, root.plant_id)
        stmt = stmt.where(AssetNode.path.like(f"{root.path}%"))
    nodes = db.scalars(stmt).all()
    if depth is not None and root_id:
        base_len = len(db.get(AssetNode, root_id).path.split("."))
        nodes = [n for n in nodes if len(n.path.split(".")) - base_len <= depth]
    return nodes


@router.get("/search", response_model=list[AssetNodeOut])
def search_assets(
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    q: str,
):
    # Di Postgres gunakan ekstensi pg_trgm untuk pencarian fuzzy (PRD §7).
    stmt = select(AssetNode).where(
        AssetNode.deleted_at.is_(None),
        (AssetNode.name.ilike(f"%{q}%")) | (AssetNode.code.ilike(f"%{q}%")),
    )
    if current_user.plant_id is not None:
        stmt = stmt.where(AssetNode.plant_id == current_user.plant_id)
    return db.scalars(stmt).all()


@router.get("/{asset_id}", response_model=AssetNodeOut)
def get_asset(
    asset_id: uuid.UUID,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
):
    node = db.get(AssetNode, asset_id)
    if not node or node.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Node aset tidak ditemukan")
    enforce_plant_scope(current_user, node.plant_id)
    return node


@router.post("", response_model=AssetNodeOut, status_code=status.HTTP_201_CREATED)
def create_asset(
    payload: AssetNodeCreate,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    plant_id = current_user.plant_id
    if plant_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "User corporate-level wajib memilih plant target (belum didukung di endpoint ini)")

    parent_path = ""
    if payload.parent_id:
        parent = db.get(AssetNode, payload.parent_id)
        if not parent or parent.deleted_at is not None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "parent_id tidak valid")
        if parent.plant_id != plant_id:
            # Validasi sub-node tidak boleh beda plant dari parent-nya (PRD §13.6).
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Parent node berasal dari plant lain")
        # Hierarki wajib berurutan: System -> Sub System -> Equipment -> Sub_Equipment ->
        # Specification_Spare_Part -> Spare_Part. Anak harus tepat satu level di bawah parent-nya.
        expected_child_level = ASSET_LEVEL_ORDER[ASSET_LEVEL_ORDER.index(parent.level) + 1] \
            if ASSET_LEVEL_ORDER.index(parent.level) + 1 < len(ASSET_LEVEL_ORDER) else None
        if expected_child_level is None or payload.level != expected_child_level:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"Level tidak sesuai hierarki: node dengan parent berlevel '{parent.level.value}' "
                f"harus berlevel '{expected_child_level.value if expected_child_level else '-'}'",
            )
        parent_path = parent.path
    elif payload.level != ASSET_LEVEL_ORDER[0]:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Node tanpa parent harus berlevel '{ASSET_LEVEL_ORDER[0].value}' (root)")

    node = AssetNode(
        plant_id=plant_id,
        parent_id=payload.parent_id,
        code=payload.code,
        name=payload.name,
        level=payload.level,
        path=f"{parent_path}.{payload.code}" if parent_path else payload.code,
        location=payload.location,
        status=payload.status,
        node_metadata=payload.node_metadata,
    )
    db.add(node)
    db.flush()
    write_audit_log(db, actor_id=current_user.id, plant_id=plant_id, entity="asset_nodes", entity_id=node.id,
                     action=AuditAction.create, diff={"after": payload.model_dump(mode="json")})
    db.commit()
    db.refresh(node)
    return node


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(
    asset_id: uuid.UUID,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    node = db.get(AssetNode, asset_id)
    if not node or node.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Node aset tidak ditemukan")
    enforce_plant_scope(current_user, node.plant_id)
    node.deleted_at = datetime.now(timezone.utc)
    node.deleted_by = current_user.id
    write_audit_log(db, actor_id=current_user.id, plant_id=node.plant_id, entity="asset_nodes", entity_id=node.id,
                     action=AuditAction.delete)
    db.commit()
    return None


@router.post("/{asset_id}/restore", response_model=AssetNodeOut)
def restore_asset(
    asset_id: uuid.UUID,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    node = db.get(AssetNode, asset_id)
    if not node:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Node aset tidak ditemukan")
    enforce_plant_scope(current_user, node.plant_id)
    node.deleted_at = None
    node.deleted_by = None
    write_audit_log(db, actor_id=current_user.id, plant_id=node.plant_id, entity="asset_nodes", entity_id=node.id,
                     action=AuditAction.restore)
    db.commit()
    db.refresh(node)
    return node
