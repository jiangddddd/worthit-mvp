import asyncio
import json
import logging
from pathlib import Path
from sqlalchemy import select, update
from .ai import AIResponseError, AIUnavailable, generate_structured, search_tavily
from .rules import base_economics, run_rules
from ..config import settings
from ..db import SessionLocal
from ..models import (AnalysisJob, Assessment, AssessmentTurn, AssessmentVersion, DeletionJob,
                      DiscoveryImpression, RiskHit, RiskRule, Source, SourceSnapshot,
                      UploadAsset, VersionEvidence, utc_now)
from ..security import hash_bytes, stable_json_hash

logger = logging.getLogger(__name__)


async def _evaluate(db, job, assessment, turns, rules):
    combined_text = "\n".join(t.message_text for t in turns)
    hits = run_rules(combined_text, rules, json.loads(assessment.profile_json).get("max_loss_cny"))
    economics = base_economics(combined_text)
    snapshots = []
    for item in await search_tavily(assessment.question):
        source = await db.scalar(select(Source).where(Source.url_sha256 == stable_json_hash(item["url"])))
        if not source:
            source = Source(url_sha256=stable_json_hash(item["url"]), source_url=item["url"],
                            title=item["title"], publisher=item.get("publisher"))
            db.add(source)
            await db.flush()
        excerpt = item["excerpt"]
        snapshot = SourceSnapshot(source_id=source.id, excerpt_text=excerpt,
                                  content_sha256=hash_bytes(excerpt.encode()), published_at=item.get("published_at"))
        db.add(snapshot)
        await db.flush()
        snapshots.append({"source_snapshot_id": snapshot.id, "title": item["title"],
                          "url": item["url"], "excerpt": excerpt})
    assets = (await db.scalars(select(UploadAsset).where(UploadAsset.assessment_id == assessment.id,
                                                        UploadAsset.state == "BOUND"))).all()
    attachments = []
    for asset in assets:
        path = Path(settings.upload_root) / asset.storage_key
        if path.exists():
            attachments.append((asset.mime_type, path.read_bytes()))
    payload = {
        "question_and_followups": [t.message_text for t in turns],
        "user_profile": json.loads(assessment.profile_json),
        "source_snapshots": snapshots,
        "risk_hits": hits,
        "economics_calculated_by_server": economics,
        "search_status": "已完成配置的真实检索" if snapshots else "本次未联网核验或未获得可用公开来源",
    }
    result, model_name = await generate_structured("EVALUATE", payload, attachments)
    valid_snapshot_ids = {s["source_snapshot_id"] for s in snapshots}
    clean_facts = []
    for fact in result.get("facts", []):
        ids = set(fact.get("source_snapshot_ids", []))
        if ids and ids.issubset(valid_snapshot_ids):
            clean_facts.append(fact)
    if len(clean_facts) != len(result.get("facts", [])):
        result["unknowns"] = result.get("unknowns", []) + ["模型返回了无效来源编号，相关内容已被服务端剔除"]
    result["facts"] = clean_facts
    result["risk_flags"] = [r for r in result.get("risk_flags", []) if r.get("code") in {h["code"] for h in hits}]
    result["economics"] = economics
    return result, model_name, hits, clean_facts


def _card_view(card):
    return {"opportunity_id": card.id, "title": card.title, "summary": card.summary,
            "suitable_conditions": json.loads(card.suitable_conditions),
            "risk_notes": json.loads(card.risk_notes), "action_steps": json.loads(card.action_steps),
            "budget_min_cny": float(card.budget_min_cny) if card.budget_min_cny is not None else None,
            "budget_max_cny": float(card.budget_max_cny) if card.budget_max_cny is not None else None,
            "hours_per_week_min": float(card.hours_per_week_min) if card.hours_per_week_min is not None else None}


