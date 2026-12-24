"""FastAPI 应用入口。

启动：
    cd backend && ./.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import router as v1_router
from app.config import get_settings
from app.utils.errors import AnalysisError

settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="基于 Gower / PCA / DTW / CART / AGNES / DBSCAN 的在线数据分析可视化平台。",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AnalysisError)
async def analysis_error_handler(_request: Request, exc: AnalysisError) -> JSONResponse:
    """把业务异常转换为统一错误响应。"""
    return JSONResponse(
        status_code=400,
        content={
            "detail": exc.message,
            "error_type": exc.error_type,
            "hint": exc.hint,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """把 Pydantic 请求校验失败转换为友好提示。"""
    first = exc.errors()[0] if exc.errors() else {}
    loc = ".".join(str(x) for x in first.get("loc", []))
    msg = first.get("msg", "请求参数不合法")
    return JSONResponse(
        status_code=422,
        content={
            "detail": f"请求参数错误（{loc}）：{msg}",
            "error_type": "validation_error",
            "hint": "请检查参数范围后重试。",
        },
    )


app.include_router(v1_router)


@app.get("/api/health", tags=["系统"], summary="健康检查")
async def health() -> dict[str, str]:
    """返回服务健康状态。"""
    return {"status": "ok", "version": settings.APP_VERSION}


# 静态前端托管（必须放在所有 API 路由之后）
frontend_dir = settings.frontend_path
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        """返回前端单页应用入口。"""
        return FileResponse(str(frontend_dir / "index.html"))
