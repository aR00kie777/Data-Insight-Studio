"""DBSCAN 密度聚类。

来源：原 PycharmProjects/Clusting 项目（DBSCAN.py 的 get_cluster）。
核心算法保持一致：ε 邻域找出核心对象，用 BFS 扩张形成密度相连簇。

修复的问题：
  - 原代码 ``C_cur = {o}; C_cur.discard(o)`` 把种子核心点自己从簇里删掉，
    导致簇丢失起始样本；本实现正确初始化。
  - 原核心对象判定 ``if len(Ne) >= MinPts`` 放在邻域 for 循环内部，
    语义依赖循环次数；本实现在邻域统计完成后统一判定（含自身，符合标准定义）。
  - 原实现把噪声点排除在返回之外；本实现显式标记噪声（-1）。
  - 移除原项目未使用的 random 随机性，结果可复现。
补齐可视化：聚类散点图（噪声灰色）、簇大小分布、噪声占比指标。
"""

from __future__ import annotations

from collections import deque

import numpy as np
import pandas as pd

from app.algorithms._common import numeric_matrix, select_columns
from app.schemas import AnalysisResult, ColumnSpec, ColumnType, Figure, TableData
from app.utils.errors import ValidationError
from app.utils.serialization import to_native


def dbscan(X: np.ndarray, eps: float, min_samples: int) -> dict[str, object]:
    """执行 DBSCAN 密度聚类。

    Args:
        X: 数值矩阵 (n_samples, n_features)。
        eps: 邻域半径。
        min_samples: 核心对象所需的最小邻域样本数（含自身）。

    Returns:
        含 labels（噪声为 -1）、n_clusters、n_noise 的字典。
    """
    n = X.shape[0]
    labels = np.full(n, -1, dtype=int)  # -1 表示未分类/噪声

    # 预计算成对距离（样本量适中时直接向量化，简洁可靠）
    diff = X[:, None, :] - X[None, :, :]
    dist = np.sqrt(np.sum(diff ** 2, axis=2))
    neighbors = [np.where(dist[i] <= eps)[0].tolist() for i in range(n)]

    core = [len(neighbors[i]) >= min_samples for i in range(n)]
    cluster_id = -1
    visited = np.zeros(n, dtype=bool)

    for i in range(n):
        if visited[i] or not core[i]:
            continue
        cluster_id += 1
        labels[i] = cluster_id
        queue = deque([i])
        visited[i] = True
        while queue:
            j = queue.popleft()
            for nb in neighbors[j]:
                if labels[nb] == -1:  # 尚未归入任何簇
                    labels[nb] = cluster_id
                if not visited[nb] and core[nb]:
                    visited[nb] = True
                    queue.append(nb)

    return {
        "labels": labels,
        "n_clusters": cluster_id + 1,
        "n_noise": int((labels == -1).sum()),
    }


def analyze(
    df: pd.DataFrame,
    columns: list[ColumnSpec],
    params: dict,
) -> AnalysisResult:
    """网站入口：执行 DBSCAN 聚类并生成可视化。

    Args:
        df: 原始数据表。
        columns: 字段配置。
        params: 支持 eps、min_samples、standardize、missing。

    Returns:
        含散点图 / 簇大小 / 指标卡的分析结果。
    """
    numeric_names = select_columns(
        df, columns, {ColumnType.NUMERIC}, min_count=2, purpose="DBSCAN 聚类"
    )
    X, kept = numeric_matrix(
        df,
        numeric_names,
        missing=params.get("missing", "mean"),
        standardize=params.get("standardize", "zscore"),
    )

    eps = float(params.get("eps", 0.5))
    min_samples = max(1, int(params.get("min_samples", 5)))
    if eps <= 0:
        raise ValidationError("邻域半径 eps 必须大于 0。")

    try:
        res = dbscan(X, eps, min_samples)
    except Exception as exc:  # noqa: BLE001
        raise ValidationError(f"DBSCAN 计算失败：{exc}") from exc

    labels: np.ndarray = res["labels"]  # type: ignore[assignment]
    n_clusters: int = res["n_clusters"]  # type: ignore[assignment]
    n_noise: int = res["n_noise"]  # type: ignore[assignment]
    n = X.shape[0]

    figures: list[Figure] = []

    # 散点图：簇着色 + 噪声灰色
    palette = ["#2563EB", "#DC2626", "#16A34A", "#F59E0B", "#8B5CF6", "#0891B2", "#EC4899", "#64748B"]
    series: list[dict] = []
    for c in range(n_clusters):
        mask = labels == c
        series.append({
            "name": f"簇 {c + 1}",
            "x": to_native(X[mask, 0]),
            "y": to_native(X[mask, 1]),
            "color": palette[c % len(palette)],
        })
    noise_mask = labels == -1
    if noise_mask.any():
        series.append({
            "name": f"噪声 ({int(noise_mask.sum())})",
            "x": to_native(X[noise_mask, 0]),
            "y": to_native(X[noise_mask, 1]),
            "color": "#94A3B8",
            "symbol": "diamond",
        })
    figures.append(Figure(
        id="cluster_scatter",
        type="scatter",
        title="DBSCAN 聚类结果",
        description=f"灰菱形为噪声点。ε={eps}, MinPts={min_samples}。",
        data={"xLabel": numeric_names[0], "yLabel": numeric_names[1], "series": series},
    ))

    # 簇大小分布
    sizes = [int((labels == c).sum()) for c in range(n_clusters)]
    figures.append(Figure(
        id="cluster_sizes",
        type="bar",
        title="各簇样本数量",
        description="不包含噪声点的各簇规模。",
        data={
            "categories": [f"簇 {c + 1}" for c in range(n_clusters)] or ["无"],
            "series": [{"name": "样本数", "data": sizes or [0]}],
        },
    ))

    # 关键指标卡
    figures.append(Figure(
        id="metrics",
        type="metric",
        title="聚类概览",
        description="簇数量、噪声占比等核心指标。",
        data={"items": [
            {"label": "簇数量", "value": n_clusters, "hint": "密度相连的簇"},
            {"label": "噪声点", "value": n_noise, "hint": "未归入任何簇"},
            {"label": "噪声占比", "value": f"{n_noise / n * 100:.1f}%" if n else "0%", "hint": "噪声 / 总样本"},
            {"label": "总样本", "value": n, "hint": "参与聚类的样本数"},
        ]},
    ))

    tables = [TableData(
        id="cluster_summary",
        title="簇统计",
        columns=["簇", "样本数", "占比"],
        rows=[
            [f"簇 {c + 1}", sizes[c], f"{sizes[c] / n * 100:.1f}%"]
            for c in range(n_clusters)
        ] + ([["噪声", n_noise, f"{n_noise / n * 100:.1f}%"]] if n_noise else []),
    )]

    summary = {
        "n_clusters": n_clusters,
        "n_noise": n_noise,
        "noise_ratio": to_native(n_noise / n) if n else 0.0,
        "n_samples": n,
        "eps": eps,
        "min_samples": min_samples,
        "cluster_sizes": sizes,
    }

    warnings: list[str] = []
    if n_clusters == 0:
        warnings.append("未发现任何簇，所有样本均被判为噪声，请增大 eps 或减小 MinPts。")
    elif n_noise / n > 0.4:
        warnings.append("噪声比例超过 40%，建议增大 eps 或减小 MinPts。")

    return AnalysisResult(summary=summary, figures=figures, tables=tables, warnings=warnings)
