# Data Insight Studio · 数据分析可视化平台

基于 5 个已完成的 Python 数据分析项目重构的在线分析平台，支持用户上传或输入数据、选择分析方法、配置参数并查看可视化图表。

## 1. 覆盖的分析方法

| 方法 id | 名称 | 原始项目 | 独立算法文件 |
|---|---|---|---|
| `gower` | Gower 相似性分析 | `Similarity and Dissimilarity/Gower.py` | `backend/app/algorithms/gower.py` |
| `pca` | PCA 主成分分析 | `PCA/PCA.py` | `backend/app/algorithms/pca.py` |
| `dtw` | DTW 动态时间规整 | `DTW/dtw.py` | `backend/app/algorithms/dtw.py` |
| `cart` | CART 决策树 | `DecisoinTree/CART.py` + `Node.py` | `backend/app/algorithms/cart.py` |
| `agnes` | AGNES 层次聚类 | `Clusting /AGNES.py` | `backend/app/algorithms/agnes.py` |
| `dbscan` | DBSCAN 密度聚类 | `Clusting /DBSCAN.py` | `backend/app/algorithms/dbscan.py` |

> 5 个原项目均未移动、未修改；网站中的算法文件为独立重写实现。

## 2. 对原代码的修复与增强

- **CART**：原 `fit()` 调用 `self._build / self._gini / self._best_split`，但类中定义的是 `build / gini / best_split`，且 `Node` 的 `__slots__` 未初始化，原代码无法运行；已统一方法名并补齐节点构造，同时支持任意类别标签编码。
- **PCA**：原 `np.argsort(eigvals[::-1])` 降序索引写法语义隐晦，改为 `np.argsort(eigvals)[::-1]`；补齐碎石图、得分图、载荷热力图、方差表与双标图。
- **DTW**：原 `path` 用 `(A[i], B[j])` 数值对作字典键，序列含重复值时会覆盖丢失路径点；改为坐标索引序列，补齐序列对比、代价矩阵热力图、对齐路径图。
- **AGNES**：原实现用 `sys.maxsize` 哨兵与原地挪动下标管理簇，改为基于簇 id 的显式管理；补齐树状图与合并历史。
- **DBSCAN**：原 `C_cur.discard(o)` 误删种子核心点，核心判定放在邻域循环内；已修复并显式标记噪声点（-1），补齐散点图与指标卡。
- **Gower**：原 `(ci != cj).astype(float)` 对标量布尔值调用 `.astype` 会报错；已修复，并统一前端 `ColumnType` 体系，补齐距离/相似性热力图与最近邻表。
- **通用**：全部移除 `load_iris / load_wine / load_breast_cancer` 等 sklearn 内置数据集导入与加载代码；统一 `analyze(df, columns, params) -> AnalysisResult` 入口、参数校验、错误分类与 figure 协议。

## 3. 架构与启动

```
data-insight-studio/
├── backend/
│   ├── app/
│   │   ├── main.py               # FastAPI 入口、全局异常处理、静态托管
│   │   ├── config.py             # pydantic-settings 配置
│   │   ├── schemas.py            # 统一 figure / table / 请求响应契约
│   │   ├── algorithms/           # 6 个独立算法文件 + 注册表
│   │   ├── services/             # 数据解析、类型推断、方法元数据、分析调度
│   │   ├── api/v1/               # upload / methods / analyze 路由
│   │   └── utils/                # 序列化与异常分类
│   ├── .venv/                    # 独立虚拟环境
│   └── pyproject.toml
├── frontend/                     # 单页应用（原生 ES Modules + 本地 ECharts）
│   ├── index.html
│   ├── css/style.css
│   ├── js/{app,api,store,charts}.js
│   └── vendor/echarts.min.js
└── tests/                        # 算法单测 + 端到端 HTTP 测试
```

启动方式（二选一）：

```bash
# 方式 A：一键脚本
./start.sh

# 方式 B：手动启动
cd backend
./.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

浏览器访问：<http://127.0.0.1:8000>

运行测试：

```bash
cd backend
./.venv/bin/python -m pytest ../tests/test_algorithms.py -q
./.venv/bin/python ../tests/test_api_e2e.py     # 需先启动服务
```

## 4. 接口契约

- `POST /api/upload`：上传 CSV / Excel / JSON（≤50MB），返回 `fileId`、行列数、推断列类型与前 100 行预览。
- `GET /api/demos`：扫描 `examples/` 目录，返回示例清单（id、名称、规模、适用方法）。
- `POST /api/upload_demo?name=iris`：按示例 id 或文件名加载 `examples/` 下的 CSV / Excel / JSON 文件。
- **扩展示例**：将任意 CSV / Excel / JSON 文件放入 `examples/` 目录，刷新页面即可自动出现在「示例数据集」列表中，无需修改代码（可在 `backend/app/services/demo_data.py` 的 `DEMO_META` 中补充中文标题与说明）。
- `GET /api/methods`：返回 6 种方法的元数据，驱动前端动态表单与可用性判断。
- `POST /api/analyze`：提交 `{fileId, columns, method, params}`，返回 `{taskId, elapsed, summary, figures, tables, warnings}`。
- `GET /api/health`：健康检查。

统一错误格式：`{"detail": "...", "error_type": "data_error|validation_error|computation_error", "hint": "..."}`。

## 5. 前端设计对齐

严格参照《数据分析可视化网站前端界面设计方案》V1.0：
- 顶部导航 56px + 常驻 5 步步骤条 72px + 居中 1280px 主内容区；
- 工作台 / 上传 / 数据预览与字段配置 / 方法选择卡片（不满足条件置灰） / 元数据驱动的动态参数表单 / 结果卡片；
- 主色 `#2563EB`、成功 `#16A34A`、警告 `#F59E0B`、错误 `#DC2626`，`rounded-xl` 卡片 + `shadow-sm`，`slate-50` 背景；
- 支持明暗主题、结果卡片导出 PNG / CSV / JSON、查看数据表替代视图、历史记录与响应式布局。
