"""分析执行接口。"""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas import AnalyzeRequest, AnalyzeResponse
from app.services.analysis_service import run_analysis

router = APIRouter()


@router.post("/analyze", response_model=AnalyzeResponse, summary="执行数据分析")
async def analyze(payload: AnalyzeRequest) -> AnalyzeResponse:
    """按指定方法与参数执行分析，返回统一 figure 结果。"""
    return run_analysis(payload)
