# Codex Sprint 1｜基础闭环

请在已阅读 `codex/00_项目总指令.md` 后执行本 Sprint。

## 完成范围

1. 初始化前后端项目与 Docker Compose（SQLite 随 API/Worker 使用本地文件卷，无需独立数据库容器；Redis、API、Worker、Web；Nginx 可作为后续生产模板）。
2. 将 `db/001_schema.sqlite.sql` 设计转写为 SQLAlchemy Models + Alembic 初始迁移，迁移必须可以在空库运行。**不要执行 SQL 文件后再重复 Alembic 建表。**
3. 建立访客 Session Cookie 与密码学安全的 token 哈希、过期及退出。
4. 实现 `POST /sessions/guest`、`POST /assessments`、`GET /assessments/{id}`、`GET /assessments`、`DELETE /assessments/{id}`。
5. 建立异步 Job 持久化状态、Idempotency-Key、基本重试和 Worker。
6. 接入真实 ModelProvider（从环境变量读取）；支持 EVALUATE JSON Schema 校验。没有 API Key 时应明确返回可诊断失败状态，不得伪造报告。
7. 首页、提问输入、任务等待、结构化结果卡片、历史列表与删除；视觉风格遵循品牌“什么值得做”，移动端优先。
8. 接入请求验证、基础限流、CSRF/Origin 校验、请求日志与错误格式。
9. 通过单元测试和至少两用户的越权集成测试。

## 验收步骤

- `docker compose up --build` 启动服务，`alembic upgrade head` 可完成迁移。
- 打开首页，创建访客、提交问题、轮询结果，能看到真实模型响应或明确的模型不可用错误。
- 重复 Idempotency-Key 与相同请求体只创建一个任务；不同请求体返回 409。
- 用户 A 无法查看、删除用户 B 的评估。
- 迁移可重跑，测试数据库可清理重建。
- 报告结果与 `schemas/evaluate_result.schema.json` 对齐。

## 汇报

列出变更文件、服务启动命令、迁移文件、所有测试命令和结果、未完成项。完成后**停止，不提前开发 Sprint 2**。
