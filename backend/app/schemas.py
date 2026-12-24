"""统一数据契约（Pydantic v2）。

设计目标：所有算法返回同一种 ``AnalysisResult`` 结构，前端用统一的
``ResultRenderer`` 按 ``figure.type`` 分派渲染。新增方法时前端零改动。
该契约与《数据分析可视化网站前端界面设计方案》第七章接口契约一致。
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class ColumnType(str, Enum):
    """列类型枚举，与前端 ColumnType 保持一致。"""

    NUMERIC = "numeric"
    CATEGORICAL = "categorical"
    DATETIME = "datetime"
    IGNORED = "ignored"


class ColumnSpec(BaseModel):
    """字段配置：名称 + 用户可修正的类型。"""

    name: str = Field(..., description="列名")
    type: ColumnType = Field(..., description="列类型")


class DatasetMeta(BaseModel):
    """上传成功后返回的数据集元信息。"""

    fileId: str = Field(..., description="数据集唯一标识")
    fileName: str = Field(..., description="原始文件名")
    rows: int = Field(..., description="数据行数")
    cols: int = Field(..., description="数据列数")
    columns: list[ColumnSpec] = Field(..., description="列及其推断类型")
    preview: list[dict[str, Any]] = Field(..., description="前 100 行预览数据")
    missing: dict[str, int] = Field(default_factory=dict, description="各列缺失值数量")


# ---------------------------------------------------------------------------
# 统一 figure 协议
# ---------------------------------------------------------------------------

FigureType = Literal[
    "line", "scatter", "heatmap", "bar", "dendrogram",
    "tree", "network", "table", "metric",
]


class Figure(BaseModel):
    """单个可视化结果卡片的数据载体。

    ``data`` 为自由结构，但每种 type 都有约定：
      - line/scatter: {"x": [], "series": [{"name","x","y","color"}]}
      - heatmap: {"xLabels": [], "yLabels": [], "values": [[x,y,v]], "min", "max"}
      - bar: {"categories": [], "series": [{"name","data"}]}
      - dendrogram: {"labels": [], "linkages": [[i,j,dist,size]]}
      - tree: {"name": str, "children": [...]}  (ECharts tree 结构)
      - network: {"nodes": [], "links": []}
      - table: {"columns": [], "rows": []}
      - metric: {"items": [{"label","value","hint"}]}
    """

    id: str = Field(..., description="图表唯一标识")
    type: FigureType = Field(..., description="图表类型，决定前端渲染器")
    title: str = Field(..., description="卡片标题")
    description: str | None = Field(default=None, description="卡片描述")
    data: dict[str, Any] = Field(default_factory=dict, description="图表数据")
    span: int = Field(default=1, ge=1, le=2, description="栅格占位：1=半宽，2=全宽")


class TableData(BaseModel):
    """独立的结果表格（结果页 tables 数组元素）。"""

    id: str
    title: str
    columns: list[str]
    rows: list[list[Any]]


class AnalysisResult(BaseModel):
    """分析算法返回的统一结果（不含 HTTP 层字段）。"""

    summary: dict[str, Any] = Field(default_factory=dict, description="关键指标摘要")
    figures: list[Figure] = Field(default_factory=list, description="可视化卡片列表")
    tables: list[TableData] = Field(default_factory=list, description="数据表格列表")
    warnings: list[str] = Field(default_factory=list, description="非致命告警")


# ---------------------------------------------------------------------------
# 请求 / 响应
# ---------------------------------------------------------------------------

class AnalyzeRequest(BaseModel):
    """POST /api/analyze 请求体。"""

    fileId: str = Field(..., description="数据集标识")
    columns: list[ColumnSpec] = Field(..., description="字段配置（含用户修正的类型）")
    method: str = Field(..., description="方法 id，如 pca / cart / dtw")
    params: dict[str, Any] = Field(default_factory=dict, description="方法参数")


class AnalyzeResponse(BaseModel):
    """POST /api/analyze 响应体。"""

    taskId: str
    method: str
    methodName: str
    elapsed: float = Field(..., description="耗时（秒）")
    rows: int
    cols: int
    summary: dict[str, Any]
    figures: list[Figure]
    tables: list[TableData]
    warnings: list[str] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    """统一错误响应。"""

    detail: str
    error_type: str = "analysis_error"
    hint: str | None = None


# ---------------------------------------------------------------------------
# 方法元数据（驱动前端动态表单）
# ---------------------------------------------------------------------------

class ParamField(BaseModel):
    """参数表单字段元数据。"""

    key: str
    label: str
    type: Literal["number", "select", "boolean", "column", "columns"]
    default: Any = None
    min: float | None = None
    max: float | None = None
    step: float | None = None
    options: list[dict[str, str]] = Field(default_factory=list)
    dynamic: str | None = Field(
        default=None,
        description="动态选项来源：numeric_columns / categorical_columns / all_columns",
    )
    help: str | None = None


class MethodMeta(BaseModel):
    """方法元数据：前端据此渲染方法卡片与参数表单。"""

    id: str
    name: str
    icon: str
    category: str
    description: str
    requirements: dict[str, Any]
    params: list[ParamField]
    outputs: list[str]
    source: str = Field(default="", description="对应的原项目目录")
