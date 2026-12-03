# 02｜技术架构、SQLite 模型与 API 规范

**状态**：供 Codex 实施的技术基线，实际版本以仓库 OpenAPI、Alembic 和自动化测试为准。

## 1. 总体架构

```mermaid
flowchart TD
  U[React H5 / Web] -->|HTTPS / Cookie| A[FastAPI API]
  A -->|SQLAlchemy 2.x| M[(SQLite 3.37+)]
  A -->|任务入队 / 限流| R[(Redis)]
  R --> W[异步 Worker]
  W --> C[输入分类与事实抽取]
  C --> S[SearchProvider + 来源快照]
  C --> P[多模态图片理解]
  S --> K[风险规则引擎]
  P --> K
  K --> L[LLM 决策 + JSON Schema]
  L --> V[事实引用与结构校验]
  V --> M
  W --> O[(文件/对象存储)]
  A --> O
  V -->|异常/高风险| Q[人工质量复核队列]
```

- 前端：React + TypeScript + Vite + Tailwind CSS + React Router + TanStack Query。
- 后端：Python 3.12+、FastAPI、Pydantic 2、SQLAlchemy 2、Alembic、SQLite 驱动 `aiosqlite`；连接时必须 `PRAGMA foreign_keys = ON`，建议 WAL 模式。
- 异步：Redis + Celery/RQ（首版选一个）；正式任务状态持久化到 SQLite。SQLite 为单写库，Worker 写并发保持低位，避免写锁竞争。
- 文件：本地开发通过 `StorageProvider(Local)`，生产使用 S3 兼容对象存储；统一使用不可猜测的 `storage_key`。
- AI：支持多模态、结构化输出的中国境内合规服务；`ModelProvider` 可替换。
- 检索：`SearchProvider` 可替换；禁止在未配置的状态下假装查到资料。
- 服务器：Docker Compose，Nginx 终止 TLS，固定依赖版本。

## 2. 模块边界

```text
backend/app/
  api/v1/                  # auth, uploads, assessments, discover, feedback, admin
  core/                    # config, security, errors, metrics
  db/                      # session, migrations initialization
  models/                  # SQLAlchemy ORM
  schemas/                 # Pydantic + response models
  repositories/            # DB queries with owner scoping
  services/assessment/     # orchestration, report versioning
  services/extract/        # image and text fact extraction
  services/search/         # providers + source snapshot and dedup
  services/risk/           # deterministic rules and trace
  services/ai/             # provider / prompt / model/schema validation
  services/discovery/      # curated opportunity matching
  services/storage/        # local / S3
  workers/                 # queue handling, retries, cleanup
  tests/                   # unit, integration, security, eval
frontend/src/
  app/                     # router, providers
  pages/                   # home, analysis, discover, history, admin
  components/              # UI shared
  features/assessment/     # query form, result cards, version viewer
  features/discover/       # filters and opportunity cards
  features/feedback/       # report and feedback
  api/                     # generated or typed API clients
  types/                   # schemas as TS types
  styles/
deploy/
  compose.yaml
  nginx/
```

## 3. 两类流水线

### 3.1 EVALUATE 机会鉴定

1. **数据接入**：用户问题、已归属图片、可选补充资料。最多 3 图、每图 10MiB，严格校验 MIME 和实际文件头。
2. **结构化抽取**：主体名、项目/岗位、被宣称的投入/收入、约束条件、图片中用户可见文字。所有抽取事实都必须有 `USER_CLAIM` 标记。
3. **检索计划**：当具体主体/重大风险需要核实时，调用真实搜索提供商；最多 N 次查询和 M 个页面（配置）。执行 URL 安全检查并限定响应大小。
4. **来源登记**：将公开来源写到 `sources` 和 `source_snapshots`；记录抓取时间、摘要、哈希。避免模型自由编造引用 URL。
5. **风险规则**：执行 `RF01...RF10` 等 Python 规则，记录证据与触发原因。规则命中≠违法/诈骗结论。
6. **经济模型**：确定性计算器处理用户给出的真实投入及已说明的假设；模型不得猜测“实际平均利润”。
7. **决策生成**：加载 `prompts/system_evaluate.md`，要求符合 `schemas/evaluate_result.schema.json`。
8. **事实审校**：逐条确认 `facts[].source_snapshot_id` 对应本次检索记录。假设、用户自述、推断不得冒充核查事实。
9. **结果提交**：在单个 DB 事务内创建版本、关联证据与风险、更新 `assessments.current_version_no` 和作业状态。
10. **降级**：无法联网或证据不足时，给出明确的局限、条件性建议或 INSUFFICIENT；绝不展示“已查证”。

