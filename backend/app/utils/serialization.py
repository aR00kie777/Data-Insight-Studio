"""NumPy / Pandas 标量到 JSON 原生类型的递归转换工具。

算法模块内部大量使用 numpy 标量（np.float64 / np.int64），这些类型无法被
标准 json 与 Pydantic 直接序列化。统一在此转换，避免每个算法各自处理。
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd


def to_native(value: Any) -> Any:
    """递归地把 numpy / pandas 对象转换成 JSON 可序列化的原生类型。

    特殊浮点值（NaN / inf）转换为 None，避免前端 ECharts 解析异常。

    Args:
        value: 任意待转换对象（标量、序列、字典、numpy/pandas 对象）。

    Returns:
        JSON 可序列化的原生 Python 对象。
    """
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        f = float(value)
        return f if math.isfinite(f) else None
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (np.datetime64, pd.Timestamp)):
        return str(value)
    if isinstance(value, np.ndarray):
        return to_native(value.tolist())
    if isinstance(value, (pd.Series, pd.Index)):
        return to_native(value.tolist())
    if isinstance(value, pd.DataFrame):
        return to_native(value.to_dict(orient="records"))
    if isinstance(value, dict):
        return {str(k): to_native(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_native(v) for v in value]
    # 兜底：尝试转字符串，保证接口永不因奇怪类型而崩
    try:
        return to_native(value.item())  # type: ignore[attr-defined]
    except Exception:  # pragma: no cover
        return str(value)


def finite_or_none(value: float) -> float | None:
    """把非有限浮点转为 None。"""
    return value if math.isfinite(float(value)) else None
