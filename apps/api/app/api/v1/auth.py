from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, CurrentUser
from app.core.security import verify_password, create_access_token, create_refresh_token, decode_token
from app.models.plant import User
from app.schemas.auth import LoginRequest, TokenResponse, RefreshRequest, MeResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Annotated[Session, Depends(get_db)]):
    user = db.scalar(select(User).where(User.email == payload.email, User.deleted_at.is_(None)))
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email atau password salah")

    access = create_access_token(str(user.id), user.role.value, str(user.plant_id) if user.plant_id else None)
    refresh = create_refresh_token(str(user.id))
    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Annotated[Session, Depends(get_db)]):
    try:
        data = decode_token(payload.refresh_token)
    except ValueError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc
    if data.get("type") != "refresh":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token bukan refresh token")

    import uuid as _uuid
    user = db.get(User, _uuid.UUID(data["sub"]))
    if not user or not user.is_active or user.deleted_at is not None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User tidak aktif")

    access = create_access_token(str(user.id), user.role.value, str(user.plant_id) if user.plant_id else None)
    new_refresh = create_refresh_token(str(user.id))
    return TokenResponse(access_token=access, refresh_token=new_refresh)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout():
    # Sesi disimpan sebagai JWT stateless; logout ditegakkan di sisi client (hapus token tersimpan).
    # Untuk revocation server-side (mis. blacklist jti di Redis) bisa ditambahkan di rilis berikutnya.
    return None



