"""AGNES 层次聚类（自底向上，单链接）。

来源：原 PycharmProjects/Clusting 项目（AGNES.py 的 get_cluster）。
核心算法保持一致：初始每样本一簇，反复合并距离最近的两簇（单链接 d_min），
直到簇数降为 k。

修复的问题：
  - 原实现用 sys.maxsize 作哨兵、并原地挪动 C 列表下标管理簇，逻辑脆弱且
    i_idx > j_idx 时的行删除易错；改为基于簇 id 的显式管理，稳定可靠。
  - 移除原 main.py 中 load_wine 测试数据。
补齐可视化：树状图（dendrogram）、聚类散点图（取前两特征）、簇大小分布。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.algorithms._common import numeric_matrix, select_columns
from app.schemas import AnalysisResult, ColumnSpec, ColumnType, Figure, TableData
from app.utils.errors import ComputationError
from app.utils.serialization import to_native


@dataclass
class _Cluster:
    """内部簇对象。"""

    cid: int
    members: list[int] = field(default_factory=list)
    active: bool = True


def _d_min(X: np.ndarray, c1: list[int], c2: list[int]) -> float:
    """单链接距离：两簇间最近样本对的欧氏距离。"""
    best = math.inf
    for i in c1:
        for j in c2:
            diff = X[i] - X[j]
            d = float(np.sqrt(np.dot(diff, diff)))
            if d < best:
                best = d
    return best


def agnes(X: np.ndarray, k: int, linkage: str = "single") -> dict[str, object]:
    """执行 AGNES 层次聚类。

    Args:
        X: 数值矩阵 (n_samples, n_features)。
        k: 目标簇数。
        linkage: "single"（单链接，与原项目一致）或 "complete"（全链接）。

    Returns:
        含 labels（每样本簇标签）、merge_history（合并记录）、
        n_merges 的字典。

    Raises:
        ComputationError: 参数非法。
    """
    X = np.asarray(X, dtype=float)
    n = X.shape[0]
    if n < 2:
        raise ComputationError("AGNES 需要至少 2 个样本。")
    k = max(1, min(int(k), n))

    clusters = [_Cluster(cid=i, members=[i]) for i in range(n)]
    active_ids = list(range(n))
    merge_history: list[dict[str, object]] = []
    next_cid = n

    def cluster_by_id(cid: int) -> _Cluster:
        return clusters[cid]

    while len(active_ids) > k:
        best_dist = math.inf
        best_i = best_j = -1
        for a in range(len(active_ids)):
            for b in range(a + 1, len(active_ids)):
                ci = cluster_by_id(active_ids[a])
                cj = cluster_by_id(active_ids[b])
                d = _d_min(X, ci.members, cj.members) if linkage == "single" else _max_d(X, ci.members, cj.members)
                if d < best_dist:
                    best_dist, best_i, best_j = d, a, b

        ci = cluster_by_id(active_ids[best_i])
        cj = cluster_by_id(active_ids[best_j])
        merged = _Cluster(
            cid=next_cid,
            members=ci.members + cj.members,
            active=True,
        )
        clusters.append(merged)
        merge_history.append({
            "left": ci.cid,
            "right": cj.cid,
            "distance": best_dist,
            "size": len(merged.members),
        })
        ci.active = cj.active = False
        active_ids = [
            cid for cid in active_ids if cid not in (ci.cid, cj.cid)
        ] + [next_cid]
        next_cid += 1

    # 生成标签：按最终 active 簇排序编号
    labels = np.zeros(n, dtype=int)
    final_clusters = [cluster_by_id(cid) for cid in active_ids]
    for label, cl in enumerate(final_clusters):
        for idx in cl.members:
            labels[idx] = label

    return {
        "labels": labels,
        "merge_history": merge_history,
        "n_merges": len(merge_history),
    }


def _max_d(X: np.ndarray, c1: list[int], c2: list[int]) -> float:
    """全链接距离：两簇间最远样本对的欧氏距离。"""
    worst = 0.0
    for i in c1:
        for j in c2:
            diff = X[i] - X[j]
            d = float(np.sqrt(np.dot(diff, diff)))
            if d > worst:
                worst = d
    return worst


def analyze(
    df: pd.DataFrame,
    columns: list[ColumnSpec],
    params: dict,
) -> AnalysisResult:
    """网站入口：执行 AGNES 聚类并生成可视化。

    Args:
        df: 原始数据表。
        columns: 字段配置。
        params: 支持 k（簇数 2-10）、linkage（single/complete）、
            standardize、missing。

    Returns:
        含树状图 / 散点图 / 簇大小图的分析结果。
    """
    numeric_names = select_columns(
        df, columns, {ColumnType.NUMERIC}, min_count=2, purpose="AGNES 层次聚类"
    )
    X, kept = numeric_matrix(
        df,
        numeric_names,
        missing=params.get("missing", "mean"),
        standardize=params.get("standardize", "zscore"),
    )

    k = int(params.get("k", 3))
    k = max(1, min(k, X.shape[0]))
    linkage = params.get("linkage", "single")
    if linkage not in ("single", "complete"):
        linkage = "single"

    try:
        res = agnes(X, k, linkage=linkage)
    except ComputationError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ComputationError(f"AGNES 聚类失败：{exc}") from exc

    labels: np.ndarray = res["labels"]  # type: ignore[assignment]
    history: list[dict[str, object]] = res["merge_history"]  # type: ignore[assignment]
    n_clusters = int(labels.max()) + 1

    figures: list[Figure] = []

    # 散点图（取前两个数值特征着色）
    palette = ["#2563EB", "#DC2626", "#16A34A", "#F59E0B", "#8B5CF6", "#0891B2", "#EC4899", "#64748B"]
    series = []
    for c in range(n_clusters):
        mask = labels == c
        series.append({
            "name": f"簇 {c + 1}",
            "x": to_native(X[mask, 0]),
            "y": to_native(X[mask, 1]),
            "color": palette[c % len(palette)],
        })
    figures.append(Figure(
        id="cluster_scatter",
        type="scatter",
        title="聚类结果散点图",
        description=f"按前两个特征（{numeric_names[0]} / {numeric_names[1]}）投影，颜色代表簇。",
        data={"xLabel": numeric_names[0], "yLabel": numeric_names[1], "series": series},
    ))

    # 树状图（dendrogram）：以合并距离构造 linkage 数据
    dendro_labels = [f"#{i + 1}" for i in range(X.shape[0])]
    dendro_links = [
        [h["left"], h["right"], to_native(h["distance"]), h["size"]]
        for h in history
    ]
    figures.append(Figure(
        id="dendrogram",
        type="dendrogram",
        title="层次聚类树状图",
        description="纵轴为合并距离，横轴为样本；可根据高度选择合适的切分位置。",
        span=2,
        data={"labels": dendro_labels, "linkages": dendro_links},
    ))

    # 簇大小分布（条形图）
    sizes = [int((labels == c).sum()) for c in range(n_clusters)]
    figures.append(Figure(
        id="cluster_sizes",
        type="bar",
        title="各簇样本数量",
        description="最终 k 个簇的样本规模分布。",
        data={
            "categories": [f"簇 {c + 1}" for c in range(n_clusters)],
            "series": [{"name": "样本数", "data": sizes}],
        },
    ))

    tables = [TableData(
        id="merge_history",
        title="合并过程（最近若干次）",
        columns=["步骤", "合并簇A", "合并簇B", "合并距离", "新簇大小"],
        rows=[
            [i + 1, str(h["left"]), str(h["right"]), to_native(h["distance"]), h["size"]]
            for i, h in enumerate(history[-20:])
        ],
    )]

    last_merge_dist = to_native(history[-1]["distance"]) if history else None
    summary = {
        "n_clusters": n_clusters,
        "n_samples": int(X.shape[0]),
        "n_merges": len(history),
        "linkage": linkage,
        "last_merge_distance": last_merge_dist,
        "cluster_sizes": sizes,
    }

    warnings: list[str] = []
    if any(s == 1 for s in sizes):
        warnings.append("存在仅含 1 个样本的簇，可尝试减小 k 或更换 linkage 方式。")

    return AnalysisResult(summary=summary, figures=figures, tables=tables, warnings=warnings)
