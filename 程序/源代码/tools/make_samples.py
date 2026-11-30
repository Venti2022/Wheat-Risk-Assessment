"""把三国建模面板拆成三份可直接导入的 CSV（每国一个文件）。

输入：大作业汇报/所用到数据/预处理面板/三国建模面板.csv
输出：大作业汇报/程序/示例数据/加拿大.csv、美国.csv、澳大利亚.csv

用法：python tools/make_samples.py
"""

from __future__ import annotations

import csv
from pathlib import Path

COUNTRY_NAMES = {"CAN": "加拿大", "USA": "美国", "AUS": "澳大利亚"}
ACTUAL_2025 = {"CAN": 40_562_000, "USA": 54_137_000, "AUS": 35_985_000}

SKIP = {"国家代码", "国家", "目标市场年", "实际训练标签_吨", "五年均值_吨"}


def main() -> None:
    root = Path(__file__).resolve().parents[3]
    source = root / "所用到数据" / "预处理面板" / "三国建模面板.csv"
    target_dir = Path(__file__).resolve().parents[2] / "示例数据"
    target_dir.mkdir(exist_ok=True)

    with source.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = reader.fieldnames or []
        rows = list(reader)

    features = [h for h in headers if h not in SKIP]
    header = ["国家代码", "国家", "年份", "产量_吨", "五年均值_吨", "核验产量_吨", *features]

    for code, name in COUNTRY_NAMES.items():
        subset = [row for row in rows if row["国家代码"] == code]
        subset.sort(key=lambda row: int(row["目标市场年"]))
        out = target_dir / f"{name}.csv"
        with out.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            for row in subset:
                year = int(row["目标市场年"])
                production = row["实际训练标签_吨"].strip()
                # 2025/26 已由 USDA 公布，作为历史标签；让程序把目标年推到 2026/27
                if year == 2025 and not production:
                    production = str(ACTUAL_2025[code])
                writer.writerow(
                    [
                        code,
                        name,
                        year,
                        production,
                        row["五年均值_吨"],
                        "",
                        *[row[h] for h in features],
                    ]
                )
        print(f"wrote {out} ({len(subset)} rows, {len(features)} features)")


if __name__ == "__main__":
    main()
