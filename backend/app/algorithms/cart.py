"""CART 分类决策树。

来源：原 PycharmProjects/DecisoinTree 项目（CART.py + Node.py）。
核心算法保持一致：基于 Gini 不纯度增益选择最优切分点，递归构建二叉树。

修复的问题（原代码无法运行）：
  - 原 fit() 调用 self._build / self._gini / self._best_split，但类中定义的
    方法名是 build / gini / best_split（无下划线），调用即 AttributeError；
    本实现统一方法命名，逻辑正确可运行。
  - 原 Node 仅用 __slots__ 声明字段且从未初始化，访问 node.feature 等属性会
    AttributeError；本实现补齐构造函数与默认值。
  - 原 best_split 用 np.bincount(y, minlength=n_classes) 假设标签连续，
    本实现先用 encode_labels 映射任意类别标签，避免索引越界。
  - 移除原 main.py 中的 load_iris 测试代码。
补齐可视化：树结构图、特征重要性条形图、混淆矩阵热力图。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from app.algorithms._common import encode_labels, numeric_matrix, select_columns
from app.schemas import AnalysisResult, ColumnSpec, ColumnType, Figure, TableData
from app.utils.errors import ComputationError, ValidationError
from app.utils.serialization import to_native


@dataclass
class TreeNode:
    """决策树节点（替代原 Node.py 的 __slots__ 空壳类）。"""

    n_samples: int = 0
    value: np.ndarray = field(default_factory=lambda: np.array([]))
    impurity: float = 0.0
    feature: int | None = None
    threshold: float | None = None
    left: "TreeNode | None" = None
    right: "TreeNode | None" = None

    @property
    def is_leaf(self) -> bool:
        """是否为叶节点。"""
        return self.feature is None


class CARTClassifier:
    """CART 分类器（核心算法，与原项目一致，已修复可运行性）。"""

    def __init__(
        self,
        max_depth: int = 10,
        min_samples_split: int = 2,
        min_samples_leaf: int = 1,
        min_impurity_decrease: float = 0.0,
    ) -> None:
        self.cfg = {
            "max_depth": int(max_depth),
            "min_samples_split": int(min_samples_split),
            "min_samples_leaf": int(min_samples_leaf),
            "min_impurity_decrease": float(min_impurity_decrease),
        }
        self.n_classes_: int = 0
        self.n_features_: int = 0
        self.root_: TreeNode | None = None
        self.feature_names_: list[str] = []

    @staticmethod
    def gini(counts: np.ndarray) -> float:
        """计算 Gini 不纯度。"""
        n = counts.sum()
        if n == 0:
            return 0.0
        p = counts / n
        return float(1.0 - np.sum(p ** 2))

    def best_split(
        self, X: np.ndarray, y: np.ndarray, n_classes: int
    ) -> dict[str, Any]:
        """遍历所有特征与候选阈值，寻找 Gini 增益最大的切分点。"""
        n, d = X.shape
        parent_count = np.bincount(y, minlength=n_classes)
        parent_imp = self.gini(parent_count)
        best: dict[str, Any] = {"gain": -1.0, "feature": None, "threshold": None}
        msl = max(1, self.cfg["min_samples_leaf"])

        for j in range(d):
            order = np.argsort(X[:, j], kind="mergesort")
            xs, ys = X[order, j], y[order]
            onehot = np.zeros((n, n_classes))
            onehot[np.arange(n), ys] = 1
            left_counts_cum = np.cumsum(onehot, axis=0)

            for i in range(msl - 1, n - msl):
                if xs[i] == xs[i + 1]:
                    continue
                left = left_counts_cum[i]
                right = parent_count - left
                n_left, n_right = i + 1, n - 1 - i
                gain = (
                    parent_imp
                    - (n_left / n) * self.gini(left)
                    - (n_right / n) * self.gini(right)
                )
                if gain > best["gain"]:
                    best = {
                        "gain": float(gain),
                        "feature": j,
                        "threshold": float((xs[i] + xs[i + 1]) / 2),
                    }
        return best

    def fit(self, X: np.ndarray, y: np.ndarray) -> "CARTClassifier":
        """训练决策树。"""
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=int)
        if X.shape[0] < 2:
            raise ComputationError("决策树训练需要至少 2 行样本。")
        self.n_classes_ = int(y.max()) + 1
        self.n_features_ = X.shape[1]
        self.root_ = self._build(X, y, 0)
        return self

    def _build(self, X: np.ndarray, y: np.ndarray, depth: int) -> TreeNode:
        """递归构建子树。"""
        node = TreeNode()
        node.n_samples = len(y)
        counts = np.bincount(y, minlength=self.n_classes_)
        node.value = counts / counts.sum()
        node.impurity = self.gini(counts)

        if (
            depth >= self.cfg["max_depth"]
            or node.n_samples < self.cfg["min_samples_split"]
            or self.n_classes_ <= 1
        ):
            return node

        split = self.best_split(X, y, self.n_classes_)
        if (
            split["feature"] is None
            or split["gain"] < self.cfg["min_impurity_decrease"]
        ):
            return node

        node.feature = split["feature"]
        node.threshold = split["threshold"]
        mask = X[:, node.feature] <= node.threshold
        node.left = self._build(X[mask], y[mask], depth + 1)
        node.right = self._build(X[~mask], y[~mask], depth + 1)
        return node

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        """预测类别概率。"""
        return np.array([self._proba(self.root_, x) for x in np.asarray(X, float)])

    def predict(self, X: np.ndarray) -> np.ndarray:
        """预测类别编码。"""
        return self.predict_proba(X).argmax(axis=1)

    def _proba(self, node: TreeNode, x: np.ndarray) -> np.ndarray:
        """沿树下行，返回叶节点的类别分布。"""
        while not node.is_leaf:
            assert node.feature is not None and node.threshold is not None
            node = node.left if x[node.feature] <= node.threshold else node.right
            if node is None:
                break
        return node.value if node is not None else np.zeros(self.n_classes_)

    def feature_importances(self) -> np.ndarray:
        """按加权不纯度下降计算特征重要性。"""
        imp = np.zeros(self.n_features_, dtype=float)

        def walk(node: TreeNode | None) -> float:
            if node is None or node.is_leaf:
                return 0.0
            assert node.feature is not None and node.threshold is not None
            gain = (
                node.impurity
                - (node.left.n_samples / node.n_samples) * node.left.impurity
                - (node.right.n_samples / node.n_samples) * node.right.impurity
            )
            imp[node.feature] += node.n_samples * max(gain, 0.0)
            return walk(node.left) + walk(node.right)

        walk(self.root_)
        total = imp.sum()
        return imp / total if total > 0 else imp

    def tree_depth(self) -> int:
        """返回树的最大深度。"""
        def depth(node: TreeNode | None) -> int:
            if node is None or node.is_leaf:
                return 0
            return 1 + max(depth(node.left), depth(node.right))
        return depth(self.root_)

    def to_echarts_tree(self, class_names: list[str]) -> dict[str, Any]:
        """把树导出为 ECharts tree 结构，便于可视化。"""
        def convert(node: TreeNode | None) -> dict[str, Any]:
            if node is None:
                return {}
            pred = class_names[int(np.argmax(node.value))] if node.value.size else "?"
            conf = float(node.value.max()) if node.value.size else 0.0
            if node.is_leaf:
                return {
                    "name": f"{pred}\n(n={node.n_samples}, p={conf:.0%})",
                    "value": node.n_samples,
                    "children": [],
                }
            fname = self.feature_names_[node.feature] if node.feature is not None else "?"
            return {
                "name": f"{fname} ≤ {node.threshold:.3g}\n(n={node.n_samples})",
                "value": node.n_samples,
                "children": [convert(node.left), convert(node.right)],
            }
        return convert(self.root_)


def analyze(
    df: pd.DataFrame,
    columns: list[ColumnSpec],
    params: dict,
) -> AnalysisResult:
    """网站入口：训练 CART 决策树并生成可视化结果。

    Args:
        df: 原始数据表。
        columns: 字段配置。
        params: 需包含 target_column，可选 max_depth / min_samples_split /
            min_samples_leaf / min_impurity_decrease / test_size。

    Returns:
        含树结构图 / 特征重要性图 / 混淆矩阵 / 树信息的分析结果。
    """
    target = params.get("target_column")
    if not target or target not in df.columns:
        raise ValidationError("请选择有效的目标列（target_column）。")

    feature_names = select_columns(
        df,
        [c for c in columns if c.name != target],
        {ColumnType.NUMERIC},
        min_count=1,
        purpose="CART 决策树的特征列",
    )
    X, _ = numeric_matrix(df, feature_names, missing="mean", standardize="none")
    y_raw = df[target]
    y, classes = encode_labels(y_raw)

    if len(classes) < 2:
        raise ValidationError("目标列至少需要 2 个不同类别才能训练分类树。")

    try:
        clf = CARTClassifier(
            max_depth=params.get("max_depth", 5),
            min_samples_split=params.get("min_samples_split", 2),
            min_samples_leaf=params.get("min_samples_leaf", 1),
            min_impurity_decrease=params.get("min_impurity_decrease", 0.0),
        )
        clf.feature_names_ = feature_names
        clf.fit(X, y)
    except ComputationError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ComputationError(f"决策树训练失败：{exc}") from exc

    preds = clf.predict(X)
    importances = clf.feature_importances()

    # 混淆矩阵
    n_cls = len(classes)
    cm = np.zeros((n_cls, n_cls), dtype=int)
    for true, pred in zip(y, preds):
        cm[true, pred] += 1
    accuracy = float(np.trace(cm) / cm.sum()) if cm.sum() else 0.0

    figures: list[Figure] = []

    # 树结构图（全宽）
    figures.append(Figure(
        id="tree",
        type="tree",
        title="决策树结构",
        description="每个内部节点显示切分条件，叶节点显示预测类别与置信度。",
        span=2,
        # 直接返回树根节点，与前端 treeOption / dendrogramOption 的约定一致
        data=to_native(clf.to_echarts_tree(classes)),
    ))

    # 特征重要性（条形图）
    imp_pairs = sorted(
        zip(feature_names, importances), key=lambda p: p[1], reverse=True
    )
    figures.append(Figure(
        id="feature_importance",
        type="bar",
        title="特征重要性",
        description="按加权 Gini 不纯度下降衡量各特征对分类的贡献。",
        data={
            "categories": [p[0] for p in imp_pairs],
            "xLabel": "重要性",
            "yLabel": "特征",
            "series": [{"name": "重要性", "data": to_native([p[1] for p in imp_pairs])}],
        },
    ))

    # 混淆矩阵（热力图）
    cm_values = [
        [int(j), int(i), int(cm[i, j])]
        for i in range(n_cls) for j in range(n_cls)
    ]
    figures.append(Figure(
        id="confusion_matrix",
        type="heatmap",
        title="训练集混淆矩阵",
        description="对角线为正确分类样本数（此处为训练集上的结果，仅供观察拟合程度）。",
        data={
            "xLabels": classes,
            "yLabels": classes,
            "values": to_native(cm_values),
            "min": 0,
            "max": int(cm.max()) if cm.size else 1,
        },
    ))

    summary = {
        "n_samples": int(len(y)),
        "n_features": len(feature_names),
        "n_classes": n_cls,
        "classes": to_native(classes),
        "tree_depth": clf.tree_depth(),
        "train_accuracy": accuracy,
    }

    def count_leaves(node: TreeNode | None) -> int:
        """统计叶节点数量。"""
        if node is None:
            return 0
        if node.is_leaf:
            return 1
        return count_leaves(node.left) + count_leaves(node.right)

    tables = [TableData(
        id="tree_info",
        title="模型信息",
        columns=["指标", "数值"],
        rows=[
            ["树深度", clf.tree_depth()],
            ["叶节点数", count_leaves(clf.root_)],
            ["训练样本数", int(len(y))],
            ["训练准确率", f"{accuracy:.2%}"],
            ["特征数", len(feature_names)],
            ["类别数", n_cls],
        ],
    )]

    warnings: list[str] = []
    if accuracy > 0.999 and clf.cfg["max_depth"] >= 8:
        warnings.append("训练准确率接近 100%，模型可能过拟合，建议减小 max_depth。")

    return AnalysisResult(summary=summary, figures=figures, tables=tables, warnings=warnings)
