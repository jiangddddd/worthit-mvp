-- 什么值得做 / MVP V1.0 / SQLite 3.37+ reference schema
-- IMPORTANT: Review-only reference. Use SQLAlchemy + Alembic migration as source of truth.
-- 时间统一以 TEXT 存储 ISO 8601 UTC（如 2026-12-01T02:30:00.123Z），由应用层或下方默认值生成；
-- SQLite 不支持 ON UPDATE，updated_at 由触发器自动维护（或由 SQLAlchemy onupdate 处理，二者取一）。
-- 连接时必须执行 PRAGMA foreign_keys = ON，否则外键不生效。

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  public_id TEXT NOT NULL UNIQUE CHECK (length(public_id) = 26),
  user_type TEXT NOT NULL DEFAULT 'GUEST',
  display_name TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  CHECK (user_type IN ('GUEST','REGISTERED','ADMIN'))
);

CREATE TRIGGER trg_users_updated_at AFTER UPDATE ON users
BEGIN
  UPDATE users SET updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = NEW.id;
END;

CREATE TABLE user_sessions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  token_sha256 BLOB NOT NULL CHECK (length(token_sha256) = 32),
  expires_at TEXT NOT NULL,
  revoked_at TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  CONSTRAINT uq_session_token UNIQUE (token_sha256),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX idx_sessions_user ON user_sessions (user_id);
CREATE INDEX idx_sessions_exp ON user_sessions (expires_at);

CREATE TABLE assessments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  public_id TEXT NOT NULL UNIQUE CHECK (length(public_id) = 26),
  user_id INTEGER NOT NULL,
  mode TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT 'OTHER',
  question TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'PENDING',
  current_version_no INTEGER NOT NULL DEFAULT 0,
  deleted_at TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  CHECK (mode IN ('EVALUATE','DISCOVER')),
  CHECK (category IN ('JOB','SIDE_HUSTLE','CAREER','BUSINESS','OTHER')),
  CHECK (status IN ('PENDING','RUNNING','COMPLETED','NEEDS_INFO','FAILED','DELETING','DELETED')),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX idx_assess_user_created ON assessments (user_id, created_at);
CREATE INDEX idx_assess_status ON assessments (status, created_at);

CREATE TRIGGER trg_assessments_updated_at AFTER UPDATE ON assessments
BEGIN
  UPDATE assessments SET updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = NEW.id;
END;

CREATE TABLE assessment_turns (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  assessment_id INTEGER NOT NULL,
  role TEXT NOT NULL DEFAULT 'USER',
  message_text TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  CHECK (role IN ('USER','ASSISTANT','SYSTEM_NOTE')),
  FOREIGN KEY (assessment_id) REFERENCES assessments(id) ON DELETE CASCADE
);
CREATE INDEX idx_turns_assessment ON assessment_turns (assessment_id, id);

-- File belongs to user before any assessment exists.
CREATE TABLE upload_assets (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  public_id TEXT NOT NULL UNIQUE CHECK (length(public_id) = 26),
  owner_user_id INTEGER NOT NULL,
  assessment_id INTEGER,
  turn_id INTEGER,
  storage_key TEXT NOT NULL CHECK (length(storage_key) <= 512),
  mime_type TEXT NOT NULL,
  byte_size INTEGER NOT NULL CHECK (byte_size >= 0),
  sha256 BLOB NOT NULL CHECK (length(sha256) = 32),
  state TEXT NOT NULL DEFAULT 'UPLOADED',
  expires_at TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  deleted_at TEXT,
  CHECK (state IN ('UPLOADED','BOUND','DELETING','DELETED')),
  FOREIGN KEY (owner_user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (assessment_id) REFERENCES assessments(id) ON DELETE SET NULL,
  FOREIGN KEY (turn_id) REFERENCES assessment_turns(id) ON DELETE SET NULL
);
CREATE INDEX idx_upload_owner ON upload_assets (owner_user_id, state);
CREATE INDEX idx_upload_assess ON upload_assets (assessment_id);
CREATE INDEX idx_upload_exp ON upload_assets (expires_at);

CREATE TABLE analysis_jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  public_id TEXT NOT NULL UNIQUE CHECK (length(public_id) = 26),
  user_id INTEGER NOT NULL,
  assessment_id INTEGER NOT NULL,
  requested_version_no INTEGER NOT NULL,
  idempotency_key TEXT NOT NULL,
  request_sha256 BLOB NOT NULL CHECK (length(request_sha256) = 32),
  state TEXT NOT NULL DEFAULT 'PENDING',
  attempt_count INTEGER NOT NULL DEFAULT 0,
  error_code TEXT,
  started_at TEXT,
  finished_at TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  CONSTRAINT uq_idempotency_per_user UNIQUE (user_id, idempotency_key),
  CONSTRAINT uq_assessment_job_version UNIQUE (assessment_id, requested_version_no),
  CHECK (state IN ('PENDING','RUNNING','SUCCEEDED','NEEDS_INFO','FAILED','CANCELLED')),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (assessment_id) REFERENCES assessments(id) ON DELETE CASCADE
);
CREATE INDEX idx_jobs_state_created ON analysis_jobs (state, created_at);

