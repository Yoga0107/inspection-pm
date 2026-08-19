import uuid
from typing import Annotated

import boto3
from botocore.client import Config
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.config import settings
from app.core.deps import CurrentUser, get_current_user

router = APIRouter(tags=["sync-uploads"])


@router.get("/sync/ping")
def sync_ping():
    """Health-check ringan untuk deteksi online sync worker PWA (PRD §4.7.6)."""
    return {"status": "ok"}


class PresignRequest(BaseModel):
    file_name: str
    content_type: str = "image/jpeg"


class PresignResponse(BaseModel):
    upload_url: str
    object_key: str
    expires_in: int


@router.post("/uploads/presign", response_model=PresignResponse)
def presign_upload(payload: PresignRequest, current_user: Annotated[CurrentUser, Depends(get_current_user)]):
    """
    Presigned URL diminta saat sinkron (bukan saat foto diambil), lihat PRD §4.7.5.
    """
    object_key = f"{current_user.plant_id or 'corporate'}/{uuid.uuid4()}-{payload.file_name}"
    s3 = boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT_URL,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        config=Config(signature_version="s3v4"),
        region_name=settings.S3_REGION,
    )
    url = s3.generate_presigned_url(
        "put_object",
        Params={"Bucket": settings.S3_BUCKET_NAME, "Key": object_key, "ContentType": payload.content_type},
        ExpiresIn=settings.S3_PRESIGN_EXPIRE_SECONDS,
    )
    return PresignResponse(upload_url=url, object_key=object_key, expires_in=settings.S3_PRESIGN_EXPIRE_SECONDS)