### 3.2 DISCOVER 发现方向

1. 用户填技能、可用时间、可承受损失，可补充行业偏好和地区（只在确有必要时采集）。
2. 从 `opportunity_cards WHERE status='PUBLISHED'` 获取已审候选。
3. 通过**明确规则**先筛预算上限、技能门槛、是否允许远程等硬条件。
4. 传给模型的是候选卡片事实与用户自述；模型最多挑选 3 项并说明匹配理由和验证步骤。
5. 所有输出的 `opportunity_id` 必须在候选集合里；不允许 AI 创造新卡片。
6. 无匹配候选时 `status=NO_MATCH`，附条件澄清或其他自学路径，不推荐不存在的项目。

## 4. 关键数据模型与删除一致性

正式参考 DDL：`db/001_schema.sqlite.sql`。核心关系：

```mermaid
 erDiagram
  USERS ||--o{ USER_SESSIONS : owns
  USERS ||--o{ UPLOAD_ASSETS : owns
  USERS ||--o{ ASSESSMENTS : creates
  ASSESSMENTS ||--o{ ASSESSMENT_TURNS : has
  ASSESSMENTS ||--o{ ASSESSMENT_VERSIONS : has
  ASSESSMENTS ||--o{ ANALYSIS_JOBS : processes
  ASSESSMENTS ||--o{ UPLOAD_ASSETS : attaches
  ASSESSMENT_VERSIONS ||--o{ VERSION_EVIDENCE : cites
  SOURCES ||--o{ SOURCE_SNAPSHOTS : snapshot
  SOURCE_SNAPSHOTS ||--o{ VERSION_EVIDENCE : supports
  ASSESSMENT_VERSIONS ||--o{ RISK_HITS : contains
  RISK_RULES ||--o{ RISK_HITS : triggers
  USERS ||--o{ FEEDBACK : gives
  OPPORTUNITY_CARDS ||--o{ DISCOVERY_IMPRESSIONS : shown
```

### 4.1 上传在建任务之前发生

`upload_assets.owner_user_id NOT NULL`，`assessment_id NULL`。上传必须经会话鉴权生成归属；创建任务时 `SELECT upload_assets ... WHERE owner_user_id=? AND assessment_id IS NULL` 绑定；已绑定其他任务或他人的附件拒绝。对于追问，同一用户可将新附件绑定同一任务，但不能跨任务复用旧附件 ID。

### 4.2 版本和证据

`assessment_versions` 用 `UNIQUE(assessment_id, version_no)`；`version_evidence` 绑定**特定报告版本**与**特定公开来源快照**，而不是只引用一个会随网页变化的 URL。

用户口述与截图不是公开已核实来源，放在 `result_json.assumptions / user_claims` 等独立字段；前端不能给这些内容加“官方核实”图标。

### 4.3 删除策略

- 用户删除任务：软删除显示状态 → 后台撤销未运行任务 → DB 事务删除其报告/追问/版本证据关联/风险/反馈 → 异步清理所有附件和派生文件；清理结果可审计。
- `source_snapshots` 只保存公共资料、不含用户私有截图和私人文档，可以按独立公共索引保留；不允许误把私密用户材料缓存为公共证据。
- 用户注销：撤销所有会话，清理所属评估及附件；必要的法定保留记录按政策隔离、受限访问。
- 数据库事务无法覆盖对象存储，必须有 `deletion_jobs` 或等效**可靠重试**与定期孤儿对象清扫，避免只删 DB 没删文件。

### 4.4 时间约定

SQLite 统一以 TEXT 保存 ISO 8601 UTC 毫秒时间（如 `2026-12-01T02:30:00.123Z`）；API 输出带 `Z` 的 ISO 8601 UTC 时间；前端按用户本地时间显示。不能把 UTC 无时区时间当成本地时间反复转换。

## 5. 任务状态与幂等

