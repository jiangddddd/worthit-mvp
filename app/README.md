# 什么值得做 · 本地 MVP

一个可运行的全栈 Web MVP：帮助用户对求职、兼职、副业、转行和创业机会进行风险鉴定，或从编辑审核的候选库中发现可低成本验证的方向。

## 已实现

- 机会鉴定：创建评估、图片附件、异步任务、报告版本、追问、证据快照与来源展示。
- 发现方向：按技能、预算和时间浏览已发布候选；提交个人条件后返回最多 3 个匹配方向。
- 历史记录：手机号或访客会话隔离、结果反馈、记录删除与附件清理队列。
- 手机号登录：`/login` 输入中国大陆手机号即可登录，同一号码自动找回同一账号及历史，30 天持久会话；退出后可再次登录。
- 管理后台：独立管理员凭据、候选创建/审核/发布/下架、RF01—RF10 风险规则管理、质量队列和审计日志。
- SQLite 持久化：SQLAlchemy 2 异步访问、WAL、外键、幂等键和任务原子领取。

## 技术栈

- 前端：React 19、TypeScript、Vite、Tailwind CSS。
- 后端：FastAPI、SQLAlchemy 2、aiosqlite。
- 数据库：SQLite，默认文件为 `backend/data/worthit.db`。

## Linux Docker 部署

使用单个容器运行前端、FastAPI 和 SQLite。镜像构建需要 Docker 24+ 及 Docker Compose 插件，无需在 Linux 上另外安装 Node.js 或 Python。

### 1. 准备配置

把整个项目目录复制到 Linux，在项目根目录执行：

```bash
cp docker-settings.example .env
chmod 600 .env
```

编辑 `.env`：

- `SESSION_SECRET` 和 `ADMIN_TOKEN` 必填，分别使用 `openssl rand -hex 32` 生成随机值。
- `APP_BASE_URL` 填浏览器实际访问地址，不带末尾斜杠，例如 `http://192.168.1.100:8000` 或 `https://worthit.example.com`。如修改 `APP_PORT`，这里的端口也要同步修改。
- 使用 Moonshot 时填写 `AI_API_KEY`；未配置时不会生成模拟报告。需要真实公开网页检索时再配置 Tavily。
- HTTP 部署保持 `COOKIE_SECURE=false`；只有完整启用 HTTPS 后才能设为 `true`。

### 2. 构建并启动

```bash
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:8000/api/v1/health
```

浏览器访问 `APP_BASE_URL`。局域网部署需要在 Linux 防火墙中放行 `APP_PORT`。更新代码后再次运行 `docker compose up -d --build` 即可。

### 3. 数据与安全

- SQLite 数据库和上传图片持久化在 Docker 命名卷 `worthit-data` 中，容器更新或重建不会清除。不要执行 `docker compose down -v`，除非确定要永久删除全部数据。
- Docker 构建会排除本地 `.env`、现有数据库、`node_modules` 和后端虚拟环境；首次启动使用一个全新的数据库，不会自动带走 Windows 上的现有记录。
- 容器使用非 root 用户运行，并带有健康检查和自动重启配置。
- 创建手机号账号后不要随意更换 `SESSION_SECRET`，否则原号码将无法匹配原账号。
- 当前免密登录不能验证手机号归属；对公网开放前必须接入短信验证码，并配置 HTTPS 与可信访问地址。

## 本地启动

### 1. 安装后端依赖

在项目根目录执行（Windows 示例）：

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

macOS / Linux 使用 `.venv/bin/python`。

### 2. 配置环境

复制 `backend/.env.example` 为 `backend/.env`。不修改也可以直接本地启动；默认不会调用真实 AI 或联网检索。

### 3. 启动前后端

```powershell
cd ../app
npm install
npm run dev -- --host 0.0.0.0 --port 7100
```

打开 `http://localhost:7100/`。`npm run dev` 会同时启动 FastAPI（8000）和 Vite（7100），CLI 的 host/port 参数会转发给 Vite。

## 手机号登录

访问 `/login`，输入 11 位中国大陆手机号即可登录，无需密码。首次使用会创建账号，之后同一手机号会找回同一个账号及其历史记录。Cookie 会话有效期为 30 天，退出后可用相同号码再次登录。

手机号不以明文入库：SQLite 仅保存使用 `SESSION_SECRET` 计算的 HMAC-SHA256 查找哈希，以及用于界面展示的脱敏号码。启动时会为旧 `users` 表自动补齐所需字段，不需要删除现有数据库。

从访客切换到手机号登录时，不会自动合并访客历史，避免在未验证号码归属时转移数据。这是**仅限本地 MVP 的免密体验，不具备手机号归属验证能力**；公开部署前必须接入短信验证码，并启用安全 Cookie、更换会话密钥和限制请求来源。

## AI 与真实检索

在 `backend/.env` 配置 OpenAI 兼容或 Moonshot 接口：

```dotenv
AI_PROVIDER=moonshot
AI_API_KEY=你的真实密钥
AI_API_BASE_URL=https://api.moonshot.cn/v1
AI_MODEL=kimi-k2.6
AI_VISION_MODEL=kimi-k2.6
```

可选 Tavily 公开网页检索：

```dotenv
SEARCH_PROVIDER=tavily
SEARCH_API_KEY=你的真实密钥
```

未配置真实模型时：

- “帮我判断”会明确失败并返回 `MODEL_UNAVAILABLE`，不会伪造报告。
- “给我方向”使用已发布候选库的规则匹配，并明确标注“规则匹配结果 · 非 AI 报告”。
- 未配置 Tavily 时，不会编造公开来源或检索链接。

## 管理后台

访问 `/admin`，输入 `ADMIN_TOKEN`。默认 `local-admin` 仅供本地开发；公开部署前必须更换，并同步修改 `SESSION_SECRET`、启用安全 Cookie、限制可信任来源。

首次初始化会写入 10 条风险规则和 12 个草稿候选。候选必须先填写审核依据与验证步骤，再由管理员发布，才会出现在公开方向库和规则匹配中。

## 数据与删除

- SQLite：`backend/data/worthit.db`
- 上传图片：`backend/data/uploads/`
- 测试数据库：`backend/data/test_worthit.db`

删除评估会立即屏蔽用户侧访问，并将附件加入异步清理队列。本地开发如需完全重置，停止服务后删除 `backend/data/worthit.db` 及 `backend/data/uploads/`，再次启动会重新建表和写入种子数据。

## 测试与构建

```powershell
cd backend
.venv\Scripts\python.exe -m pytest -q

cd ../app
npm run lint
npm run build
```

生产构建后，可单独启动 FastAPI 托管 API 与前端静态文件：

```powershell
cd ../backend
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

此时访问 `http://127.0.0.1:8000/`。这是本地 MVP，不等同于已经完成公网部署、真实模型联调或生产安全加固。