CREATE TABLE assessment_versions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  assessment_id INTEGER NOT NULL,
  version_no INTEGER NOT NULL,
  result_kind TEXT NOT NULL,
  decision TEXT,
  confidence TEXT,
  evidence_level TEXT,
  result_json TEXT NOT NULL CHECK (json_valid(result_json)),
  model_name TEXT,
  prompt_version TEXT NOT NULL,
  rules_version TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  CONSTRAINT uq_versions_assess_no UNIQUE (assessment_id, version_no),
  CHECK (result_kind IN ('EVALUATE','DISCOVER')),
  CHECK (decision IS NULL OR decision IN ('TRY','CAUTION','AVOID','INSUFFICIENT')),
  CHECK (confidence IS NULL OR confidence IN ('HIGH','MEDIUM','LOW')),
  CHECK (evidence_level IS NULL OR evidence_level IN ('SUFFICIENT','PARTIAL','INSUFFICIENT')),
  FOREIGN KEY (assessment_id) REFERENCES assessments(id) ON DELETE CASCADE
);

-- Only public-web/case sources here, never private user screenshots.
CREATE TABLE sources (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  url_sha256 BLOB NOT NULL CHECK (length(url_sha256) = 32),
  source_url TEXT NOT NULL,
  title TEXT NOT NULL CHECK (length(title) <= 500),
  publisher TEXT,
  source_type TEXT NOT NULL DEFAULT 'PUBLIC_WEB',
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  CONSTRAINT uq_source_urlhash UNIQUE (url_sha256),
  CHECK (source_type IN ('OFFICIAL','PUBLIC_WEB','CURATED'))
);

CREATE TABLE source_snapshots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_id INTEGER NOT NULL,
  fetched_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  published_at TEXT,
  excerpt_text TEXT,
  content_sha256 BLOB NOT NULL CHECK (length(content_sha256) = 32),
  fetch_status TEXT NOT NULL DEFAULT 'SUCCESS',
  CHECK (fetch_status IN ('SUCCESS','PARTIAL','UNAVAILABLE')),
  FOREIGN KEY (source_id) REFERENCES sources(id) ON DELETE RESTRICT
);
CREATE INDEX idx_snapshot_source_time ON source_snapshots (source_id, fetched_at);

CREATE TABLE version_evidence (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  version_id INTEGER NOT NULL,
  source_snapshot_id INTEGER NOT NULL,
  claim_id TEXT NOT NULL,
  claim_text TEXT NOT NULL,
  support_type TEXT NOT NULL DEFAULT 'SUPPORTS',
  CONSTRAINT uq_ve_claim_source UNIQUE (version_id, claim_id, source_snapshot_id),
  CHECK (support_type IN ('SUPPORTS','CONTRADICTS','CONTEXT')),
  FOREIGN KEY (version_id) REFERENCES assessment_versions(id) ON DELETE CASCADE,
  FOREIGN KEY (source_snapshot_id) REFERENCES source_snapshots(id) ON DELETE RESTRICT
);
CREATE INDEX idx_ve_version ON version_evidence (version_id);
CREATE INDEX idx_ve_snapshot ON version_evidence (source_snapshot_id);

CREATE TABLE risk_rules (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,
  description TEXT NOT NULL,
  severity TEXT NOT NULL DEFAULT 'MEDIUM',
  enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0,1)),
  rule_version TEXT NOT NULL DEFAULT '1.0',
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  CHECK (severity IN ('LOW','MEDIUM','HIGH'))
);

CREATE TRIGGER trg_risk_rules_updated_at AFTER UPDATE ON risk_rules
BEGIN
  UPDATE risk_rules SET updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = NEW.id;
END;

