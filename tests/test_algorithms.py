"""算法模块端到端测试：验证 6 种分析均能产出可视化 figure 且结果可 JSON 序列化。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from app.algorithms import REGISTRY  # noqa: E402
from app.services.data_service import build_dataset_meta, infer_column_types  # noqa: E402
from app.services.demo_data import load_demo  # noqa: E402
from app.utils.errors import ValidationError  # noqa: E402


@pytest.mark.parametrize(
    ("demo", "method", "params"),
    [
        ("numeric_demo", "pca", {"n_components": 2, "standardize": "zscore", "show_loadings": True, "color_by": "label"}),
        ("numeric_demo", "cart", {"target_column": "label", "max_depth": 4}),
        ("numeric_demo", "agnes", {"k": 3, "linkage": "single"}),
        ("numeric_demo", "dbscan", {"eps": 0.8, "min_samples": 4}),
        ("mixed_demo", "gower", {"top_k": 3, "show_similarity": True}),
        ("timeseries_demo", "dtw", {"series_a": "signal_A", "series_b": "signal_B"}),
        ("iris", "pca", {"n_components": 2, "color_by": "species"}),
        ("iris", "cart", {"target_column": "species", "max_depth": 4}),
    ],
)
def test_algorithm_produces_figures(demo: str, method: str, params: dict) -> None:
    """每个算法都返回至少一个 figure，且全部可序列化为合法 JSON。"""
    df, _ = load_demo(demo)
    columns = infer_column_types(df)
    result = REGISTRY[method](df, columns, params)

    assert result.figures, f"{method} 未生成任何图表"
    assert result.summary, f"{method} 未生成摘要"
    for fig in result.figures:
        assert fig.id and fig.title
        assert fig.data is not None
    payload = result.model_dump_json()
    parsed = json.loads(payload)
    assert parsed["figures"]
    assert "NaN" not in payload


def test_pca_matches_core_formula() -> None:
    """PCA 核心算法：前两个主成分累计解释方差应接近 1（低维合成数据）。"""
    import numpy as np
    from app.algorithms.pca import get_pca

    rng = np.random.default_rng(0)
    base = rng.normal(size=(60, 2))
    X = np.column_stack([base, base[:, 0] * 2 + base[:, 1], base[:, 0] - base[:, 1]])
    res = get_pca(X, 3)
    assert res["cumulative_ratio"][-1] == pytest.approx(1.0, abs=1e-6)
    assert res["eigenvalues"][0] >= res["eigenvalues"][1] >= res["eigenvalues"][2]


def test_cart_bugfix_runs() -> None:
    """原 CART 的 _build/_gini 命名 bug 已修复，可正常训练并预测。"""
    import numpy as np
    from app.algorithms.cart import CARTClassifier

    X = np.array([[0.0], [0.2], [2.0], [2.3]])
    y = np.array([0, 0, 1, 1])
    clf = CARTClassifier(max_depth=3).fit(X, y)
    assert (clf.predict(X) == y).all()
    assert clf.tree_depth() >= 1


def test_dtw_duplicate_values_keep_full_path() -> None:
    """原 DTW 用数值对作 dict key 导致重复值路径丢失，修复后路径长度完整。"""
    from app.algorithms.dtw import estimate_twf

    A, B = [1, 1, 1, 1], [1, 1, 1]
    res = estimate_twf(A, B)
    assert len(res["path"]) == 6  # 上行 4 + 右行 3 - 1 起点 = 6
    assert res["distance"] == 0.0


def test_validation_error_on_missing_target() -> None:
    """缺少目标列时应抛出统一的 ValidationError。"""
    df, _ = load_demo("numeric_demo")
    columns = infer_column_types(df)
    with pytest.raises(ValidationError):
        REGISTRY["cart"](df, columns, {})


def test_dataset_meta() -> None:
    """列类型推断与预览元数据构建正常。"""
    df, name = load_demo("mixed_demo")
    meta = build_dataset_meta("abc123", name, df)
    assert meta.rows == len(df)
    assert meta.cols == df.shape[1]
    assert len(meta.preview) <= 100
    types = {c.name: c.type.value for c in meta.columns}
    assert types["age"] == "numeric"
    assert types["city"] == "categorical"
