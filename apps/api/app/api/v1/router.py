from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.v1 import (
    auth, plants, assets, checklist, schedules, tasks, findings,
    sync_uploads, audit, reports, imports as imports_router, notifications, checklist_templates, users,
)
from app.core.deps import CurrentUser, get_current_user
from app.schemas.auth import MeResponse
from app.core.database import get_db
from sqlalchemy.orm import Session
from app.models.plant import User

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(plants.router)
api_router.include_router(assets.router)
api_router.include_router(checklist.router)
api_router.include_router(schedules.router)
api_router.include_router(tasks.router)
api_router.include_router(findings.router)
api_router.include_router(sync_uploads.router)
api_router.include_router(audit.router)
api_router.include_router(reports.router)
api_router.include_router(imports_router.router)
api_router.include_router(notifications.router)
api_router.include_router(checklist_templates.router)
api_router.include_router(users.router)


@api_router.get("/me", response_model=MeResponse, tags=["auth"])
def me(
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    user = db.get(User, current_user.id)
    return MeResponse.model_validate(user)