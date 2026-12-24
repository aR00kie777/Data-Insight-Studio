"""分析调度服务：请求 -> 算法 -> 统一响应的编排层。"""

from __future__ import annotations

import time
import uuid

import pandas as pd

from app.algorithms import REGISTRY
from app.schemas import AnalyzeRequest, AnalyzeResponse
from app.services.dataset_store import dataset_store
from app.services.methods_catalog import check_requirements, get_method
from app.utils.errors import AnalysisError, ValidationError
from app.utils.serialization import to_native


def run_analysis(payload: AnalyzeRequest) -> AnalyzeResponse:
    """执行一次分析并返回统一响应。

    Args:
        payload: 分析请求（数据集 id、列配置、方法、参数）。

    Returns:
        统一分析响应，含 figures / tables / summary。

    Raises:
        ValidationError: 数据集不存在、方法不支持或数据不满足要求。
        AnalysisError: 算法执行失败（已做统一转译）。
    """
    started = time.perf_counter()

    method = get_method(payload.method)
    if method is None:
        raise ValidationError(f"不支持的分析方法：{payload.method}。")

    try:
        df, _ = dataset_store.get(payload.fileId)
    except KeyError as exc:
        raise ValidationError(str(exc)) from exc

    # 前置数据要求校验（与前端置灰逻辑一致，后端兜底）
    reasons = check_requirements(method, payload.columns, len(df))
    if reasons:
        raise ValidationError(
            f"{method.name} 的数据要求未满足：{'；'.join(reasons)}。"
        )

    # 按用户修正后的列类型，覆盖数据推断（仅参与分析的列）
    # 算法内部通过 columns 参数读取类型，DataFrame 保持原样。
    analyze_fn = REGISTRY.get(payload.method)
    if analyze_fn is None:
        raise ValidationError(f"方法 {payload.method} 尚未注册分析函数。")

    try:
        result = analyze_fn(df, payload.columns, payload.params)
    except AnalysisError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise AnalysisError(f"分析执行失败：{exc}") from exc

    elapsed = time.perf_counter() - started

    return AnalyzeResponse(
        taskId=uuid.uuid4().hex[:10],
        method=payload.method,
        methodName=method.name,
        elapsed=round(elapsed, 3),
        rows=int(len(df)),
        cols=int(len(payload.columns)),
        summary=to_native(result.summary),
        figures=result.figures,
        tables=result.tables,
        warnings=result.warnings,
    )