作业 `analysis_jobs` 生命周期：

```text
PENDING -> RUNNING -> SUCCEEDED
                  -> NEEDS_INFO
                  -> FAILED (after bounded retries)
PENDING/RUNNING -> CANCELLED (user deletion/revocation)
```

- `assessments.status` 映射用户可见最新任务状态；报告版本创建成功才设为 COMPLETED。
- `Idempotency-Key`：客户端发每次创建/追问请求的随机稳定键；SQLite `UNIQUE(user_id, idempotency_key)`；相同键与相同 body 返回原结果，不同 body 返回 409。
- 不同用户相同键互不干扰；一次性报错不应该无限重试。
- Worker 使用 DB 锁/状态 compare-and-set 领取任务，最多 3 次受控重试；成功写入报告需保持事务原子性。
- 需要限制并发/模型用量，避免访客攻击造成账单失控。

## 6. REST API 合约

基路径 `/api/v1`， JSON UTF-8，错误格式统一：

```json
{"error":{"code":"VALIDATION_ERROR","message":"输入内容无效","details":{}} ,"request_id":"..."}
```

`public_id` 由后端生成随机 ULID；**不能**作为认证凭据。

### 6.1 会话

`POST /sessions/guest`：创建访客会话，返回 user 公共 ID，并通过 HttpOnly/Secure/SameSite Cookie 发送令牌。必须绑定 CSRF 防御方案；生产跨站请求需校验 Origin/CSRF token。

`POST /sessions/logout`：撤销会话。管理员登录用单独认证体系，不通过修改访客参数升级角色。

### 6.2 上传附件

`POST /uploads`，`multipart/form-data` 包含 `file`，成功：`201 {"asset_id":"01...","mime_type":"image/png","size":12345,"expires_at":"...Z"}`。

上传时不要求存在评估，必须有 owner；未绑定文件有短期过期时间并定期删除。GET/下载不得暴露存储真实路径。

### 6.3 创建任务

`POST /assessments`，请求头 `Idempotency-Key`，异步返回 HTTP 202：

```json
{
  "mode":"EVALUATE",
  "question":"远程客服先交3000元押金，靠谱吗？",
  "attachment_ids":["01JUPLOAD00000000000000001"],
  "profile":{"skills":["客服"],"hours_per_week":8,"max_loss_cny":3000}
}
```

响应：

```json
{
  "assessment_id":"01JASSESS0000000000000001",
  "job_id":"01JJOB000000000000000001",
  "status":"PENDING",
  "poll_after_ms":1500
}
```

`POST /assessments` 对 DISCOVER 也可调用，`mode=DISCOVER`，问题可简短，profile 限定最小必要字段。若前端单独发起发现，也可提供 `POST /discover/recommendations` 包装接口，内部不得复制第二套分析业务逻辑。

### 6.4 查看结果

`GET /assessments/{assessment_id}` → 200。

处理中：

```json
{"assessment_id":"01...","mode":"EVALUATE","status":"RUNNING","current_version":0,"result":null}
```

完成时 `result` 包含 `schemas/evaluate_result.schema.json` 或 `discover_result.schema.json` 的结构。

`GET /assessments?cursor=&limit=20&mode=...` → 仅当前用户历史，按时间倒序，游标分页。

`GET /assessments/{id}/versions` → 可查看属于同一任务的所有有效版本。

### 6.5 追问与修正

`POST /assessments/{id}/follow-ups`，头 `Idempotency-Key`。

```json
{"message":"对方发来培训合同，退款只能退10%","attachment_ids":["01J..."]}
```

返回 202，后端生成 `requested_version=previous+1` 的 job，完成时创建新报告，记录模型说明的改变条件。

### 6.6 删除、反馈

`DELETE /assessments/{id}` → 202 删除已受理；不可再正常访问。重复删除必须幂等，不泄露他人的 ID 是否存在。

`POST /assessments/{id}/feedback` → 201，`{"type":"FACT_ERROR","comment":"引用与结论不符"}`。反馈类型 `HELPFUL/NOT_HELPFUL/FACT_ERROR/UNFAIR_CLAIM/OTHER`。

### 6.7 精选机会库

`GET /opportunities?skill=&budget_band=&time_band=&cursor=` → 只返回 PUBLISHED 且审核未过期的条目。

