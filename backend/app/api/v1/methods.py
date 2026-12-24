"""方法元数据接口。"""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas import MethodMeta
from app.services.methods_catalog import METHODS

router = APIRouter()


@router.get("/methods", response_model=list[MethodMeta], summary="获取所有分析方法元数据")
async def list_methods() -> list[MethodMeta]:
    """返回全部方法的元数据，用于前端动态渲染卡片与参数表单。"""
    return METHODS
