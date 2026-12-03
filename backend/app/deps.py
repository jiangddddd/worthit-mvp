import secrets
from fastapi import Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from .config import settings
from .db import get_db
from .errors import ApiError
from .models import User, UserSession, utc_now
from .security import hash_token


async def current_user(request: Request, db: AsyncSession = Depends(get_db)) -> User:
    token = request.cookies.get("worthit_session")
    if not token:
        raise ApiError(401, "AUTH_REQUIRED", "请先建立访客会话")
    session = await db.scalar(select(UserSession).where(UserSession.token_sha256 == hash_token(token)))
    if not session or session.revoked_at or session.expires_at <= utc_now():
        raise ApiError(401, "SESSION_EXPIRED", "会话已失效，请重新进入")
    user = await db.get(User, session.user_id)
    if not user:
        raise ApiError(401, "AUTH_REQUIRED", "用户不存在")
    return user


async def admin_user(x_admin_token: str = Header(default=""), db: AsyncSession = Depends(get_db)) -> User:
    if not settings.admin_token or not secrets.compare_digest(x_admin_token, settings.admin_token):
        raise ApiError(401, "ADMIN_AUTH_REQUIRED", "管理员凭据无效")
    admin = await db.scalar(select(User).where(User.user_type == "ADMIN"))
    if not admin:
        # The admin UI loads several endpoints concurrently; handle the first-login
        # creation race without turning one parallel request into a 500 response.
        admin = User(public_id="ADMIN" + "0" * 21, user_type="ADMIN", display_name="本地管理员")
        db.add(admin)
        try:
            await db.commit()
            await db.refresh(admin)
        except IntegrityError:
            await db.rollback()
            admin = await db.scalar(select(User).where(User.public_id == "ADMIN" + "0" * 21))
            if not admin:
                raise
    return admin
