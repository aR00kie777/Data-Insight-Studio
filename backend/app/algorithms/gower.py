"""Gower 混合类型距离 / 相似性分析。

来源：原 Similarity and Dissimilarity 项目（Gower.py 的 get_distnce_matrix）。
核心算法保持一致：数值型用极差归一化的绝对差，类别型用相等/不等（0/1），
缺失值成对跳过，最终对所有属性取平均得到 Gower 距离。

修复的问题：
  - 原实现 ``(ci != cj).astype(float)`` 对标量 numpy 布尔值调用 .astype 会
    报错；改为显式 float() 转换。
  - 原实现要求传入属性类型列表 L，字符串 "Integer"/"Categorical" 与前端
    类型体系不一致；本实现统一用 ColumnType（numeric/categorical/datetime），
    datetime 按数值处理（转时间戳）。
  - 移除空数据处理隐患，增加全缺失列保护。
补齐可视化：距离热力图、相似性热力图、最近邻条形图、最近邻表。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.algorithms._common import select_columns
from app.schemas import AnalysisResult, ColumnSpec, ColumnType, Figure, TableData
from app.utils.errors import ValidationError
from app.utils.serialization import to_native


def get_distance_matrix(
    data: pd.DataFrame,
    types: dict[str, ColumnType],
) -> np.ndarray:
    """计算 Gower 距离矩阵（核心算法，与原项目一致）。

    Args:
        data: 仅含参与计算列的数据表。
        types: 列名 -> ColumnType 的映射。

    Returns:
        形状 (n, n) 的对称距离矩阵，取值 [0, 1]。

    Raises:
        ValidationError: 无可用属性列。
    """
    n = len(data)
    D = np.zeros((n, n), dtype=float)

    numeric_cols: list[str] = []
    categorical_cols: list[str] = []
    for col in data.columns:
        t = types.get(col, ColumnType.CATEGORICAL)
        if t == ColumnType.NUMERIC:
            numeric_cols.append(col)
        elif t == ColumnType.CATEGORICAL:
            categorical_cols.append(col)
        elif t == ColumnType.DATETIME:
            numeric_cols.append(col)

    if not numeric_cols and not categorical_cols:
        raise ValidationError("Gower 分析需要至少 1 个数值或类别列。")

    num = data[numeric_cols].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float) if numeric_cols else np.empty((n, 0))
    cat = data[categorical_cols].astype(object).to_numpy() if categorical_cols else np.empty((n, 0), dtype=object)

    # 数值属性极差（全缺失列极差为 0，做保护；避免 all-NaN slice 警告）
    if numeric_cols:
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            ranges = np.nanmax(num, axis=0) - np.nanmin(num, axis=0)
    else:
        ranges = np.array([])
    ranges = np.where(np.isfinite(ranges) & (ranges > 0), ranges, 1.0)

    for i in range(n - 1):
        for j in range(i + 1, n):
            parts: list[float] = []

            if numeric_cols:
                num_diff = np.abs(num[i] - num[j]) / ranges  # 数值型归一化差
                parts.extend([float(v) for v in num_diff if np.isfinite(v)])

            if categorical_cols:
                for k in range(len(categorical_cols)):
                    a, b = cat[i, k], cat[j, k]
                    if pd.isna(a) or pd.isna(b):
                        continue  # 缺失值成对跳过
                    parts.append(0.0 if a == b else 1.0)

            d = float(np.mean(parts)) if parts else 0.0
            D[i, j] = d
            D[j, i] = d

    return D


def analyze(
    df: pd.DataFrame,
    columns: list[ColumnSpec],
    params: dict,
) -> AnalysisResult:
    """网站入口：计算 Gower 距离矩阵与最近邻并生成可视化。

    Args:
        df: 原始数据表。
        columns: 字段配置。
        params: 支持 top_k、show_similarity、id_column、missing。

    Returns:
        含距离热力图 / 相似性热力图 / 最近邻表的分析结果。
    """
    usable = select_columns(
        df, columns,
        {ColumnType.NUMERIC, ColumnType.CATEGORICAL, ColumnType.DATETIME},
        min_count=1, purpose="Gower 相似性分析",
    )
    types = {c.name: c.type for c in columns}
    work = df[usable].copy()

    if params.get("missing", "pairwise") == "impute":
        for col in usable:
            if types.get(col) == ColumnType.NUMERIC:
                work[col] = pd.to_numeric(work[col], errors="coerce").fillna(
                    pd.to_numeric(work[col], errors="coerce").mean()
                )

    if len(work) < 2:
        raise ValidationError("Gower 分析至少需要 2 行样本。")

    # 限制样本量，避免 O(n²) 矩阵过大
    max_samples = 200
    truncated = len(work) > max_samples
    if truncated:
        work = work.head(max_samples)

    try:
        D = get_distance_matrix(work, types)
    except ValidationError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ValidationError(f"Gower 距离计算失败：{exc}") from exc

    n = D.shape[0]
    show_similarity = bool(params.get("show_similarity", True))
    top_k = max(1, min(int(params.get("top_k", 5)), n - 1))

    # 标签
    id_col = params.get("id_column")
    if id_col and id_col in df.columns:
        labels = df.loc[work.index, id_col].astype(str).tolist()
    else:
        labels = [f"#{i + 1}" for i in range(n)]

    figures: list[Figure] = []

    # 距离热力图
    dist_values = [
        [int(j), int(i), float(D[i, j])]
        for i in range(n) for j in range(n)
    ]
    figures.append(Figure(
        id="distance_heatmap",
        type="heatmap",
        title="Gower 距离矩阵",
        description="值越接近 0 表示样本越相似，越接近 1 表示差异越大。",
        span=2,
        data={
            "xLabels": labels, "yLabels": labels,
            "values": to_native(dist_values), "min": 0.0, "max": 1.0,
        },
    ))

    # 相似性热力图（1 - 距离）
    if show_similarity:
        sim_values = [
            [int(j), int(i), float(1.0 - D[i, j])]
            for i in range(n) for j in range(n)
        ]
        figures.append(Figure(
            id="similarity_heatmap",
            type="heatmap",
            title="Gower 相似性矩阵",
            description="相似性 = 1 - 距离，值越接近 1 表示样本越相似。",
            span=2,
            data={
                "xLabels": labels, "yLabels": labels,
                "values": to_native(sim_values), "min": 0.0, "max": 1.0,
            },
        ))

    # 每个样本的最近邻（条形图）
    nearest_idx = []
    nearest_dist = []
    for i in range(n):
        order = np.argsort(D[i])
        candidates = [j for j in order if j != i][:top_k]
        nearest_idx.append(int(candidates[0]) if candidates else i)
        nearest_dist.append(float(D[i, candidates[0]]) if candidates else 0.0)
    figures.append(Figure(
        id="nearest_neighbors",
        type="bar",
        title=f"每个样本的最近邻距离（Top {top_k} 中的最近）",
        description="柱越低表示最近邻越相似。",
        span=2,
        data={
            "categories": labels,
            "xLabel": "样本", "yLabel": "最近邻距离",
            "series": [{"name": "最近邻距离", "data": to_native(nearest_dist)}],
        },
    ))

    # 最近邻明细表（每个样本列出前 top_k 个）
    rows: list[list] = []
    for i in range(n):
        order = np.argsort(D[i])
        candidates = [j for j in order if j != i][:top_k]
        neighbors = ", ".join(f"{labels[j]} ({D[i, j]:.3f})" for j in candidates)
        rows.append([labels[i], neighbors])
    tables = [TableData(
        id="nearest_table",
        title="最近邻列表",
        columns=["样本", f"最近 {top_k} 个样本（距离）"],
        rows=rows,
    )]

    off_diag = D[~np.eye(n, dtype=bool)]
    summary = {
        "n_samples": n,
        "n_attributes": len(usable),
        "mean_distance": to_native(float(off_diag.mean())) if off_diag.size else 0.0,
        "min_distance": to_native(float(off_diag.min())) if off_diag.size else 0.0,
        "max_distance": to_native(float(off_diag.max())) if off_diag.size else 0.0,
        "top_k": top_k,
    }

    warnings: list[str] = []
    if truncated:
        warnings.append(f"样本数超过 {max_samples}，已截取前 {max_samples} 行计算距离矩阵以保证性能。")

    return AnalysisResult(summary=summary, figures=figures, tables=tables, warnings=warnings)