`GET /opportunities/{slug}` → 公开经过编辑审核的方向详情；不得把参考成本当成承诺收益。

### 6.8 管理接口

`GET /admin/reviews`、`GET /admin/assessments/{id}`、`PATCH /admin/risk-rules/{code}`、`POST /admin/opportunities`、`PATCH /admin/opportunities/{id}`、`GET /admin/feedback`。

管理员访问需 RBAC，所有变更写 `admin_audit_logs`，避免凭前端隐藏按钮做权限控制。

## 7. 数据和请求校验

- 问题长度 5—5000 字符，去除纯空白；富文本输入当作纯文本显示，防止 XSS。
- 访客单日任务数、并发数、图片总量、输入总 token 数均可配置。
- `max_loss_cny` 非负，可允许 null；不要把“我可投入 3000”误解为“一定可损失 3000”。
- `hours_per_week` 0—168；年龄、性别、民族等不是必填信息。
- `attachment_ids` 最大 3 个，必须属于请求用户。
- 图片解码前检测内容，处理 EXIF 定位信息，不可解压炸弹。
- 报告 JSON 通过 `jsonschema`/Pydantic 校验；所有链接源 ID 与候选机会 ID 都由服务端核查。

## 8. AI 提示词和结构化结果

- 提示词：`prompts/system_evaluate.md` / `system_discover.md`。
- JSON Schema：`schemas/evaluate_result.schema.json` / `discover_result.schema.json`。
- `facts` 只允许指向已在此次任务允许范围内的 `source_snapshot_id`。
- 模型不能以“引用格式看似合理”为由自行输入 URL。报告渲染由后端从来源表添加链接与标题。
- 经济计算：后端用 Decimal 计算实际已知金额。模拟情景必须显式标注 `scenario`、`assumptions`，不能显示“平均月入”等伪数据。
- `AVOID` 的主要理由若涉及具体主体的严重违法指控，必须升级人工审核或转为“存在高风险迹象/需核查”；不得把机器推断作为定罪事实。

## 9. 服务降级矩阵

| 场景 | 客户端结果 | 日志/监控 |
|---|---|---|
| 真实检索不可用 | 显示“本次未完成外部核验”；可基于用户信息给条件性结论 | `SEARCH_UNAVAILABLE` |
| 网页抓取超时 | 使用已取得的可信来源，标注范围局限 | `SOURCE_TIMEOUT` |
| 用户截图损坏 | 告知重传，不应继续引用截图 | `UPLOAD_DECODE_ERROR` |
| 模型 JSON 不符合 Schema | 限次修复；失败返回明确错误 | `SCHEMA_VALIDATION_ERROR` |
| 模型输出虚构 source_id | 删除无效事实 / 重新生成；持续失败则降低结论级别 | `SOURCE_ID_MISMATCH` |
| 重复 idempotency key，不同请求体 | HTTP 409 | `IDEMPOTENCY_CONFLICT` |
| 未登录/他人任务 | HTTP 401/404 | `ACCESS_DENIED` |
| 用户删除时 Worker 正在运行 | 作业取消、提交前二次校验任务可见状态 | `JOB_CANCELLED` |
| AI 供应商不可用 | 有限重试，然后 FAILED；不构造假报告 | `MODEL_UNAVAILABLE` |
| 无编辑审核候选 | DISCOVER=NO_MATCH | `NO_CURATED_CANDIDATES` |

## 10. 非功能要求

- API P95（不含 AI 工作流程）目标 < 500 ms；指标必须在真实测试环境验证。
- AI 异步评估 P90 目标 < 30 秒，超过时继续展示进度，不承诺具体完成时间。
- 可观测性：`request_id/job_id/model/prompt_version/provider/latency/token_usage/estimated_cost/error_code`；不在日志中明文写私密用户原文。
- 数据库：日常备份、恢复演练、最小权限业务账户，读写及迁移账户分离。
- 图片：对象存储私有桶；只签发短时下载授权，过期清理。
- 安全：限流、CSRF/CORS、CSP、SSRF 防护、可信代理头、参数化查询、依赖漏洞扫描、管理后台双因素认证（上线前建议）。
- 发布：开发/测试/生产隔离，环境变量注入，Nginx HTTPS。
