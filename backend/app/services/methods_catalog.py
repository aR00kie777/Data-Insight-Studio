"""方法元数据中心。

前端的方法卡片、动态参数表单、方法说明与数据要求校验全部由这里的元数据
驱动（对应设计方案 6.1 与 6.5），不硬编码 6 套表单。新增方法只需在此追加
一条 MethodMeta，并在 algorithms/REGISTRY 注册分析函数，前端零改动。
"""

from __future__ import annotations

from app.schemas import MethodMeta, ParamField

# 动态列选项来源常量
NUMERIC = "numeric_columns"
CATEGORICAL = "categorical_columns"
ALL = "all_columns"

METHODS: list[MethodMeta] = [
    MethodMeta(
        id="gower",
        name="Gower 相似性分析",
        icon="🔗",
        category="相似性",
        description="计算混合类型样本间的 Gower 距离与相似性矩阵，适合含数值与类别列的数据。",
        requirements={"dataTypes": ["numeric", "categorical"], "minRows": 5, "minNumeric": 1},
        source="Similarity and Dissimilarity/Gower.py",
        params=[
            ParamField(
                key="missing", label="缺失值处理", type="select", default="pairwise",
                options=[
                    {"label": "成对删除（跳过缺失）", "value": "pairwise"},
                    {"label": "均值/众数填充", "value": "impute"},
                ],
                help="成对删除只在使用该属性比较时跳过缺失样本。",
            ),
            ParamField(key="id_column", label="样本标签列（可选）", type="column", dynamic=ALL,
                       help="用于在热力图坐标轴上显示样本名称。"),
            ParamField(key="top_k", label="最近邻数量 K", type="number", default=5,
                       min=1, max=50, step=1, help="为每个样本列出最近 K 个相似样本。"),
            ParamField(key="show_similarity", label="显示相似性热力图", type="boolean", default=True),
        ],
        outputs=["distance_heatmap", "similarity_heatmap", "nearest_neighbors"],
    ),
    MethodMeta(
        id="pca",
        name="PCA 主成分分析",
        icon="📐",
        category="降维",
        description="通过正交变换将数值特征降维，保留最大方差方向，用于可视化与特征提取。",
        requirements={"dataTypes": ["numeric"], "minRows": 5, "minNumeric": 2},
        source="PCA/PCA.py",
        params=[
            ParamField(
                key="standardize", label="标准化方式", type="select", default="zscore",
                options=[
                    {"label": "Z-score 标准化", "value": "zscore"},
                    {"label": "不标准化", "value": "none"},
                ],
                help="量纲差异大时建议标准化，消除单位影响。",
            ),
            ParamField(key="n_components", label="主成分数", type="number", default=2,
                       min=1, max=20, step=1, help="保留的主成分数量，通常取 2 或 3 便于可视化。"),
            ParamField(key="color_by", label="着色类别列（可选）", type="column", dynamic=CATEGORICAL,
                       help="按该类别列对得分图样本着色。"),
            ParamField(key="show_loadings", label="显示载荷热力图", type="boolean", default=True),
            ParamField(key="show_biplot", label="绘制双标图", type="boolean", default=False),
            ParamField(key="missing", label="缺失值处理", type="select", default="mean",
                       options=[
                           {"label": "均值填充", "value": "mean"},
                           {"label": "丢弃整行", "value": "drop"},
                       ]),
        ],
        outputs=["scree", "scores", "loadings", "biplot", "variance_table"],
    ),
    MethodMeta(
        id="dtw",
        name="DTW 动态时间规整",
        icon="📈",
        category="时间序列",
        description="对两条时间序列做非线性对齐，计算最小累积距离，适用于长度或速度不同的序列。",
        requirements={"dataTypes": ["numeric"], "minRows": 3, "minNumeric": 2},
        source="DTW/dtw.py",
        params=[
            ParamField(key="series_a", label="序列 A", type="column", dynamic=NUMERIC,
                       help="第一条时间序列所在的数值列。"),
            ParamField(key="series_b", label="序列 B", type="column", dynamic=NUMERIC,
                       help="第二条时间序列所在的数值列。"),
        ],
        outputs=["series", "cost_matrix", "warping_path", "pair_scatter", "dtw_path"],
    ),
    MethodMeta(
        id="cart",
        name="CART 决策树",
        icon="🌳",
        category="分类",
        description="基于 Gini 增益构建二叉分类树，输出树结构、特征重要性与混淆矩阵。",
        requirements={"dataTypes": ["numeric", "categorical"], "needTarget": True,
                      "minRows": 5, "minNumeric": 1},
        source="DecisoinTree/CART.py",
        params=[
            ParamField(key="target_column", label="目标列（标签）", type="column", dynamic=ALL,
                       help="要预测的目标变量，可为数值或类别列。"),
            ParamField(key="max_depth", label="最大深度", type="number", default=5,
                       min=1, max=20, step=1, help="限制树的最大深度，防止过拟合。"),
            ParamField(key="min_samples_split", label="节点最少分裂样本数", type="number",
                       default=2, min=2, max=100, step=1),
            ParamField(key="min_samples_leaf", label="叶节点最少样本数", type="number",
                       default=1, min=1, max=100, step=1),
            ParamField(key="min_impurity_decrease", label="最小不纯度增益", type="number",
                       default=0.0, min=0.0, max=1.0, step=0.01),
        ],
        outputs=["tree", "feature_importance", "confusion_matrix", "tree_info"],
    ),
    MethodMeta(
        id="agnes",
        name="AGNES 层次聚类",
        icon="🧩",
        category="聚类",
        description="自底向上的层次聚类（单链接 / 全链接），输出树状图与聚类结果。",
        requirements={"dataTypes": ["numeric"], "minRows": 5, "minNumeric": 2},
        source="Clusting/AGNES.py",
        params=[
            ParamField(key="k", label="目标簇数 K", type="number", default=3,
                       min=2, max=10, step=1, help="最终保留的簇数量。"),
            ParamField(
                key="linkage", label="链接方式", type="select", default="single",
                options=[
                    {"label": "单链接（最近距离）", "value": "single"},
                    {"label": "全链接（最远距离）", "value": "complete"},
                ],
            ),
            ParamField(key="standardize", label="标准化方式", type="select", default="zscore",
                       options=[
                           {"label": "Z-score 标准化", "value": "zscore"},
                           {"label": "不标准化", "value": "none"},
                       ]),
            ParamField(key="missing", label="缺失值处理", type="select", default="mean",
                       options=[
                           {"label": "均值填充", "value": "mean"},
                           {"label": "丢弃整行", "value": "drop"},
                       ]),
        ],
        outputs=["cluster_scatter", "dendrogram", "cluster_sizes", "merge_history"],
    ),
    MethodMeta(
        id="dbscan",
        name="DBSCAN 密度聚类",
        icon="⚪",
        category="聚类",
        description="基于密度的聚类，可发现任意形状簇并识别噪声点，无需预设簇数。",
        requirements={"dataTypes": ["numeric"], "minRows": 5, "minNumeric": 2},
        source="Clusting/DBSCAN.py",
        params=[
            ParamField(key="eps", label="邻域半径 ε", type="number", default=0.5,
                       min=0.01, max=100, step=0.05, help="样本邻域的半径，越大簇越容易合并。"),
            ParamField(key="min_samples", label="核心点最小样本数 MinPts", type="number",
                       default=5, min=2, max=100, step=1, help="含自身在内的邻域最小样本数。"),
            ParamField(key="standardize", label="标准化方式", type="select", default="zscore",
                       options=[
                           {"label": "Z-score 标准化", "value": "zscore"},
                           {"label": "不标准化", "value": "none"},
                       ]),
            ParamField(key="missing", label="缺失值处理", type="select", default="mean",
                       options=[
                           {"label": "均值填充", "value": "mean"},
                           {"label": "丢弃整行", "value": "drop"},
                       ]),
        ],
        outputs=["cluster_scatter", "cluster_sizes", "metrics", "cluster_summary"],
    ),
]


