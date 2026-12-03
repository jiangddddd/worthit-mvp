import asyncio
import logging
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .config import settings
from .db import init_db
from .errors import ApiError, error_response
from .routers import admin, assessments, opportunities, sessions, uploads
from .services.analysis import recover_jobs, worker_loop

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await recover_jobs()
    task = asyncio.create_task(worker_loop())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


def trusted_origin(origin: str) -> bool:
    if origin == settings.app_base_url:
        return True
    if settings.app_env.lower() != "development":
        return False
    parsed = urlsplit(origin)
    return (parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1"}
            and parsed.path in {"", "/"} and not parsed.query and not parsed.fragment)


app = FastAPI(title="什么值得做 API", version="1.0.0", lifespan=lifespan)
local_origin_regex = r"^http://(localhost|127\.0\.0\.1)(:\d+)?$" if settings.app_env.lower() == "development" else None
app.add_middleware(CORSMiddleware, allow_origins=[settings.app_base_url], allow_origin_regex=local_origin_regex,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    request.state.request_id = request_id
    if request.method in {"POST", "PATCH", "PUT", "DELETE"}:
        origin = request.headers.get("origin")
        if origin and not trusted_origin(origin):
            return error_response(request_id, 403, "ORIGIN_REJECTED", "请求来源不受信任")
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, exc: ApiError):
    return error_response(request.state.request_id, exc.status_code, exc.code, exc.message, exc.details)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    errors = [{key: value for key, value in error.items() if key != "ctx"} for error in exc.errors()]
    return error_response(request.state.request_id, 422, "VALIDATION_ERROR", "输入内容无效", {"errors": errors})


@app.get("/api/v1/health")
async def health():
    return {"status": "ok", "database": "sqlite", "ai_configured": settings.ai_configured,
            "search_configured": settings.search_configured,
            "ai_notice": "未配置模型时，鉴定任务会明确失败，不生成模拟报告。"}


app.include_router(sessions.router, prefix="/api/v1")
app.include_router(uploads.router, prefix="/api/v1")
app.include_router(assessments.router, prefix="/api/v1")
app.include_router(opportunities.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")

# Production mode: serve the built React SPA from the same FastAPI process.
dist = Path(__file__).resolve().parents[2] / "app" / "dist"
if dist.exists():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
async def spa(full_path: str):
    if full_path.startswith("api/"):
        return error_response("n/a", 404, "API_NOT_FOUND", "接口不存在")
    index = dist / "index.html"
    if index.exists():
        return FileResponse(index)
    return error_response("n/a", 404, "FRONTEND_NOT_BUILT", "前端尚未构建；开发模式请使用 Vite 端口")
