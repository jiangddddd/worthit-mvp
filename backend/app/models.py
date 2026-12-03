from datetime import datetime, timezone
from sqlalchemy import BigInteger, ForeignKey, Index, Integer, Numeric, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(Text, unique=True)
    user_type: Mapped[str] = mapped_column(Text, default="GUEST")
    display_name: Mapped[str | None] = mapped_column(Text)
    phone_hash: Mapped[bytes | None] = mapped_column()
    phone_masked: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)
    updated_at: Mapped[str] = mapped_column(Text, default=utc_now, onupdate=utc_now)


class UserSession(Base):
    __tablename__ = "user_sessions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    token_sha256: Mapped[bytes] = mapped_column(unique=True)
    expires_at: Mapped[str] = mapped_column(Text)
    revoked_at: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)
    __table_args__ = (Index("idx_sessions_user", "user_id"), Index("idx_sessions_exp", "expires_at"))


class Assessment(Base):
    __tablename__ = "assessments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(Text, unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    mode: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(Text, default="OTHER")
    question: Mapped[str] = mapped_column(Text)
    profile_json: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(Text, default="PENDING")
    current_version_no: Mapped[int] = mapped_column(Integer, default=0)
    deleted_at: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)
    updated_at: Mapped[str] = mapped_column(Text, default=utc_now, onupdate=utc_now)
    __table_args__ = (Index("idx_assess_user_created", "user_id", "created_at"),)


class AssessmentTurn(Base):
    __tablename__ = "assessment_turns"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(Text, default="USER")
    message_text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)


class UploadAsset(Base):
    __tablename__ = "upload_assets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(Text, unique=True)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    assessment_id: Mapped[int | None] = mapped_column(ForeignKey("assessments.id", ondelete="SET NULL"))
    turn_id: Mapped[int | None] = mapped_column(ForeignKey("assessment_turns.id", ondelete="SET NULL"))
    storage_key: Mapped[str] = mapped_column(Text)
    mime_type: Mapped[str] = mapped_column(Text)
    byte_size: Mapped[int] = mapped_column(BigInteger)
    sha256: Mapped[bytes] = mapped_column()
    state: Mapped[str] = mapped_column(Text, default="UPLOADED")
    expires_at: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)
    deleted_at: Mapped[str | None] = mapped_column(Text)


class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(Text, unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"))
    requested_version_no: Mapped[int] = mapped_column(Integer)
    idempotency_key: Mapped[str] = mapped_column(Text)
    request_sha256: Mapped[bytes] = mapped_column()
    state: Mapped[str] = mapped_column(Text, default="PENDING")
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    error_code: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[str | None] = mapped_column(Text)
    finished_at: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)
    __table_args__ = (Index("uq_idempotency_per_user", "user_id", "idempotency_key", unique=True), Index("uq_assessment_job_version", "assessment_id", "requested_version_no", unique=True))


class AssessmentVersion(Base):
    __tablename__ = "assessment_versions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"))
    version_no: Mapped[int] = mapped_column(Integer)
    result_kind: Mapped[str] = mapped_column(Text)
    decision: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[str | None] = mapped_column(Text)
    evidence_level: Mapped[str | None] = mapped_column(Text)
    result_json: Mapped[str] = mapped_column(Text)
    model_name: Mapped[str | None] = mapped_column(Text)
    prompt_version: Mapped[str] = mapped_column(Text)
    rules_version: Mapped[str] = mapped_column(Text, default="1.0")
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)
    __table_args__ = (Index("uq_versions_assess_no", "assessment_id", "version_no", unique=True),)


class Source(Base):
    __tablename__ = "sources"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    url_sha256: Mapped[bytes] = mapped_column(unique=True)
    source_url: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    publisher: Mapped[str | None] = mapped_column(Text)
    source_type: Mapped[str] = mapped_column(Text, default="PUBLIC_WEB")
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)


class SourceSnapshot(Base):
    __tablename__ = "source_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="RESTRICT"))
    fetched_at: Mapped[str] = mapped_column(Text, default=utc_now)
    published_at: Mapped[str | None] = mapped_column(Text)
    excerpt_text: Mapped[str | None] = mapped_column(Text)
    content_sha256: Mapped[bytes] = mapped_column()
    fetch_status: Mapped[str] = mapped_column(Text, default="SUCCESS")


class VersionEvidence(Base):
    __tablename__ = "version_evidence"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("assessment_versions.id", ondelete="CASCADE"))
    source_snapshot_id: Mapped[int] = mapped_column(ForeignKey("source_snapshots.id", ondelete="RESTRICT"))
    claim_id: Mapped[str] = mapped_column(Text)
    claim_text: Mapped[str] = mapped_column(Text)
    support_type: Mapped[str] = mapped_column(Text, default="SUPPORTS")


class RiskRule(Base):
    __tablename__ = "risk_rules"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(Text, unique=True)
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(Text, default="MEDIUM")
    enabled: Mapped[int] = mapped_column(Integer, default=1)
    rule_version: Mapped[str] = mapped_column(Text, default="1.0")
    updated_at: Mapped[str] = mapped_column(Text, default=utc_now, onupdate=utc_now)


class RiskHit(Base):
    __tablename__ = "risk_hits"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("assessment_versions.id", ondelete="CASCADE"))
    rule_id: Mapped[int] = mapped_column(ForeignKey("risk_rules.id", ondelete="RESTRICT"))
    explanation: Mapped[str] = mapped_column(Text)
    evidence_note: Mapped[str | None] = mapped_column(Text)


class OpportunityCard(Base):
    __tablename__ = "opportunity_cards"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    title: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(Text, default="SIDE_HUSTLE")
    summary: Mapped[str] = mapped_column(Text)
    suitable_conditions: Mapped[str] = mapped_column(Text)
    risk_notes: Mapped[str] = mapped_column(Text)
    action_steps: Mapped[str] = mapped_column(Text)
    budget_min_cny: Mapped[float | None] = mapped_column(Numeric(12, 2))
    budget_max_cny: Mapped[float | None] = mapped_column(Numeric(12, 2))
    hours_per_week_min: Mapped[float | None] = mapped_column(Numeric(5, 1))
    source_notes: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="DRAFT")
    reviewer_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)
    updated_at: Mapped[str] = mapped_column(Text, default=utc_now, onupdate=utc_now)


class DiscoveryImpression(Base):
    __tablename__ = "discovery_impressions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("assessment_versions.id", ondelete="CASCADE"))
    opportunity_id: Mapped[int] = mapped_column(ForeignKey("opportunity_cards.id", ondelete="RESTRICT"))
    rank_position: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)
    __table_args__ = (Index("uq_discovery_card", "version_id", "opportunity_id", unique=True),)


class Feedback(Base):
    __tablename__ = "feedback"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"))
    version_id: Mapped[int | None] = mapped_column(ForeignKey("assessment_versions.id", ondelete="SET NULL"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    feedback_type: Mapped[str] = mapped_column(Text)
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)


class AdminAuditLog(Base):
    __tablename__ = "admin_audit_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    admin_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(Text)
    target_type: Mapped[str] = mapped_column(Text)
    target_public_id: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)


class DeletionJob(Base):
    __tablename__ = "deletion_jobs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    assessment_public_id: Mapped[str] = mapped_column(Text)
    object_keys_json: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="PENDING")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error_code: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)
    completed_at: Mapped[str | None] = mapped_column(Text)