CREATE TABLE risk_hits (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  version_id INTEGER NOT NULL,
  rule_id INTEGER NOT NULL,
  explanation TEXT NOT NULL,
  evidence_note TEXT,
  FOREIGN KEY (version_id) REFERENCES assessment_versions(id) ON DELETE CASCADE,
  FOREIGN KEY (rule_id) REFERENCES risk_rules(id) ON DELETE RESTRICT
);
CREATE INDEX idx_risk_hit_version ON risk_hits (version_id);

CREATE TABLE opportunity_cards (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slug TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT 'SIDE_HUSTLE',
  summary TEXT NOT NULL,
  suitable_conditions TEXT NOT NULL CHECK (json_valid(suitable_conditions)),
  risk_notes TEXT NOT NULL CHECK (json_valid(risk_notes)),
  action_steps TEXT NOT NULL CHECK (json_valid(action_steps)),
  budget_min_cny NUMERIC(12,2),
  budget_max_cny NUMERIC(12,2),
  hours_per_week_min NUMERIC(5,1),
  source_notes TEXT,
  status TEXT NOT NULL DEFAULT 'DRAFT',
  reviewer_user_id INTEGER,
  reviewed_at TEXT,
  published_at TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  CHECK (status IN ('DRAFT','IN_REVIEW','PUBLISHED','ARCHIVED')),
  CHECK (category IN ('JOB','SIDE_HUSTLE','CAREER','BUSINESS','OTHER')),
  CHECK (budget_min_cny IS NULL OR budget_min_cny >= 0),
  CHECK (budget_max_cny IS NULL OR budget_max_cny >= 0),
  FOREIGN KEY (reviewer_user_id) REFERENCES users(id) ON DELETE SET NULL
);
CREATE INDEX idx_opportunity_status ON opportunity_cards (status, category, reviewed_at);

CREATE TRIGGER trg_opportunity_cards_updated_at AFTER UPDATE ON opportunity_cards
BEGIN
  UPDATE opportunity_cards SET updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = NEW.id;
END;

CREATE TABLE discovery_impressions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  version_id INTEGER NOT NULL,
  opportunity_id INTEGER NOT NULL,
  rank_position INTEGER NOT NULL CHECK (rank_position >= 0),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  CONSTRAINT uq_discovery_card UNIQUE (version_id, opportunity_id),
  FOREIGN KEY (version_id) REFERENCES assessment_versions(id) ON DELETE CASCADE,
  FOREIGN KEY (opportunity_id) REFERENCES opportunity_cards(id) ON DELETE RESTRICT
);
CREATE INDEX idx_disc_card ON discovery_impressions (opportunity_id);

CREATE TABLE feedback (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  assessment_id INTEGER NOT NULL,
  version_id INTEGER,
  user_id INTEGER NOT NULL,
  feedback_type TEXT NOT NULL,
  comment TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  CHECK (feedback_type IN ('HELPFUL','NOT_HELPFUL','FACT_ERROR','UNFAIR_CLAIM','OTHER')),
  FOREIGN KEY (assessment_id) REFERENCES assessments(id) ON DELETE CASCADE,
  FOREIGN KEY (version_id) REFERENCES assessment_versions(id) ON DELETE SET NULL,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX idx_feedback_assessment ON feedback (assessment_id);
CREATE INDEX idx_feedback_type_time ON feedback (feedback_type, created_at);

CREATE TABLE admin_audit_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  admin_user_id INTEGER,
  action TEXT NOT NULL,
  target_type TEXT NOT NULL,
  target_public_id TEXT,
  summary TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  FOREIGN KEY (admin_user_id) REFERENCES users(id) ON DELETE SET NULL
);
CREATE INDEX idx_audit_time ON admin_audit_logs (created_at);

-- Deletion outbox holds object keys until object-store removal succeeds.
-- Must be reconciled; do not retain completed sensitive keys indefinitely.
CREATE TABLE deletion_jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER,
  assessment_public_id TEXT NOT NULL CHECK (length(assessment_public_id) = 26),
  object_keys_json TEXT NOT NULL CHECK (json_valid(object_keys_json)),
  status TEXT NOT NULL DEFAULT 'PENDING',
  attempts INTEGER NOT NULL DEFAULT 0,
  last_error_code TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
  completed_at TEXT,
  CHECK (status IN ('PENDING','RUNNING','SUCCEEDED','FAILED')),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);
CREATE INDEX idx_deletion_status ON deletion_jobs (status, created_at);
