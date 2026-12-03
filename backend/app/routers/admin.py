import json
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ..db import get_db
from ..deps import admin_user
from ..errors import ApiError
from ..models import (AdminAuditLog, AnalysisJob, Assessment, AssessmentVersion, Feedback,
                      OpportunityCard, RiskRule, User, utc_now)
from ..schemas import OpportunityCreate, OpportunityPatch, RulePatch
from ..security import public_id
from .opportunities import public_card

router = APIRouter(prefix="/admin", tags=["admin"])


async def audit(db, admin: User, action: str, target_type: str, target_id: str | None, summary: str):
    db.add(AdminAuditLog(admin_user_id=admin.id, action=action, target_type=target_type,
                         target_public_id=target_id, summary=summary[:500]))


@router.get("/rules")
async def rules(db: AsyncSession = Depends(get_db), _: User = Depends(admin_user)):
    items = (await db.scalars(select(RiskRule).order_by(RiskRule.code))).all()
    return {"items": [{"code": r.code, "title": r.title, "description": r.description,
                       "severity": r.severity, "enabled": bool(r.enabled), "rule_version": r.rule_version,
                       "updated_at": r.updated_at} for r in items]}


@router.patch("/risk-rules/{code}")
async def patch_rule(code: str, payload: RulePatch, db: AsyncSession = Depends(get_db), admin: User = Depends(admin_user)):
    rule = await db.scalar(select(RiskRule).where(RiskRule.code == code))
    if not rule:
        raise ApiError(404, "RULE_NOT_FOUND", "规则不存在")
    if payload.enabled is not None:
        rule.enabled = 1 if payload.enabled else 0
    if payload.severity:
        rule.severity = payload.severity
    if payload.description:
        rule.description = payload.description
    rule.rule_version = "1.1"
    await audit(db, admin, "UPDATE_RULE", "risk_rule", code, f"enabled={bool(rule.enabled)}, severity={rule.severity}")
    await db.commit()
    return {"ok": True, "code": code, "enabled": bool(rule.enabled), "severity": rule.severity}


@router.get("/opportunities")
async def admin_opportunities(db: AsyncSession = Depends(get_db), _: User = Depends(admin_user)):
    cards = (await db.scalars(select(OpportunityCard).order_by(OpportunityCard.id))).all()
    return {"items": [{**public_card(c, detail=True), "status": c.status} for c in cards]}


@router.post("/opportunities", status_code=201)
async def create_opportunity(payload: OpportunityCreate, db: AsyncSession = Depends(get_db), admin: User = Depends(admin_user)):
    existing = await db.scalar(select(OpportunityCard).where(OpportunityCard.slug == payload.slug))
    if existing:
        raise ApiError(409, "OPPORTUNITY_EXISTS", "该 slug 已存在")
    card = OpportunityCard(**payload.model_dump(exclude={"suitable_conditions", "risk_notes", "action_steps"}),
                           suitable_conditions=json.dumps(payload.suitable_conditions, ensure_ascii=False),
                           risk_notes=json.dumps(payload.risk_notes, ensure_ascii=False),
                           action_steps=json.dumps(payload.action_steps, ensure_ascii=False), status="DRAFT")
    db.add(card)
    await audit(db, admin, "CREATE_OPPORTUNITY", "opportunity", payload.slug, card.title)
    await db.commit()
    return {"ok": True, "slug": card.slug}


@router.patch("/opportunities/{slug}")
async def patch_opportunity(slug: str, payload: OpportunityPatch, db: AsyncSession = Depends(get_db), admin: User = Depends(admin_user)):
    card = await db.scalar(select(OpportunityCard).where(OpportunityCard.slug == slug))
    if not card:
        raise ApiError(404, "OPPORTUNITY_NOT_FOUND", "方向不存在")
    for field in ("title", "summary", "source_notes"):
        value = getattr(payload, field)
        if value is not None:
            setattr(card, field, value)
    if payload.status:
        if payload.status == "PUBLISHED" and not (card.source_notes and card.summary and card.action_steps):
            raise ApiError(400, "REVIEW_INFO_REQUIRED", "发布前必须填写审核依据和验证步骤")
        card.status = payload.status
        card.reviewer_user_id = admin.id
        card.reviewed_at = utc_now()
        if payload.status == "PUBLISHED":
            card.published_at = utc_now()
    await audit(db, admin, "UPDATE_OPPORTUNITY", "opportunity", slug, f"status={card.status}")
    await db.commit()
    return {"ok": True, "slug": slug, "status": card.status, "reviewed_at": card.reviewed_at}


@router.get("/reviews")
async def reviews(db: AsyncSession = Depends(get_db), _: User = Depends(admin_user)):
    feedback_rows = (await db.execute(select(Feedback, Assessment).join(Assessment, Assessment.id == Feedback.assessment_id)
                                      .order_by(Feedback.id.desc()).limit(100))).all()
    failed = (await db.execute(select(AnalysisJob, Assessment).join(Assessment, Assessment.id == AnalysisJob.assessment_id)
                               .where(AnalysisJob.state == "FAILED").order_by(AnalysisJob.id.desc()).limit(50))).all()
    return {"feedback": [{"id": f.id, "type": f.feedback_type, "comment": f.comment, "created_at": f.created_at,
                          "assessment_id": a.public_id, "question": a.question, "version_id": f.version_id}
                         for f, a in feedback_rows],
            "failed_jobs": [{"job_id": j.public_id, "assessment_id": a.public_id, "question": a.question,
                             "error_code": j.error_code, "created_at": j.created_at} for j, a in failed]}


@router.get("/assessments/{public}")
async def admin_assessment(public: str, db: AsyncSession = Depends(get_db), admin: User = Depends(admin_user)):
    assessment = await db.scalar(select(Assessment).where(Assessment.public_id == public))
    if not assessment:
        raise ApiError(404, "ASSESSMENT_NOT_FOUND", "评估不存在")
    versions = (await db.scalars(select(AssessmentVersion).where(AssessmentVersion.assessment_id == assessment.id))).all()
    await audit(db, admin, "VIEW_ASSESSMENT", "assessment", public, "管理员质量抽检")
    await db.commit()
    return {"assessment_id": public, "status": assessment.status, "mode": assessment.mode,
            "question": assessment.question, "versions": [{"version_no": v.version_no, "model_name": v.model_name,
            "result": json.loads(v.result_json), "created_at": v.created_at} for v in versions]}


@router.get("/audits")
async def audits(db: AsyncSession = Depends(get_db), _: User = Depends(admin_user)):
    rows = (await db.scalars(select(AdminAuditLog).order_by(AdminAuditLog.id.desc()).limit(100))).all()
    return {"items": [{"id": a.id, "action": a.action, "target_type": a.target_type,
                       "target_public_id": a.target_public_id, "summary": a.summary, "created_at": a.created_at} for a in rows]}
