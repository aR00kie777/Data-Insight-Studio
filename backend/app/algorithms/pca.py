"""PCA 主成分分析。

来源：原 PycharmProjects/PCA 项目（PCA.py 的 get_pca）。
核心算法保持一致：中心化 → 协方差矩阵 → 特征值分解 → 降序排序 →
取前 k 个主成分 → 主成分得分 → 解释方差比与累计方差比。

修复点：
  - 原 ``idx = np.argsort(eigvals[::-1])`` 写法依赖两次反转，语义隐晦且易错；
    改为更严谨的 ``np.argsort(eigvals)[::-1]``（明确降序）。
  - 原 main.py 中 load_breast_cancer / load_iris 等测试用内置数据集已剔除；
    本模块只接受调用方传入的数据。
补齐可视化：碎石图、得分散点图、载荷热力图、方差贡献表、双标图。
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.algorithms._common import encode_labels, numeric_matrix, select_columns
from app.schemas import AnalysisResult, ColumnSpec, ColumnType, Figure, TableData
from app.utils.errors import ComputationError
from app.utils.serialization import to_native


def get_pca(X: np.ndarray, n_components: int) -> dict[str, np.ndarray]:
    """对数值矩阵执行主成分分析（核心算法，与原项目一致）。

    Args:
        X: 形状为 (n_samples, n_features) 的数值矩阵。
        n_components: 保留的主成分数量。

    Returns:
        含 mean / cov / eigenvalues / eigenvectors / components / scores /
        explained_variance_ratio / cumulative_ratio 等键的字典。

    Raises:
        ComputationError: 矩阵为空或主成分数超出特征维度。
    """
    X = np.asarray(X, dtype=float)
    if X.ndim != 2 or X.shape[0] < 2 or X.shape[1] < 1:
        raise ComputationError("PCA 需要至少 2 行、1 列的数值矩阵。")

    n_components = max(1, min(int(n_components), X.shape[1]))

    # 1. 中心化
    mean = np.mean(X, axis=0)
    X_centered = X - mean

    # 2. 协方差矩阵（除以 n，与原项目一致）
    n = X_centered.shape[0]
    C = (X_centered.T @ X_centered) / n

    # 3. 特征值分解（对称矩阵用 eigh，返回升序）
    eigvals, eigvecs = np.linalg.eigh(C)

    # 4. 降序排序（修复原写法：先升序索引再反转，语义清晰且稳定）
    idx = np.argsort(eigvals)[::-1]
    eigvals = eigvals[idx]
    eigvecs = eigvecs[:, idx]

    # 5. 取前 k 个主成分
    W = eigvecs[:, :n_components]
    lambdas = eigvals[:n_components]

    # 6. 主成分得分
    Z = X_centered @ W

    # 7. 解释方差
    total = np.sum(eigvals)
    explain_van_ratio = eigvals / total if total > 0 else np.zeros_like(eigvals)
    cum_ratio = np.cumsum(explain_van_ratio)

    return {
        "mean": mean,
        "cov": C,
        "eigenvalues": eigvals,
        "eigenvectors": eigvecs,
        "components": W,
        "scores": Z,
        "explained_variance": lambdas,
        "explained_variance_ratio": explain_van_ratio,
        "cumulative_ratio": cum_ratio,
    }


def analyze(
    df: pd.DataFrame,
    columns: list[ColumnSpec],
    params: dict,
) -> AnalysisResult:
    """网站入口：执行 PCA 并生成统一可视化结果。

    Args:
        df: 原始数据表。
        columns: 字段配置。
        params: 支持 standardize(zscore/none)、n_components、show_loadings、
            show_biplot、missing、color_by。

    Returns:
        含碎石图 / 得分图 / 载荷图（可选）/ 双标图（可选）/ 方差表的分析结果。
    """
    standardize = params.get("standardize", "zscore")
    missing = params.get("missing", "mean")
    show_loadings = bool(params.get("show_loadings", True))
    show_biplot = bool(params.get("show_biplot", False))

    numeric_names = select_columns(
        df, columns, {ColumnType.NUMERIC}, min_count=2, purpose="PCA"
    )
    X, kept = numeric_matrix(df, numeric_names, missing=missing, standardize=standardize)

    n_components = int(params.get("n_components", 2))
    n_components = max(1, min(n_components, X.shape[1]))

    res = get_pca(X, n_components)
    scores = res["scores"]
    ratio = res["explained_variance_ratio"]
    cum = res["cumulative_ratio"]

    figures: list[Figure] = []

    # --- 碎石图 + 累计方差（折线图，全宽） ---
    pc_indices = list(range(1, len(ratio) + 1))
    figures.append(Figure(
        id="scree",
        type="line",
        title="碎石图与累计解释方差",
        description="每个主成分解释的方差比例及累计曲线，用于判断保留多少个主成分。",
        span=2,
        data={
            "x": pc_indices,
            "xLabel": "主成分",
            "yLabel": "解释方差比",
            "series": [
                {"name": "单个解释方差比", "y": to_native(ratio), "color": "#2563EB"},
                {"name": "累计解释方差比", "y": to_native(cum), "color": "#16A34A"},
            ],
        },
    ))

    # --- 得分图（散点图，按类别着色） ---
    if scores.shape[1] >= 2:
        x_label = f"PC1 ({ratio[0] * 100:.1f}%)"
        y_label = f"PC2 ({ratio[1] * 100:.1f}%)"
    else:
        x_label = f"PC1 ({ratio[0] * 100:.1f}%)"
        y_label = "PC2 (0.0%)"

    color_by = params.get("color_by")
    series: list[dict] = []
    if color_by and color_by in df.columns and color_by != "__none__":
        labels, classes = encode_labels(df.loc[kept, color_by])
        palette = ["#2563EB", "#DC2626", "#16A34A", "#F59E0B", "#8B5CF6", "#0891B2"]
        for ci, cls in enumerate(classes):
            mask = labels == ci
            series.append({
                "name": cls,
                "x": to_native(scores[mask, 0]),
                "y": to_native(scores[mask, 1]) if scores.shape[1] >= 2 else [],
                "color": palette[ci % len(palette)],
            })
    else:
        series.append({
            "name": "样本",
            "x": to_native(scores[:, 0]),
            "y": to_native(scores[:, 1]) if scores.shape[1] >= 2 else [],
            "color": "#2563EB",
        })

    figures.append(Figure(
        id="scores",
        type="scatter",
        title="主成分得分图",
        description="样本在前两个主成分上的投影，可按类别列着色观察聚类趋势。",
        data={"xLabel": x_label, "yLabel": y_label, "series": series},
    ))

    # --- 载荷热力图（可选） ---
    if show_loadings:
        loadings = res["components"]  # (n_features, n_components)
        values = [
            [int(j), int(i), float(loadings[i, j])]
            for i in range(loadings.shape[0])
            for j in range(loadings.shape[1])
        ]
        figures.append(Figure(
            id="loadings",
            type="heatmap",
            title="特征载荷热力图",
            description="各原始特征在主成分上的载荷，绝对值越大贡献越高。",
            span=2,
            data={
                "xLabels": [f"PC{j + 1}" for j in range(loadings.shape[1])],
                "yLabels": numeric_names,
                "values": to_native(values),
                "min": -1.0,
                "max": 1.0,
            },
        ))

    # --- 双标图（可选）：得分点 + 特征载荷向量 ---
    if show_biplot and scores.shape[1] >= 2:
        arrows = []
        for i, name in enumerate(numeric_names):
            arrows.append({
                "name": name,
                "x": float(res["components"][i, 0]),
                "y": float(res["components"][i, 1]),
            })
        figures.append(Figure(
            id="biplot",
            type="scatter",
            title="双标图（Biplot）",
            description="样本得分与特征载荷向量的联合展示（载荷经缩放以便观察）。",
            data={
                "xLabel": x_label,
                "yLabel": y_label,
                "series": [{
                    "name": "样本",
                    "x": to_native(scores[:, 0]),
                    "y": to_native(scores[:, 1]),
                    "color": "#94A3B8",
                }],
                "arrows": to_native(arrows),
            },
        ))

    # --- 方差贡献表 ---
    rows = []
    for i, (ev, vr, cr) in enumerate(
        zip(res["eigenvalues"], ratio, cum), start=1
    ):
        rows.append([i, to_native(ev), to_native(vr), to_native(cr)])

    tables = [TableData(
        id="variance",
        title="解释方差表",
        columns=["主成分", "特征值", "方差贡献比", "累计贡献比"],
        rows=rows,
    )]

    summary = {
        "n_components": n_components,
        "n_features": X.shape[1],
        "n_samples": X.shape[0],
        "total_variance_explained": to_native(float(cum[n_components - 1])),
        "explained_variance_ratio": to_native(ratio[:n_components]),
    }

    warnings: list[str] = []
    if cum[n_components - 1] < 0.7:
        warnings.append(f"前 {n_components} 个主成分仅解释 {cum[n_components - 1]:.1%} 的方差，可能需要增加主成分数。")

    return AnalysisResult(summary=summary, figures=figures, tables=tables, warnings=warnings)
