from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Response
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from ..config import settings
from ..db import get_db
from ..deps import current_user
from ..errors import ApiError
from ..models import User, UserSession, utc_now
from ..schemas import PhoneLogin
from ..security import hash_phone, hash_token, new_token, public_id

router = APIRouter(prefix="/sessions", tags=["sessions"])
COOKIE_NAME = "worthit_session"
SESSION_DAYS = 30


def user_payload(user: User) -> dict:
    return {"public_id": user.public_id, "user_type": user.user_type,
            "display_name": user.display_name, "phone_masked": user.phone_masked}


async def issue_session(response: Response, db: AsyncSession, user: User) -> str:
    token = new_token()
    expires = datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
    expires_at = expires.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    db.add(UserSession(user_id=user.id, token_sha256=hash_token(token), expires_at=expires_at))
    await db.commit()
    response.set_cookie(COOKIE_NAME, token, httponly=True, secure=settings.cookie_secure,
                        samesite="lax", max_age=SESSION_DAYS * 24 * 3600, path="/")
    return expires_at


@router.post("/guest")
async def guest_session(response: Response, db: AsyncSession = Depends(get_db)):
    user = User(public_id=public_id(), user_type="GUEST")
    db.add(user)
    await db.flush()
    expires_at = await issue_session(response, db, user)
    return {"user": user_payload(user), "expires_at": expires_at}


@router.post("/phone")
async def phone_session(payload: PhoneLogin, response: Response, db: AsyncSession = Depends(get_db)):
    phone = payload.phone
    phone_digest = hash_phone(phone, settings.session_secret)
    masked = f"{phone[:3]}****{phone[-4:]}"
    user = await db.scalar(select(User).where(User.phone_hash == phone_digest))
    if not user:
        user = User(public_id=public_id(), user_type="PHONE", display_name=masked,
                    phone_hash=phone_digest, phone_masked=masked)
        db.add(user)
        try:
            async with db.begin_nested():
                await db.flush()
        except IntegrityError:
            # Concurrent first logins for the same phone share the unique account.
            user = await db.scalar(select(User).where(User.phone_hash == phone_digest))
            if not user:
                raise ApiError(503, "LOGIN_UNAVAILABLE", "登录暂不可用，请稍后重试")
    expires_at = await issue_session(response, db, user)
    return {"user": user_payload(user), "expires_at": expires_at}


@router.get("/me")
async def me(user: User = Depends(current_user)):
    return {"user": user_payload(user)}


@router.post("/logout")
async def logout(response: Response, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    await db.execute(update(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None)).values(revoked_at=utc_now()))
    await db.commit()
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"ok": True}