def get_method(method_id: str) -> MethodMeta | None:
    """按 id 查找方法元数据。"""
    return next((m for m in METHODS if m.id == method_id), None)


def get_default_params(method_id: str) -> dict:
    """返回方法的默认参数字典（供前端初始化）。"""
    method = get_method(method_id)
    if not method:
        return {}
    return {p.key: p.default for p in method.params}


def check_requirements(method: MethodMeta, columns: list, rows: int) -> list[str]:
    """检查数据集是否满足方法的数据要求，返回不满足原因列表。

    Args:
        method: 方法元数据。
        columns: 字段配置（ColumnSpec 列表）。
        rows: 数据行数。

    Returns:
        不满足的要求描述；空列表表示满足。
    """
    reasons: list[str] = []
    req = method.requirements

    def col_type(c) -> str:
        """兼容 ColumnSpec 对象与 dict 两种列配置形式。"""
        if isinstance(c, dict):
            return str(c.get("type", ""))
        return str(getattr(c, "type", "").value if hasattr(c.type, "value") else getattr(c, "type", ""))

    n_numeric = sum(1 for c in columns if col_type(c) in ("numeric", "datetime"))
    n_cat = sum(1 for c in columns if col_type(c) == "categorical")

    if rows < req.get("minRows", 0):
        reasons.append(f"至少需要 {req['minRows']} 行，当前 {rows} 行")
    if n_numeric < req.get("minNumeric", 0):
        reasons.append(f"至少需要 {req['minNumeric']} 个数值列，当前 {n_numeric} 个")

    allowed = set(req.get("dataTypes", []))
    if "numeric" in allowed and n_numeric == 0 and "categorical" not in allowed:
        reasons.append("需要数值列")
    if "categorical" in allowed and "numeric" not in allowed and n_cat == 0:
        reasons.append("需要类别列")
    if req.get("needTarget") and n_numeric + n_cat < 2:
        reasons.append("需要目标列和至少 1 个特征列")
    return reasons
