"""数据上传解析与列类型推断服务。"""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pandas as pd

from app.schemas import ColumnSpec, ColumnType, DatasetMeta
from app.utils.errors import DataError
from app.utils.serialization import to_native


def read_table(content: bytes, filename: str) -> pd.DataFrame:
    """根据文件扩展名解析 CSV / Excel / JSON 为 DataFrame。

    Args:
        content: 文件原始字节。
        filename: 原始文件名（用于判断格式）。

    Returns:
        解析后的数据表。

    Raises:
        DataError: 格式不支持或解析失败。
    """
    suffix = Path(filename).suffix.lower()
    try:
        if suffix in (".csv", ".txt"):
            df = _read_csv(content)
        elif suffix in (".xlsx", ".xls"):
            df = pd.read_excel(io.BytesIO(content))
        elif suffix == ".json":
            df = pd.read_json(io.BytesIO(content))
        else:
            raise DataError(f"不支持的文件格式：{suffix or '无扩展名'}。")
    except DataError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise DataError(f"文件解析失败：{exc}") from exc

    if df.empty:
        raise DataError("数据表为空，请检查文件内容。")

    # 规范化列名：转为字符串、去除首尾空格、保证唯一
    df.columns = _normalize_columns(df.columns)
    return df


def _read_csv(content: bytes) -> pd.DataFrame:
    """带编码与分隔符探测的 CSV 读取。"""
    last_exc: Exception | None = None
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "latin1"):
        try:
            text = content.decode(encoding)
            # 用 sniff 探测分隔符，兼容逗号 / 分号 / 制表符
            sep = ","
            try:
                import csv
                sample = text[:4096]
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
                sep = dialect.delimiter
            except Exception:
                pass
            return pd.read_csv(io.StringIO(text), sep=sep)
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
    raise DataError(f"CSV 读取失败，尝试多种编码后仍无法解析：{last_exc}")


def _normalize_columns(columns: pd.Index) -> list[str]:
    """列名规范化：字符串化、去空格、去重。"""
    result: list[str] = []
    seen: dict[str, int] = {}
    for i, col in enumerate(columns):
        name = str(col).strip() or f"col_{i + 1}"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 0
        result.append(name)
    return result


def infer_column_types(df: pd.DataFrame) -> list[ColumnSpec]:
    """推断每列类型（numeric / categorical / datetime / ignored）。

    规则：
      - 若列名形如 id/index/序号 且为整数且近似唯一 → ignored（避免误当特征）
      - 数值型占比 ≥ 90% → numeric
      - 可解析为日期且命中率高 → datetime
      - 其余 → categorical

    Args:
        df: 数据表。

    Returns:
        列配置列表。
    """
    specs: list[ColumnSpec] = []
    n = len(df)
    for col in df.columns:
        series = df[col]
        lower = str(col).lower()

        # id 类列：非缺失值唯一率 > 0.95 且为整数 → 忽略
        non_null = series.dropna()
        if (
            isinstance(series.dtype, np.integer)
            and len(non_null) > 0
            and non_null.nunique() / n > 0.95
            and any(k in lower for k in ("id", "index", "序号", "编号"))
        ):
            specs.append(ColumnSpec(name=col, type=ColumnType.IGNORED))
            continue

        # 数值型：看非缺失值中的数值占比，避免少量缺失导致误判为类别
        non_null_count = len(non_null)
        numeric = pd.to_numeric(series, errors="coerce")
        if non_null_count > 0 and numeric.notna().sum() / non_null_count >= 0.9:
            specs.append(ColumnSpec(name=col, type=ColumnType.NUMERIC))
            continue

        # 日期型（仅对 object/字符串列尝试，纯数字列已被上面识别为数值）
        if series.dtype == object and non_null_count > 0:
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                try:
                    parsed = pd.to_datetime(series, errors="coerce", format="mixed")
                    if parsed.notna().sum() / non_null_count >= 0.9:
                        specs.append(ColumnSpec(name=col, type=ColumnType.DATETIME))
                        continue
                except Exception:  # noqa: BLE001
                    pass

        specs.append(ColumnSpec(name=col, type=ColumnType.CATEGORICAL))

    return specs


def build_dataset_meta(
    file_id: str,
    file_name: str,
    df: pd.DataFrame,
    specs: list[ColumnSpec] | None = None,
) -> DatasetMeta:
    """构造上传接口返回的数据集元信息。"""
    specs = specs or infer_column_types(df)
    missing = {col: int(df[col].isna().sum()) for col in df.columns}
    preview = to_native(df.head(100).to_dict(orient="records"))
    return DatasetMeta(
        fileId=file_id,
        fileName=file_name,
        rows=int(len(df)),
        cols=int(df.shape[1]),
        columns=specs,
        preview=preview,
        missing=missing,
    )
