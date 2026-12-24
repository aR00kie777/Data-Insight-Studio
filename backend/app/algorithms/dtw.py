"""DTW 动态时间规整。

来源：原 PycharmProjects/DTW 项目（dtw.py 的 estimate_twf）。
核心算法保持一致：动态规划构建累积距离矩阵 D，回溯得到最优对齐路径。

修复的问题：
  - 原 path 用字典且以 (A[i], B[j]) 数值对为 key，当序列含重复值时
    相同 key 会相互覆盖，导致路径点丢失；改用坐标索引序列 (i, j) 记录，
    完整保留路径。
  - 移除原 main.py 中的硬编码测试序列调用。
补齐可视化：两条序列对比、累积代价热力图、对齐路径图、路径明细表。
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from app.algorithms._common import numeric_matrix, select_columns
from app.schemas import AnalysisResult, ColumnSpec, ColumnType, Figure, TableData
from app.utils.errors import ComputationError, ValidationError
from app.utils.serialization import to_native


def dis_abs(x: float, y: float) -> float:
    """两点间的绝对距离（与原项目 dis_abs 一致）。"""
    return abs(float(x) - float(y))


def estimate_twf(A: list[float] | np.ndarray, B: list[float] | np.ndarray) -> dict[str, Any]:
    """计算两条时间序列的 DTW 累积距离矩阵与最优路径。

    Args:
        A: 时间序列 A。
        B: 时间序列 B。

    Returns:
        含 cost_matrix（累积距离矩阵）、distance（最优路径总距离）、
        path（坐标索引对列表）、pairs（对应取值对列表）的字典。

    Raises:
        ComputationError: 序列为空。
    """
    A = np.asarray(A, dtype=float).ravel()
    B = np.asarray(B, dtype=float).ravel()
    n_A, n_B = len(A), len(B)
    if n_A == 0 or n_B == 0:
        raise ComputationError("DTW 需要两条非空时间序列。")

    D = np.zeros((n_A, n_B), dtype=float)
    D[0, 0] = dis_abs(A[0], B[0])

    for j in range(1, n_B):
        D[0, j] = dis_abs(A[0], B[j]) + D[0, j - 1]
    for i in range(1, n_A):
        D[i, 0] = dis_abs(A[i], B[0]) + D[i - 1, 0]
    for i in range(1, n_A):
        for j in range(1, n_B):
            D[i, j] = dis_abs(A[i], B[j]) + min(
                D[i - 1, j], D[i, j - 1], D[i - 1, j - 1]
            )

    # 回溯最优路径（用坐标而非数值对，避免重复值覆盖）
    path: list[tuple[int, int]] = [(n_A - 1, n_B - 1)]
    i, j = n_A - 1, n_B - 1
    while i > 0 or j > 0:
        if i == 0:
            j -= 1
        elif j == 0:
            i -= 1
        else:
            candidates = [D[i - 1, j], D[i, j - 1], D[i - 1, j - 1]]
            step = int(np.argmin(candidates))
            if step == 0:
                i -= 1
            elif step == 1:
                j -= 1
            else:
                i, j = i - 1, j - 1
        path.append((i, j))

    path = path[::-1]  # 从起点到终点
    pairs = [(float(A[i]), float(B[j])) for i, j in path]

    return {
        "cost_matrix": D,
        "distance": float(D[n_A - 1, n_B - 1]),
        "path": path,
        "pairs": pairs,
    }


def analyze(
    df: pd.DataFrame,
    columns: list[ColumnSpec],
    params: dict,
) -> AnalysisResult:
    """网站入口：对两列数值序列执行 DTW 对齐并生成可视化。

    Args:
        df: 原始数据表。
        columns: 字段配置。
        params: 需包含 series_a / series_b（两列数值列名）。

    Returns:
        含序列对比 / 累积代价热力图 / 对齐路径 / 路径表的分析结果。
    """
    a_col = params.get("series_a")
    b_col = params.get("series_b")
    if not a_col or not b_col or a_col not in df.columns or b_col not in df.columns:
        raise ValidationError("请选择两条有效的数值列作为时间序列（series_a / series_b）。")
    if a_col == b_col:
        raise ValidationError("两条时间序列不能是同一列。")

    numeric_names = select_columns(
        df, columns, {ColumnType.NUMERIC}, min_count=2, purpose="DTW"
    )
    if a_col not in numeric_names or b_col not in numeric_names:
        raise ValidationError("所选序列列必须是数值类型，请在数据预览中修正列类型。")

    # 按原始顺序取序列，丢弃缺失值
    pair = df[[a_col, b_col]].apply(pd.to_numeric, errors="coerce").dropna()
    if len(pair) < 2:
        raise ValidationError("有效序列长度不足，至少需要 2 个非缺失数据点。")

    A = pair[a_col].to_numpy(dtype=float)
    B = pair[b_col].to_numpy(dtype=float)

    try:
        res = estimate_twf(A, B)
    except ComputationError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ComputationError(f"DTW 计算失败：{exc}") from exc

    D: np.ndarray = res["cost_matrix"]
    path: list[tuple[int, int]] = res["path"]
    distance: float = res["distance"]

    figures: list[Figure] = []

    # 两条序列对比（折线图，全宽）
    figures.append(Figure(
        id="series",
        type="line",
        title="原始时间序列对比",
        description="两条待对齐序列的取值随数据点序号的变化。",
        span=2,
        data={
            "x": list(range(1, len(A) + 1)),
            "xLabel": "数据点序号",
            "yLabel": "取值",
            "series": [
                {"name": a_col, "y": to_native(A), "color": "#2563EB"},
                {"name": b_col, "y": to_native(B), "color": "#DC2626"},
            ],
        },
    ))

    # 累积代价矩阵热力图（全宽）
    n_A, n_B = D.shape
    values = [
        [int(j), int(i), float(D[i, j])]
        for i in range(n_A) for j in range(n_B)
    ]
    figures.append(Figure(
        id="cost_matrix",
        type="heatmap",
        title="累积代价矩阵",
        description="颜色越深表示累积代价越高；右下角为最终 DTW 距离。",
        span=2,
        data={
            "xLabels": [f"{b_col}#{j + 1}" for j in range(n_B)],
            "yLabels": [f"{a_col}#{i + 1}" for i in range(n_A)],
            "values": to_native(values),
            "min": 0.0,
            "max": to_native(float(D.max())),
        },
    ))

    # 对齐路径（散点图：路径在代价矩阵上的投影）
    figures.append(Figure(
        id="warping_path",
        type="scatter",
        title="最优对齐路径（Warping Path）",
        description="横轴为序列 B 序号，纵轴为序列 A 序号，连线为最优时间对齐关系。",
        data={
            "xLabel": f"{b_col} 序号",
            "yLabel": f"{a_col} 序号",
            "series": [{
                "name": "对齐路径",
                "x": to_native([j for _, j in path]),
                "y": to_native([i for i, _ in path]),
                "color": "#2563EB",
                "connect": True,
            }],
        },
    ))

    # 对齐后取值的对应散点
    figures.append(Figure(
        id="pair_scatter",
        type="scatter",
        title="对齐点取值对应",
        description="每个对齐点上序列 A 与序列 B 的取值，越接近对角线越相似。",
        data={
            "xLabel": f"{b_col} 取值",
            "yLabel": f"{a_col} 取值",
            "series": [{
                "name": "对齐点",
                "x": to_native([p[1] for p in res["pairs"]]),
                "y": to_native([p[0] for p in res["pairs"]]),
                "color": "#16A34A",
            }],
        },
    ))

    # 路径明细表（最多展示 200 行）
    preview = path[:200]
    rows = [
        [k + 1, i + 1, j + 1, to_native(float(A[i])), to_native(float(B[j]))]
        for k, (i, j) in enumerate(preview)
    ]
    tables = [TableData(
        id="dtw_path",
        title="对齐路径明细",
        columns=["步序", f"{a_col} 序号", f"{b_col} 序号", f"{a_col} 值", f"{b_col} 值"],
        rows=rows,
    )]

    summary = {
        "dtw_distance": distance,
        "normalized_distance": to_native(distance / len(path)),
        "len_a": len(A),
        "len_b": len(B),
        "path_length": len(path),
    }

    return AnalysisResult(summary=summary, figures=figures, tables=tables, warnings=[])
