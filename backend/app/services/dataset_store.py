"""内存数据集存储：以 fileId 为键缓存 DataFrame，带 TTL 过期清理。

网站为单进程演示场景，使用内存存储即可满足“上传一次、多次分析”的流程。
不依赖数据库，避免额外部署成本；TTL 防止内存无限增长。
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass

import pandas as pd

from app.config import get_settings


@dataclass
class _StoredDataset:
    """缓存条目。"""

    file_id: str
    file_name: str
    df: pd.DataFrame
    created_at: float


class DatasetStore:
    """线程安全的内存数据集仓库（单例）。"""

    def __init__(self) -> None:
        self._store: dict[str, _StoredDataset] = {}
        self._lock = threading.RLock()

    @staticmethod
    def new_id() -> str:
        """生成数据集唯一标识。"""
        return uuid.uuid4().hex[:12]

    def put(self, file_name: str, df: pd.DataFrame) -> str:
        """存入数据集，返回 fileId。"""
        file_id = self.new_id()
        self._cleanup()
        with self._lock:
            self._store[file_id] = _StoredDataset(
                file_id=file_id,
                file_name=file_name,
                df=df.copy(),
                created_at=time.time(),
            )
        return file_id

    def get(self, file_id: str) -> tuple[pd.DataFrame, str]:
        """按 fileId 取回数据集与文件名。

        Raises:
            KeyError: 数据集不存在或已过期。
        """
        self._cleanup()
        with self._lock:
            entry = self._store.get(file_id)
            if entry is None:
                raise KeyError(f"数据集 {file_id} 不存在或已过期，请重新上传。")
            return entry.df.copy(), entry.file_name

    def _cleanup(self) -> None:
        """清理超过 TTL 的条目。"""
        ttl = get_settings().DATASET_TTL_SECONDS
        now = time.time()
        with self._lock:
            expired = [
                fid for fid, e in self._store.items() if now - e.created_at > ttl
            ]
            for fid in expired:
                self._store.pop(fid, None)

    def size(self) -> int:
        """当前缓存的数据集数量（便于测试与监控）。"""
        with self._lock:
            return len(self._store)


# 全局单例
dataset_store = DatasetStore()
