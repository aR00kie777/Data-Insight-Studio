"""统一异常定义与错误分类。

错误分三类，与设计方案第八章“错误处理”对应：
  - DataError: 文件解析错误
  - ValidationError: 数据不满足方法要求
  - ComputationError: 计算过程失败
"""

from __future__ import annotations


class AnalysisError(Exception):
    """所有分析相关异常的基类。"""

    error_type = "analysis_error"
    hint: str | None = None

    def __init__(self, message: str, hint: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        if hint is not None:
            self.hint = hint


class DataError(AnalysisError):
    """数据文件解析 / 读取失败。"""

    error_type = "data_error"
    hint = "请检查文件格式是否正确，支持 CSV / Excel / JSON。"


class ValidationError(AnalysisError):
    """数据或参数不满足方法要求。"""

    error_type = "validation_error"
    hint = "请返回“数据预览”或“参数配置”步骤调整后重试。"


class ComputationError(AnalysisError):
    """算法执行期间发生错误。"""

    error_type = "computation_error"
    hint = "数据可能存在异常值，请尝试更换数据或参数。"
