"""独立算法模块集合。

每个文件对应一个原项目，重新实现核心逻辑并统一为以下入口签名：

    def analyze(df: pd.DataFrame, columns: list[ColumnSpec], params: dict) -> AnalysisResult

约定：
  - 不再导入任何 sklearn 内置数据集（原项目中的 load_iris / load_wine /
    load_breast_cancer 测试代码已全部剔除）；
  - 数据输入、参数配置、结果返回、错误处理全部统一；
  - 每个算法都生成可视化 figure 数据，交由前端统一渲染。
"""

from . import agnes, cart, dbscan, dtw, gower, pca

# 方法 id -> 分析函数
REGISTRY = {
    "pca": pca.analyze,
    "cart": cart.analyze,
    "dtw": dtw.analyze,
    "agnes": agnes.analyze,
    "dbscan": dbscan.analyze,
    "gower": gower.analyze,
}

__all__ = ["REGISTRY", "pca", "cart", "dtw", "agnes", "dbscan", "gower"]
