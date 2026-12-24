"""数据上传接口。"""

from __future__ import annotations

from fastapi import APIRouter, File, UploadFile

from app.config import get_settings
from app.schemas import DatasetMeta
from app.services.data_service import build_dataset_meta, read_table
from app.services.dataset_store import dataset_store
from app.utils.errors import DataError

router = APIRouter()


@router.post("/upload", response_model=DatasetMeta, summary="上传并解析数据集")
async def upload_dataset(file: UploadFile = File(...)) -> DatasetMeta:
    """接收 CSV / Excel / JSON 文件，解析、推断列类型并缓存数据集。

    Args:
        file: 上传的文件对象。

    Returns:
        数据集元信息（fileId、行列数、列类型、前 100 行预览）。

    Raises:
        DataError: 文件过大、格式不支持或解析失败。
    """
    settings = get_settings()
    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise DataError(f"文件超过 {settings.MAX_UPLOAD_MB}MB 限制。")

    df = read_table(content, file.filename or "dataset.csv")
    file_id = dataset_store.put(file.filename or "dataset.csv", df)
    return build_dataset_meta(file_id, file.filename or "dataset.csv", df)


@router.get("/demos", summary="获取示例数据集清单")
async def list_demo_datasets() -> list[dict]:
    """返回 examples 目录下所有可用示例的名称、规模与适用方法。"""
    from app.services.demo_data import list_demos

    return list_demos()


@router.post("/upload_demo", response_model=DatasetMeta, summary="加载示例数据集")
async def upload_demo(name: str = "iris") -> DatasetMeta:
    """从 examples 目录加载示例文件（无需上传，便于演示）。

    Args:
        name: 示例 id 或文件名，如 iris / iris.csv / numeric_demo。

    Returns:
        数据集元信息。

    Raises:
        DataError: 示例不存在或读取失败。
    """
    from app.services.demo_data import load_demo

    df, filename = load_demo(name)
    file_id = dataset_store.put(filename, df)
    return build_dataset_meta(file_id, filename, df)
