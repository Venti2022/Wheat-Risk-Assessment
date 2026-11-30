"""从内置的月度价格历史生成一份可导入的价格 CSV。

输入：app/data/model_summary.json 里的 price.history（月份、三国单价、HRW）
输出：程序/示例数据/出口单价.csv（长表：月份、国家、出口单价、基准价）
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

COUNTRY_NAMES = {"CAN": "加拿大", "USA": "美国", "AUS": "澳大利亚"}


def main() -> None:
    source = Path(__file__).resolve().parent.parent / "app" / "data" / "model_summary.json"
    target_dir = Path(__file__).resolve().parents[2] / "示例数据"
    target_dir.mkdir(exist_ok=True)

    data = json.loads(source.read_text(encoding="utf-8"))
    rows = data["price"]["history"]
    out = target_dir / "出口单价.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["月份", "国家", "出口单价", "基准价"])
        for row in rows:
            for code, name in COUNTRY_NAMES.items():
                value = row.get(code)
                if value is None:
                    continue
                writer.writerow([row["month"], name, f"{value:.2f}", f"{row.get('HRW', ''):}"])
    print(f"wrote {out} ({len(rows)} months x {len(COUNTRY_NAMES)} countries)")


if __name__ == "__main__":
    main()
