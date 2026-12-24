"""端到端 HTTP 联调测试：覆盖上传、方法元数据、6 种分析与错误处理。"""

from __future__ import annotations

import sys
from pathlib import Path

import httpx

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

BASE = "http://127.0.0.1:8000"


def main() -> None:
    with httpx.Client(base_url=BASE, timeout=30.0) as client:
        # 1. 健康检查与首页
        assert client.get("/api/health").json()["status"] == "ok"
        html = client.get("/").text
        assert "Data Insight Studio" in html
        print("[OK] 健康检查 + 首页托管")

        # 2. 方法元数据
        methods = client.get("/api/methods").json()
        assert len(methods) == 6, f"期望 6 个方法，实际 {len(methods)}"
        print(f"[OK] 方法元数据：{[m['id'] for m in methods]}")

        # 3. 示例数据集清单（examples 目录文件驱动）与逐一加载
        demo_list = client.get("/api/demos").json()
        demo_ids = {d["id"] for d in demo_list}
        assert "iris" in demo_ids, f"未发现 examples/iris.csv：{demo_ids}"
        iris_info = next(d for d in demo_list if d["id"] == "iris")
        assert iris_info["rows"] == 150 and iris_info["cols"] == 5, iris_info
        assert "species" in iris_info["methods"] or "pca" in iris_info["methods"]
        print(f"[OK] 示例清单：{[d['id'] for d in demo_list]}")

        datasets = {}
        for item in demo_list:
            name = item["id"]
            meta = client.post("/api/upload_demo", params={"name": name}).json()
            datasets[name] = meta
            assert meta["rows"] == item["rows"] and meta["cols"] == item["cols"]
            print(f"[OK] 示例数据 {name}: {meta['fileName']} ({meta['rows']}×{meta['cols']})")

        # 兼容按文件名加载
        assert client.post("/api/upload_demo", params={"name": "iris.csv"}).json()["rows"] == 150
        print("[OK] 按文件名加载示例（iris.csv）")

        # 4. 六种方法逐一分析 + iris 真实数据验证
        cases = [
            ("numeric_demo", "pca", {"n_components": 2, "color_by": "label"}),
            ("numeric_demo", "cart", {"target_column": "label", "max_depth": 4}),
            ("numeric_demo", "agnes", {"k": 3}),
            ("numeric_demo", "dbscan", {"eps": 0.8, "min_samples": 4}),
            ("mixed_demo", "gower", {"top_k": 3}),
            ("timeseries_demo", "dtw", {"series_a": "signal_A", "series_b": "signal_B"}),
            ("iris", "pca", {"n_components": 2, "color_by": "species"}),
            ("iris", "cart", {"target_column": "species", "max_depth": 4}),
        ]
        for ds_name, method, params in cases:
            meta = datasets[ds_name]
            resp = client.post("/api/analyze", json={
                "fileId": meta["fileId"],
                "columns": meta["columns"],
                "method": method,
                "params": params,
            })
            assert resp.status_code == 200, f"{method} 失败: {resp.status_code} {resp.text}"
            body = resp.json()
            assert body["figures"], f"{method} 无图表"
            types = [f["type"] for f in body["figures"]]
            print(f"[OK] {method:7s}: {len(body['figures'])} 张图表 {types}, "
                  f"{len(body['tables'])} 张表, 耗时 {body['elapsed']}s")

        # 5. 错误处理
        r1 = client.post("/api/analyze", json={
            "fileId": datasets["numeric_demo"]["fileId"],
            "columns": datasets["numeric_demo"]["columns"],
            "method": "unknown_method",
            "params": {},
        })
        assert r1.status_code == 400 and r1.json()["error_type"] == "validation_error"

        r2 = client.post("/api/analyze", json={
            "fileId": "not_exist",
            "columns": datasets["numeric_demo"]["columns"],
            "method": "pca",
            "params": {},
        })
        assert r2.status_code == 400 and "不存在" in r2.json()["detail"]
        print("[OK] 错误处理（未知方法 / 无效数据集）")

        # 6. CSV 上传
        csv_bytes = "a,b,c,label\n1,2,3,X\n2,3,4,X\n5,6,7,Y\n6,7,8,Y\n".encode("utf-8")
        r3 = client.post("/api/upload", files={"file": ("test.csv", csv_bytes, "text/csv")})
        assert r3.status_code == 200, r3.text
        print(f"[OK] CSV 上传：{r3.json()['rows']} 行 × {r3.json()['cols']} 列")

    print("\n=== 端到端联调全部通过 ===")


if __name__ == "__main__":
    main()
