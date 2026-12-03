import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from ..config import settings
from ..db import get_db
from ..deps import current_user
from ..errors import ApiError
from ..models import (AnalysisJob, Assessment, AssessmentTurn, AssessmentVersion, DeletionJob,
                      Feedback, Source, SourceSnapshot, UploadAsset, User, VersionEvidence, utc_now)
from ..schemas import AssessmentCreate, FeedbackCreate, FollowUpCreate
from ..security import public_id, stable_json_hash

router = APIRouter(prefix="/assessments", tags=["assessments"])


def body_hash(payload) -> bytes:
    return stable_json_hash(json.dumps(payload.model_dump(mode="json"), ensure_ascii=False, sort_keys=True))


def check_key(value: str) -> None:
    if not 8 <= len(value) <= 100:
        raise ApiError(400, "IDEMPOTENCY_KEY_REQUIRED", "请求需要 8—100 字符的 Idempotency-Key")


async def owned_assessment(db: AsyncSession, public: str, user: User, include_deleted=False) -> Assessment:
    item = await db.scalar(select(Assessment).where(Assessment.public_id == public, Assessment.user_id == user.id))
    if not item or (not include_deleted and item.status in {"DELETING", "DELETED"}):
        raise ApiError(404, "ASSESSMENT_NOT_FOUND", "评估不存在或不可访问")
    return item


async def bind_assets(db, ids, user, assessment, turn):
    if not ids:
        return
    assets = list((await db.scalars(select(UploadAsset).where(UploadAsset.public_id.in_(ids)))).all())
    if len({a.public_id for a in assets}) != len(set(ids)):
        raise ApiError(400, "UPLOAD_BINDING_DENIED", "部分附件不存在或不可使用")
    for asset in assets:
        if asset.owner_user_id != user.id or asset.assessment_id is not None or asset.state != "UPLOADED":
            raise ApiError(403, "UPLOAD_BINDING_DENIED", "不能绑定他人或已绑定的附件")
        if asset.expires_at and asset.expires_at <= utc_now():
            raise ApiError(400, "UPLOAD_EXPIRED", "附件已过期，请重新上传")
        asset.assessment_id = assessment.id
        asset.turn_id = turn.id
        asset.state = "BOUND"
        asset.expires_at = None


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def create_assessment(payload: AssessmentCreate, db: AsyncSession = Depends(get_db),
                            user: User = Depends(current_user), idempotency_key: str = Header(default="", alias="Idempotency-Key")):
    check_key(idempotency_key)
    digest = body_hash(payload)
    existing = await db.scalar(select(AnalysisJob).where(AnalysisJob.user_id == user.id,
                                                         AnalysisJob.idempotency_key == idempotency_key))
    if existing:
        if existing.request_sha256 != digest:
            raise ApiError(409, "IDEMPOTENCY_CONFLICT", "相同幂等键对应了不同请求内容")
        assessment = await db.get(Assessment, existing.assessment_id)
        return {"assessment_id": assessment.public_id, "job_id": existing.public_id,
                "status": assessment.status, "poll_after_ms": 1200}
    today = datetime.now(timezone.utc).date().isoformat()
    count = await db.scalar(select(func.count(Assessment.id)).where(Assessment.user_id == user.id,
                                                                   Assessment.created_at >= today))
    if count >= settings.rate_limit_guest_per_day:
        raise ApiError(429, "DAILY_LIMIT_REACHED", "今日任务数量已达上限，请明天再试")
    assessment = Assessment(public_id=public_id(), user_id=user.id, mode=payload.mode,
                            question=payload.question, profile_json=json.dumps(payload.profile.model_dump(), ensure_ascii=False))
    db.add(assessment)
    await db.flush()
    turn = AssessmentTurn(assessment_id=assessment.id, role="USER", message_text=payload.question)
    db.add(turn)
    await db.flush()
    await bind_assets(db, payload.attachment_ids, user, assessment, turn)
    job = AnalysisJob(public_id=public_id(), user_id=user.id, assessment_id=assessment.id,
                      requested_version_no=1, idempotency_key=idempotency_key, request_sha256=digest)
    db.add(job)
    await db.commit()
    return {"assessment_id": assessment.public_id, "job_id": job.public_id,
            "status": "PENDING", "poll_after_ms": 1200}


@router.get("")
async def list_assessments(cursor: int | None = Query(default=None), limit: int = Query(default=20, ge=1, le=50),
                           mode: str | None = Query(default=None), db: AsyncSession = Depends(get_db),
                           user: User = Depends(current_user)):
    stmt = select(Assessment).where(Assessment.user_id == user.id,
                                    Assessment.status.not_in(["DELETING", "DELETED"]))
    if cursor:
        stmt = stmt.where(Assessment.id < cursor)
    if mode in {"EVALUATE", "DISCOVER"}:
        stmt = stmt.where(Assessment.mode == mode)
    items = list((await db.scalars(stmt.order_by(Assessment.id.desc()).limit(limit + 1))).all())
    next_cursor = items[-1].id if len(items) > limit else None
    items = items[:limit]
    output = []
    for item in items:
        version = None
        if item.current_version_no:
            version = await db.scalar(select(AssessmentVersion).where(AssessmentVersion.assessment_id == item.id,
                                                                      AssessmentVersion.version_no == item.current_version_no))
        result = json.loads(version.result_json) if version else None
        output.append({"assessment_id": item.public_id, "mode": item.mode, "question": item.question,
                       "status": item.status, "created_at": item.created_at,
                       "headline": result.get("headline") if result else None,
                       "decision": result.get("decision") if result else None})
    return {"items": output, "next_cursor": next_cursor}


