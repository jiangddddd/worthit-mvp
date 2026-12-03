import io
import json
from pathlib import Path
from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, UnidentifiedImageError
from sqlalchemy.ext.asyncio import AsyncSession
from ..config import settings
from ..db import get_db
from ..deps import current_user
from ..errors import ApiError
from ..models import UploadAsset, User
from ..security import hash_bytes, public_id

router = APIRouter(prefix="/uploads", tags=["uploads"])
ALLOWED = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}


@router.post("", status_code=201)
async def upload(file: UploadFile = File(...), db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    if file.content_type not in ALLOWED:
        raise ApiError(400, "UPLOAD_MIME_INVALID", "仅支持 JPEG、PNG、WebP 图片")
    content = await file.read(settings.upload_max_file_bytes + 1)
    if len(content) > settings.upload_max_file_bytes:
        raise ApiError(413, "UPLOAD_TOO_LARGE", "单张图片不能超过 10 MiB")
    try:
        image = Image.open(io.BytesIO(content))
        image.verify()
        if image.format != ALLOWED[file.content_type]:
            raise ApiError(400, "UPLOAD_CONTENT_MISMATCH", "文件内容与声明的图片格式不一致")
        image = Image.open(io.BytesIO(content))
        if image.width * image.height > 50_000_000:
            raise ApiError(400, "UPLOAD_DIMENSIONS_TOO_LARGE", "图片像素尺寸过大")
    except (UnidentifiedImageError, OSError) as exc:
        raise ApiError(400, "UPLOAD_DECODE_ERROR", "图片无法识别或已损坏") from exc
    asset_id = public_id()
    suffix = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[file.content_type]
    storage_key = f"{asset_id.lower()}{suffix}"
    path = Path(settings.upload_root) / storage_key
    path.write_bytes(content)
    from datetime import datetime, timedelta, timezone
    expires = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    asset = UploadAsset(public_id=asset_id, owner_user_id=user.id, storage_key=storage_key,
                        mime_type=file.content_type, byte_size=len(content), sha256=hash_bytes(content), expires_at=expires)
    db.add(asset)
    await db.commit()
    return {"asset_id": asset.public_id, "mime_type": asset.mime_type, "size": asset.byte_size, "expires_at": expires}


@router.get("/{asset_id}")
async def download(asset_id: str, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    asset = await db.scalar(__import__("sqlalchemy").select(UploadAsset).where(UploadAsset.public_id == asset_id,
        UploadAsset.owner_user_id == user.id, UploadAsset.deleted_at.is_(None)))
    if not asset:
        raise ApiError(404, "UPLOAD_NOT_FOUND", "附件不存在")
    path = (Path(settings.upload_root) / asset.storage_key).resolve()
    if Path(settings.upload_root).resolve() not in path.parents or not path.exists():
        raise ApiError(404, "UPLOAD_NOT_FOUND", "附件文件不存在")
    return FileResponse(path, media_type=asset.mime_type, filename=f"attachment{path.suffix}")
