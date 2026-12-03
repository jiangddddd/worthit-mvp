import re
from typing import Literal
from pydantic import BaseModel, Field, field_validator


class PhoneLogin(BaseModel):
    phone: str = Field(max_length=32)

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value: str) -> str:
        value = re.sub(r"[\s-]", "", value)
        if value.startswith("+86"):
            value = value[3:]
        if not re.fullmatch(r"1[3-9]\d{9}", value):
            raise ValueError("请输入有效的 11 位中国大陆手机号")
        return value


class Profile(BaseModel):
    skills: list[str] = Field(default_factory=list, max_length=20)
    hours_per_week: float | None = Field(default=None, ge=0, le=168)
    max_loss_cny: float | None = Field(default=None, ge=0)

    @field_validator("skills")
    @classmethod
    def clean_skills(cls, value):
        return [v.strip()[:40] for v in value if v.strip()]


class AssessmentCreate(BaseModel):
    mode: Literal["EVALUATE", "DISCOVER"] = "EVALUATE"
    question: str = Field(min_length=5, max_length=5000)
    attachment_ids: list[str] = Field(default_factory=list, max_length=3)
    profile: Profile = Field(default_factory=Profile)

    @field_validator("question")
    @classmethod
    def clean_question(cls, value):
        value = value.strip()
        if len(value) < 5:
            raise ValueError("问题至少需要 5 个字符")
        return value


class FollowUpCreate(BaseModel):
    message: str = Field(min_length=2, max_length=5000)
    attachment_ids: list[str] = Field(default_factory=list, max_length=3)


class FeedbackCreate(BaseModel):
    type: Literal["HELPFUL", "NOT_HELPFUL", "FACT_ERROR", "UNFAIR_CLAIM", "OTHER"]
    comment: str | None = Field(default=None, max_length=2000)


class AdminLogin(BaseModel):
    token: str = Field(min_length=1, max_length=200)


class RulePatch(BaseModel):
    enabled: bool | None = None
    severity: Literal["LOW", "MEDIUM", "HIGH"] | None = None
    description: str | None = Field(default=None, min_length=5, max_length=2000)


class OpportunityPatch(BaseModel):
    status: Literal["DRAFT", "IN_REVIEW", "PUBLISHED", "ARCHIVED"] | None = None
    title: str | None = Field(default=None, min_length=2, max_length=200)
    summary: str | None = Field(default=None, min_length=5, max_length=2000)
    source_notes: str | None = Field(default=None, max_length=2000)


class OpportunityCreate(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9-]{3,120}$")
    title: str = Field(min_length=2, max_length=200)
    category: Literal["JOB", "SIDE_HUSTLE", "CAREER", "BUSINESS", "OTHER"] = "SIDE_HUSTLE"
    summary: str = Field(min_length=5, max_length=2000)
    suitable_conditions: list[str] = Field(min_length=1)
    risk_notes: list[str] = Field(min_length=1)
    action_steps: list[str] = Field(min_length=1)
    budget_min_cny: float | None = Field(default=None, ge=0)
    budget_max_cny: float | None = Field(default=None, ge=0)
    hours_per_week_min: float | None = Field(default=None, ge=0, le=168)
    source_notes: str = Field(min_length=5, max_length=2000)
