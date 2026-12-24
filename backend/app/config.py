"""应用配置：使用 pydantic-settings 从环境变量读取，具备类型校验与默认值。"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """全局运行配置。

    Attributes:
        APP_NAME: 应用名称，用于 OpenAPI 文档标题。
        APP_VERSION: 应用版本号。
        MAX_UPLOAD_MB: 允许上传的最大文件体积（MB）。
        DATASET_TTL_SECONDS: 内存数据集的过期时间（秒）。
        FRONTEND_DIR: 前端静态资源目录（相对项目 backend 目录）。
        HOST / PORT: 服务监听地址与端口。
    """

    APP_NAME: str = "数据分析可视化平台"
    APP_VERSION: str = "1.0.0"
    MAX_UPLOAD_MB: int = 50
    DATASET_TTL_SECONDS: int = 3600
    FRONTEND_DIR: str = "frontend"
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def project_root(self) -> Path:
        """返回项目根目录的绝对路径。"""
        return Path(__file__).resolve().parents[2]

    @property
    def frontend_path(self) -> Path:
        """返回前端静态目录的绝对路径（相对项目根目录解析）。"""
        return (self.project_root / self.FRONTEND_DIR).resolve()

    @property
    def examples_path(self) -> Path:
        """返回示例数据目录的绝对路径（examples/ 下的文件即网站示例）。"""
        return (self.project_root / "examples").resolve()


@lru_cache
def get_settings() -> Settings:
    """获取单例配置对象（缓存，避免重复读取环境变量）。"""
    return Settings()
