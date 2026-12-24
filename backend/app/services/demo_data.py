"""examples 目录文件驱动的示例数据集库。

直接将 CSV / Excel / JSON 文件放入项目根目录的 ``examples/`` 即可在网站中
自动出现，无需改动后端或前端代码。示例数据完全来自本地文件，不导入任何
sklearn 内置数据集。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from app.config import get_settings
from app.services.data_service import build_dataset_meta, read_table
from app.services.methods_catalog import METHODS, check_requirements
from app.utils.errors import DataError

SUPPORTED_SUFFIXES = (".csv", ".xlsx", ".xls", ".json")

# 已知示例的中文标题、说明与推荐方法；未登记的文件自动按列类型推断
DEMO_META: dict[str, tuple[str, str, list[str]]] = {
    "iris": (
        "鸢尾花数据集（iris.csv）",
        "经典三分类数据集：4 个数值特征 + 1 个类别标签",
        ["pca", "cart", "agnes", "dbscan", "gower"],
    ),
    "numeric_demo": (
        "数值分类示例",
        "三分类数值特征数据，适合降维、分类与聚类演示",
        ["pca", "cart", "agnes", "dbscan", "gower"],
    ),
    "mixed_demo": (
        "混合类型示例",
        "数值 + 类别 + 日期混合数据，适合 Gower 相似性与决策树",
        ["gower", "cart"],
    ),
    "timeseries_demo": (
        "时间序列示例",
        "长度与相位不同的两条信号序列，适合 DTW 对齐",
        ["dtw"],
    ),
    "clusters_demo": (
        "聚类示例",
        "三个明显分离的二维簇与少量噪声点，适合 AGNES / DBSCAN",
        ["agnes", "dbscan", "pca", "gower"],
    ),
}


def _examples_dir() -> Path:
    """返回并确保示例目录存在。"""
    path = get_settings().examples_path
    if not path.is_dir():
        raise DataError(f"示例数据目录不存在：{path}")
    return path


def resolve_demo_file(name: str) -> Path:
    """按示例 id 或文件名解析 examples 目录下的文件，阻止路径穿越。

    Args:
        name: 示例 id（不含扩展名）或完整文件名，如 ``iris`` / ``iris.csv``。

    Returns:
        目标文件的绝对路径。

    Raises:
        KeyError: 未找到匹配的示例文件。
    """
    base = _examples_dir().resolve()
    cleaned = Path(str(name).strip()).name
    if not cleaned:
        raise KeyError(name)

    candidates = [base / cleaned]
    if not cleaned.lower().endswith(SUPPORTED_SUFFIXES):
        candidates.extend(base / f"{cleaned}{suffix}" for suffix in SUPPORTED_SUFFIXES)

    for candidate in candidates:
        # 严格限定在 examples 目录内，避免 ../ 等路径穿越
        if candidate.is_file() and candidate.resolve().parent == base:
            return candidate

    # 前端 id 统一小写，这里容忍文件名大小写差异
    for candidate in base.iterdir():
        if candidate.is_file() and candidate.resolve().parent == base:
            if candidate.name.lower() == cleaned.lower() or candidate.stem.lower() == cleaned.lower():
                return candidate
    raise KeyError(name)


def load_demo(name: str) -> tuple[pd.DataFrame, str]:
    """读取指定示例数据集。

    Args:
        name: 示例 id 或文件名。

    Returns:
        (DataFrame, 文件名)。

    Raises:
        DataError: 示例不存在或文件解析失败。
    """
    try:
        path = resolve_demo_file(name)
    except KeyError as exc:
        raise DataError(f"示例数据集 {name} 不存在。") from exc

    try:
        return read_table(path.read_bytes(), path.name), path.name
    except Exception as exc:  # noqa: BLE001
        raise DataError(f"示例数据集 {path.name} 读取失败：{exc}") from exc


def list_demos() -> list[dict[str, Any]]:
    """扫描 examples 目录并返回示例清单（含规模与适用方法）。

    Returns:
        按文件名排序的示例信息列表。
    """
    base = _examples_dir()
    items: list[dict[str, Any]] = []
    for path in sorted(base.iterdir(), key=lambda p: p.name.lower()):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED_SUFFIXES:
            continue
        try:
            df, filename = load_demo(path.stem)
            meta = build_dataset_meta("preview", filename, df)
            supported = {
                m.id for m in METHODS
                if not check_requirements(m, meta.columns, meta.rows)
            }
            registered = DEMO_META.get(path.stem.lower())
            if registered:
                title, note, recommended = registered
                methods = [m for m in recommended if m in supported]
            else:
                title, note = path.stem, "本地示例数据文件"
                n_cat = sum(1 for c in meta.columns if c.type == "categorical")
                methods = [
                    m for m in ("gower", "pca", "cart", "agnes", "dbscan", "dtw")
                    if m in supported and (m != "cart" or n_cat > 0)
                ]
            items.append({
                "id": path.stem.lower(),
                "name": title,
                "desc": note,
                "fileName": filename,
                "rows": meta.rows,
                "cols": meta.cols,
                "methods": methods,
            })
        except Exception:  # noqa: BLE001 - 单个损坏文件不影响其它示例展示
            continue
    return items