async def _discover(db, assessment):
    profile = json.loads(assessment.profile_json)
    cards = (await db.scalars(select(OpportunityCardForQuery).where(OpportunityCardForQuery.status == "PUBLISHED"))).all()
    candidates = []
    for card in cards:
        if profile.get("max_loss_cny") is not None and card.budget_min_cny is not None and float(card.budget_min_cny) > profile["max_loss_cny"]:
            continue
        if profile.get("hours_per_week") is not None and card.hours_per_week_min is not None and float(card.hours_per_week_min) > profile["hours_per_week"]:
            continue
        candidates.append(card)
    candidates.sort(key=lambda c: (float(c.budget_min_cny or 0), float(c.hours_per_week_min or 0)))
    cards_payload = [_card_view(c) for c in candidates]
    if settings.ai_configured:
        result, model_name = await generate_structured("DISCOVER", {
            "question": assessment.question, "user_profile": profile, "allowed_opportunity_cards": cards_payload})
        allowed = {c.id for c in candidates}
        if any(r.get("opportunity_id") not in allowed for r in result.get("recommendations", [])):
            raise AIResponseError("OPPORTUNITY_ID_MISMATCH")
        return result, model_name
    recommendations = []
    for card in candidates[:3]:
        view = _card_view(card)
        skills = "、".join(profile.get("skills", [])) or "你现有可迁移的能力"
        budget_note = "投入未知，需重新核实。"
        if view["budget_min_cny"] is not None and view["budget_max_cny"] is not None:
            budget_note = f"编辑候选投入区间为 {view['budget_min_cny']:g}—{view['budget_max_cny']:g} 元，实际费用需重新核实。"
        recommendations.append({
            "opportunity_id": card.id, "title": card.title,
            "fit_reason": f"该方向的起步条件为：{view['suitable_conditions'][0]}；可结合{skills}先做小范围验证。",
            "main_risk": view["risk_notes"][0],
            "first_validation_step": view["action_steps"][0],
            "budget_note": budget_note,
            "confidence": "MEDIUM",
        })
    return {
        "kind": "DISCOVER",
        "status": "RECOMMENDATIONS" if recommendations else "NO_MATCH",
        "headline": f"筛出 {len(recommendations)} 个可小成本验证的方向" if recommendations else "当前审核库没有符合硬条件的方向",
        "profile_summary": f"技能：{'、'.join(profile.get('skills', [])) or '未填写'}；每周时间：{profile.get('hours_per_week') if profile.get('hours_per_week') is not None else '未填写'} 小时；最大可承受损失：{profile.get('max_loss_cny') if profile.get('max_loss_cny') is not None else '未填写'} 元。",
        "recommendations": recommendations,
        "limitations": ["本次为可解释的规则匹配结果，未调用 AI；推荐来自已发布候选库，不是实时岗位或收益承诺。", "候选方向仍需编辑审核与用户实地验证。"],
        "follow_up": None if recommendations else "你愿意补充一项现有技能或提高每周可用时间吗？",
    }, "rules-v1.0"


