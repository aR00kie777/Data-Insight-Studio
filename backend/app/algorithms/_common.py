"""算法模块共享辅助函数。

集中处理列筛选、缺失值、标签编码等公共逻辑，避免各算法重复实现。
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from app.schemas import ColumnSpec, ColumnType
from app.utils.errors import ValidationError
from app.utils.serialization import to_native


def select_columns(
    df: pd.DataFrame,
    columns: list[ColumnSpec],
    types: set[ColumnType],
    *,
    min_count: int = 1,
    purpose: str = "分析",
) -> list[str]:
    """按类型筛选出参与分析的列名，并做数量校验。

    Args:
        df: 原始数据表。
        columns: 字段配置列表。
        types: 允许的列类型集合。
        min_count: 至少需要的列数。
        purpose: 用于错误提示的用途描述。

    Returns:
        过滤后的列名列表（保持原始顺序）。

    Raises:
        ValidationError: 可用列数量不足或列不存在于数据表。
    """
    names = [
        c.name for c in columns
        if c.type in types and c.name in df.columns
    ]
    if len(names) < min_count:
        want = "/".join(sorted(t.value for t in types))
        raise ValidationError(
            f"{purpose}需要至少 {min_count} 个类型为 {want} 的列，当前只有 {len(names)} 个。",
            hint="请返回“数据预览”步骤，把合适的列类型调整为对应类型后重试。",
        )
    return names


def numeric_matrix(
    df: pd.DataFrame,
    names: list[str],
    *,
    missing: str = "mean",
    standardize: str = "zscore",
) -> tuple[np.ndarray, np.ndarray]:
    """提取数值矩阵并处理缺失值与标准化。

    Args:
        df: 原始数据表。
        names: 数值列名。
        missing: 缺失值策略，"mean"（均值填充）或 "drop"（丢弃整行）。
        standardize: "zscore" / "none"。

    Returns:
        (矩阵 ndarray, 保留下来的行索引 ndarray)。
    """
    data = df[names].apply(pd.to_numeric, errors="coerce")

    if missing == "drop":
        mask = data.notna().all(axis=1).to_numpy()
        data = data[mask]
        kept = df.index.to_numpy()[mask]
    else:
        data = data.fillna(data.mean(numeric_only=True))
        # 整列缺失时均值仍为 NaN，用 0 兜底
        data = data.fillna(0.0)
        kept = df.index.to_numpy()

    mat = data.to_numpy(dtype=float)

    if standardize == "zscore":
        std = mat.std(axis=0)
        std[std == 0] = 1.0  # 常数列标准差为 0，避免除零
        mat = (mat - mat.mean(axis=0)) / std

    return mat, kept


def encode_labels(series: pd.Series) -> tuple[np.ndarray, list[str]]:
    """把任意类别标签编码为 0..K-1 的整数。

    Args:
        series: 含类别标签的序列。

    Returns:
        (整数编码数组, 类别名称列表)。
    """
    filled = series.fillna("__MISSING__").astype(str)
    classes = sorted(filled.unique().tolist())
    lookup = {label: i for i, label in enumerate(classes)}
    return filled.map(lookup).to_numpy(dtype=int), classes


def safe_float(value: Any) -> float | None:
    """安全的浮点转换，非有限值返回 None。"""
    try:
        f = float(value)
        return f if np.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def jsonable(value: Any) -> Any:
    """转 JSON 原生类型（算法模块通用别名）。"""
    return to_native(value)