@router.get("/{public}")
async def get_assessment(public: str, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    item = await owned_assessment(db, public, user)
    job = await db.scalar(select(AnalysisJob).where(AnalysisJob.assessment_id == item.id).order_by(AnalysisJob.id.desc()))
    version = None
    if item.current_version_no:
        version = await db.scalar(select(AssessmentVersion).where(AssessmentVersion.assessment_id == item.id,
                                                                  AssessmentVersion.version_no == item.current_version_no))
    result = json.loads(version.result_json) if version else None
    sources = []
    if version:
        rows = (await db.execute(select(SourceSnapshot, Source).join(Source, Source.id == SourceSnapshot.source_id)
                                 .join(VersionEvidence, VersionEvidence.source_snapshot_id == SourceSnapshot.id)
                                 .where(VersionEvidence.version_id == version.id))).all()
        seen = set()
        for snapshot, source in rows:
            if snapshot.id not in seen:
                seen.add(snapshot.id)
                sources.append({"source_snapshot_id": snapshot.id, "url": source.source_url, "title": source.title,
                                "publisher": source.publisher, "fetched_at": snapshot.fetched_at})
    return {"assessment_id": item.public_id, "mode": item.mode, "question": item.question,
            "status": item.status, "current_version": item.current_version_no, "result": result,
            "created_at": item.created_at, "model_name": version.model_name if version else None,
            "error_code": job.error_code if job and job.state == "FAILED" else None,
            "sources": sources}


@router.get("/{public}/versions")
async def versions(public: str, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    item = await owned_assessment(db, public, user)
    rows = (await db.scalars(select(AssessmentVersion).where(AssessmentVersion.assessment_id == item.id)
                             .order_by(AssessmentVersion.version_no.desc()))).all()
    return {"items": [{"version_no": v.version_no, "created_at": v.created_at, "model_name": v.model_name,
                       "decision": v.decision, "headline": json.loads(v.result_json).get("headline"),
                       "result": json.loads(v.result_json)} for v in rows]}


@router.post("/{public}/follow-ups", status_code=status.HTTP_202_ACCEPTED)
async def follow_up(public: str, payload: FollowUpCreate, db: AsyncSession = Depends(get_db),
                    user: User = Depends(current_user), idempotency_key: str = Header(default="", alias="Idempotency-Key")):
    check_key(idempotency_key)
    item = await owned_assessment(db, public, user)
    if item.mode != "EVALUATE":
        raise ApiError(400, "FOLLOW_UP_NOT_SUPPORTED", "发现方向结果不支持追问")
    digest = stable_json_hash(json.dumps({"assessment": public, **payload.model_dump()}, ensure_ascii=False, sort_keys=True))
    existing = await db.scalar(select(AnalysisJob).where(AnalysisJob.user_id == user.id,
                                                         AnalysisJob.idempotency_key == idempotency_key))
    if existing:
        if existing.request_sha256 != digest:
            raise ApiError(409, "IDEMPOTENCY_CONFLICT", "相同幂等键对应了不同请求内容")
        return {"assessment_id": public, "job_id": existing.public_id, "status": existing.state}
    active = await db.scalar(select(AnalysisJob).where(AnalysisJob.assessment_id == item.id,
                                                       AnalysisJob.state.in_(["PENDING", "RUNNING"])))
    if active:
        raise ApiError(409, "JOB_STILL_RUNNING", "当前分析仍在进行，请完成后再补充")
    turn = AssessmentTurn(assessment_id=item.id, role="USER", message_text=payload.message)
    db.add(turn)
    await db.flush()
    await bind_assets(db, payload.attachment_ids, user, item, turn)
    next_version = item.current_version_no + 1
    job = AnalysisJob(public_id=public_id(), user_id=user.id, assessment_id=item.id,
                      requested_version_no=next_version, idempotency_key=idempotency_key, request_sha256=digest)
    db.add(job)
    item.status = "PENDING"
    await db.commit()
    return {"assessment_id": public, "job_id": job.public_id, "status": "PENDING", "requested_version": next_version}


@router.post("/{public}/feedback", status_code=201)
async def feedback(public: str, payload: FeedbackCreate, db: AsyncSession = Depends(get_db),
                   user: User = Depends(current_user)):
    item = await owned_assessment(db, public, user)
    version = await db.scalar(select(AssessmentVersion).where(AssessmentVersion.assessment_id == item.id,
                                                              AssessmentVersion.version_no == item.current_version_no))
    entry = Feedback(assessment_id=item.id, version_id=version.id if version else None,
                     user_id=user.id, feedback_type=payload.type, comment=payload.comment)
    db.add(entry)
    await db.commit()
    return {"feedback_id": entry.id, "received": True}


@router.delete("/{public}", status_code=202)
async def delete_assessment(public: str, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    item = await owned_assessment(db, public, user, include_deleted=True)
    if item.status == "DELETED":
        return {"accepted": True, "status": "DELETED"}
    assets = list((await db.scalars(select(UploadAsset).where(UploadAsset.assessment_id == item.id))).all())
    keys = [a.storage_key for a in assets]
    for asset in assets:
        asset.state = "DELETING"
        asset.deleted_at = utc_now()
    item.status = "DELETED"
    item.deleted_at = utc_now()
    await db.execute(update(AnalysisJob).where(AnalysisJob.assessment_id == item.id,
                                                AnalysisJob.state.in_(["PENDING", "RUNNING"])).values(state="CANCELLED"))
    if keys:
        db.add(DeletionJob(user_id=user.id, assessment_public_id=public, object_keys_json=json.dumps(keys)))
    await db.commit()
    return {"accepted": True, "status": "DELETED"}