async def process_job(job_id: int) -> None:
    async with SessionLocal() as db:
        try:
            # Atomically claim the job so concurrent worker loops cannot execute it twice.
            claimed = await db.execute(update(AnalysisJob).where(
                AnalysisJob.id == job_id, AnalysisJob.state == "PENDING").values(
                state="RUNNING", started_at=utc_now(), attempt_count=AnalysisJob.attempt_count + 1))
            await db.commit()
            if claimed.rowcount != 1:
                return
            job = await db.get(AnalysisJob, job_id)
            if not job:
                return
            assessment = await db.get(Assessment, job.assessment_id)
            if not assessment or assessment.status in {"DELETING", "DELETED"}:
                job.state = "CANCELLED"
                job.finished_at = utc_now()
                await db.commit()
                return
            assessment.status = "RUNNING"
            turns = list((await db.scalars(select(AssessmentTurn).where(AssessmentTurn.assessment_id == assessment.id).order_by(AssessmentTurn.id))).all())
            rules = list((await db.scalars(select(RiskRule))).all())
            if assessment.mode == "EVALUATE":
                result, model_name, hits, facts = await _evaluate(db, job, assessment, turns, rules)
            else:
                result, model_name = await _discover(db, assessment)
                hits, facts = [], []
            version = AssessmentVersion(assessment_id=assessment.id, version_no=job.requested_version_no,
                                        result_kind=assessment.mode, decision=result.get("decision"),
                                        confidence=result.get("confidence"), evidence_level=result.get("evidence_level"),
                                        result_json=json.dumps(result, ensure_ascii=False), model_name=model_name,
                                        prompt_version=settings.prompt_version)
            db.add(version)
            await db.flush()
            rule_by_code = {r.code: r for r in rules}
            for hit in hits:
                db.add(RiskHit(version_id=version.id, rule_id=rule_by_code[hit["code"]].id,
                               explanation=hit["explanation"], evidence_note=hit["evidence_note"]))
            for fact in facts:
                for snapshot_id in fact["source_snapshot_ids"]:
                    db.add(VersionEvidence(version_id=version.id, source_snapshot_id=snapshot_id,
                                           claim_id=fact["claim_id"], claim_text=fact["text"]))
            for rank, rec in enumerate(result.get("recommendations", []), 1):
                db.add(DiscoveryImpression(version_id=version.id, opportunity_id=rec["opportunity_id"], rank_position=rank))
            assessment.current_version_no = version.version_no
            assessment.status = "COMPLETED"
            job.state = "SUCCEEDED"
            job.finished_at = utc_now()
            job.error_code = None
            await db.commit()
        except (AIUnavailable, AIResponseError) as exc:
            await db.rollback()
            code = str(exc)
            job = await db.get(AnalysisJob, job_id)
            if not job:
                return
            if isinstance(exc, AIResponseError) and job.attempt_count <= settings.model_max_retries:
                job.state = "PENDING"
                job.error_code = code
            else:
                job.state = "FAILED"
                job.finished_at = utc_now()
                job.error_code = code
                assessment = await db.get(Assessment, job.assessment_id)
                if assessment:
                    assessment.status = "FAILED"
            await db.commit()
        except Exception:
            logger.exception("analysis job failed: %s", job_id)
            await db.rollback()
            job = await db.get(AnalysisJob, job_id)
            if job:
                job.state = "FAILED"
                job.error_code = "INTERNAL_ANALYSIS_ERROR"
                job.finished_at = utc_now()
                assessment = await db.get(Assessment, job.assessment_id)
                if assessment:
                    assessment.status = "FAILED"
                await db.commit()


async def process_deletions() -> None:
    async with SessionLocal() as db:
        jobs = list((await db.scalars(select(DeletionJob).where(DeletionJob.status == "PENDING").limit(5))).all())
        for item in jobs:
            try:
                for key in json.loads(item.object_keys_json):
                    path = (Path(settings.upload_root) / key).resolve()
                    root = Path(settings.upload_root).resolve()
                    if root in path.parents and path.exists():
                        path.unlink()
                item.status = "SUCCEEDED"
                item.completed_at = utc_now()
            except OSError:
                item.attempts += 1
                item.last_error_code = "FILE_DELETE_ERROR"
                if item.attempts >= 3:
                    item.status = "FAILED"
        await db.commit()


async def worker_loop() -> None:
    running: set[asyncio.Task] = set()
    while True:
        running = {task for task in running if not task.done()}
        if len(running) < 2:
            async with SessionLocal() as db:
                ids = list((await db.scalars(select(AnalysisJob.id).where(AnalysisJob.state == "PENDING").order_by(AnalysisJob.id).limit(2 - len(running)))).all())
            for job_id in ids:
                task = asyncio.create_task(process_job(job_id))
                running.add(task)
        await process_deletions()
        await asyncio.sleep(settings.worker_poll_seconds)


async def recover_jobs() -> None:
    async with SessionLocal() as db:
        await db.execute(update(AnalysisJob).where(AnalysisJob.state == "RUNNING").values(state="PENDING"))
        await db.commit()


# Late import alias keeps the discover helper's query visibly tied to the ORM model.
from ..models import OpportunityCard as OpportunityCardForQuery
