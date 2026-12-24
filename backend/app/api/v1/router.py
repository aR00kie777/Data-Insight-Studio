"""v1 路由汇总。"""

from fastapi import APIRouter

from . import analyze, data, methods

router = APIRouter(prefix="/api")

router.include_router(data.router, tags=["数据"])
router.include_router(methods.router, tags=["方法"])
router.include_router(analyze.router, tags=["分析"])
