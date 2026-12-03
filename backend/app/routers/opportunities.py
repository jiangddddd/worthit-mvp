import json
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from ..db import get_db
from ..errors import ApiError
from ..models import OpportunityCard

router = APIRouter(prefix="/opportunities", tags=["opportunities"])


def public_card(card: OpportunityCard, detail=False):
    data = {"opportunity_id": card.id, "slug": card.slug, "title": card.title, "category": card.category,
            "summary": card.summary, "suitable_conditions": json.loads(card.suitable_conditions),
            "risk_notes": json.loads(card.risk_notes), "first_step": json.loads(card.action_steps)[0],
            "reviewed_at": card.reviewed_at,
            "budget_min_cny": float(card.budget_min_cny) if card.budget_min_cny is not None else None,
            "budget_max_cny": float(card.budget_max_cny) if card.budget_max_cny is not None else None,
            "hours_per_week_min": float(card.hours_per_week_min) if card.hours_per_week_min is not None else None}
    if detail:
        data.update({"action_steps": json.loads(card.action_steps), "source_notes": card.source_notes,
                     "published_at": card.published_at})
    return data


@router.get("")
async def list_opportunities(skill: str = Query(default=""), budget_band: str = Query(default=""),
                             time_band: str = Query(default=""), db: AsyncSession = Depends(get_db)):
    cards = list((await db.scalars(select(OpportunityCard).where(OpportunityCard.status == "PUBLISHED")
                                   .order_by(OpportunityCard.reviewed_at.desc()))).all())
    if time_band == "LIGHT":
        cards = [c for c in cards if c.hours_per_week_min is None or float(c.hours_per_week_min) <= 3]
    elif time_band == "FOCUSED":
        cards = [c for c in cards if c.hours_per_week_min is not None and float(c.hours_per_week_min) >= 4]
    if budget_band == "ZERO":
        cards = [c for c in cards if c.budget_min_cny is not None and float(c.budget_min_cny) == 0]
    elif budget_band == "UNDER_1000":
        cards = [c for c in cards if c.budget_min_cny is not None and float(c.budget_min_cny) <= 1000]
    if skill:
        keyword = skill.strip().lower()
        cards = [c for c in cards if keyword in (c.title + c.summary + c.suitable_conditions).lower()]
    return {"items": [public_card(c) for c in cards], "count": len(cards),
            "notice": "方向经过编辑审核不等于收益保证，也不是实时招聘岗位。"}


@router.get("/{slug}")
async def opportunity_detail(slug: str, db: AsyncSession = Depends(get_db)):
    card = await db.scalar(select(OpportunityCard).where(OpportunityCard.slug == slug,
                                                         OpportunityCard.status == "PUBLISHED"))
    if not card:
        raise ApiError(404, "OPPORTUNITY_NOT_FOUND", "方向不存在或尚未发布")
    return public_card(card, detail=True)
