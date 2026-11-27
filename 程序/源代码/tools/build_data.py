"""把 xlsx 预测结果与建模面板整理成程序内置的 model_summary.json。

用法：
    python tools/build_data.py

数据来源：
- 大作业汇报/wheat_price_forecast.xlsx（历史输入、预测结果、模型与回测）
- 大作业汇报/所用到数据/预处理面板/三国建模面板.csv（面板规模与加拿大趋势预测）
- 产量选型结果摘自"三国完整候选模型对比"长图（MAE / 2025 误差率）
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT.parent.parent  # 大作业汇报
XLSX = BASE / "wheat_price_forecast.xlsx"
PANEL = BASE / "所用到数据" / "预处理面板" / "三国建模面板.csv"
OUT = ROOT / "app" / "data" / "model_summary.json"

COUNTRY_CODES = {"美国": "USA", "加拿大": "CAN", "澳大利亚": "AUS"}
ACTUAL_MT = {"CAN": 40.562, "USA": 54.137, "AUS": 35.985}

ADOPTED = {
    "CAN": {"model": "15 年窗口线性趋势", "mae_wt": 280.39, "err_pct": 14.30},
    "USA": {
        "model": "双源生产 · 对数产量趋势岭回归",
        "pred_mt": 54.3011,
        "mae_wt": 392.93,
        "err_pct": 0.30,
    },
    "AUS": {
        "model": "四源投入 · 上年产量锚定岭回归",
        "pred_mt": 36.2252,
        "mae_wt": 680.11,
        "err_pct": 0.67,
    },
}

CANDIDATES = {
    "CAN": [
        ("15 年窗口线性趋势", 280.39, 14.30, True),
        ("面积趋势 × 单产趋势（补测）", 288.71, 14.03, False),
        ("五年移动平均", 330.92, 20.08, False),
        ("十年平均年增量", 470.82, 9.80, False),
        ("四源气候 · Huber 稳健回归", 530.12, 12.02, False),
    ],
    "USA": [
        ("双源生产 · 对数产量趋势岭回归", 392.93, 0.30, True),
        ("四源投入 · 对数产量趋势岭回归", 514.39, 0.41, False),
        ("年份、上年面积与上年单产回归", 366.76, 0.44, False),
        ("四源气候 · 极端随机树", 291.35, 13.28, False),
    ],
    "AUS": [
        ("四源投入 · 上年产量锚定岭回归", 680.11, 0.67, True),
        ("五源全量 · 岭回归（α=15）", 570.70, 0.88, False),
        ("六源全量 · 岭回归（α=15）", 578.43, 0.91, False),
        ("四源投入 · 岭回归（α=3）", 690.24, 1.02, False),
    ],
}

NOTES = {
    "CAN": (
        "按 2010–2024 年逐年回测 MAE 选型：15 年窗口线性趋势的多年平均误差最低（280.39 万吨）；"
        "补测的“面积趋势 × 单产趋势”历史 MAE 为 288.71 万吨、2025 误差 14.03%，略低于采用模型。"
        "2025 年加拿大产量跳到 40.56 Mt（五年均值 32.42 Mt），趋势外推低估约 5.80 Mt，"
        "是三国中误差最大的一个，值得在误差分析里单列讨论。"
    ),
    "USA": (
        "按 2025/26 单年绝对误差选型：对数产量趋势岭回归在 39 套方案中误差最小"
        "（预测 54.30 Mt，误差 0.30%，比核验值高 0.16 Mt）；按历史 MAE 它排第 13，"
        "第一是四源气候 · 极端随机树（291.35 万吨），但后者 2025 年误差达 13.28%。"
    ),
    "AUS": (
        "按 2025/26 单年绝对误差选型：上年产量锚定岭回归误差最小"
        "（预测 36.23 Mt，误差 0.67%，高 0.24 Mt）；历史 MAE 680.11 万吨仅排第 30，"
        "五源岭回归历史 MAE 低 109.41 万吨、2025 误差只高 0.21 个百分点，"
        "如果按多年表现选型则应换用五源岭回归。"
    ),
}


def month_key(value) -> str:
    if isinstance(value, (datetime, date)):
        return value.strftime("%Y-%m")
    return str(value)[:7]


def load_panel() -> dict:
    df = pd.read_csv(PANEL)
    years = df["目标市场年"]
    feature_cols = [
        c
        for c in df.columns
        if c
        not in (
            "国家代码",
            "国家",
            "目标市场年",
            "实际训练标签_吨",
            "五年均值_吨",
        )
    ]
    return {
        "rows": int(len(df)),
        "countries": int(df["国家代码"].nunique()),
        "year_min": int(years.min()),
        "year_max": int(years.max()),
        "features": int(len(feature_cols)),
    }


def canada_trend_prediction() -> float:
    """复现加拿大采用模型：2010–2024 年产量的 15 年窗口线性趋势，外推 2025。"""
    df = pd.read_csv(PANEL)
    can = df[df["国家代码"] == "CAN"].dropna(subset=["实际训练标签_吨"]).tail(15)
    x = can["目标市场年"].to_numpy(float)
    y = can["实际训练标签_吨"].to_numpy(float) / 1e6
    slope, intercept = np.polyfit(x, y, 1)
    return float(intercept + slope * 2025)


def _find_row(ws, predicate, start: int = 1):
    for index, row in enumerate(ws.iter_rows(min_row=start, values_only=True), start=start):
        if predicate(row):
            return index, row
    return None, None


def load_price(wb) -> dict:
    ws_model = wb["模型与回测"]
    beta1 = beta2 = 0.0
    intercepts: dict[str, float] = {}
    for row in ws_model.iter_rows(values_only=True):
        key = row[0]
        if not isinstance(key, str):
            continue
        if key.startswith("β₁") and isinstance(row[1], (int, float)):
            beta1 = float(row[1])
        elif key.startswith("β₂") and isinstance(row[1], (int, float)):
            beta2 = float(row[1])
        elif key in COUNTRY_CODES and isinstance(row[1], (int, float)):
            intercepts[COUNTRY_CODES[key]] = round(float(row[1]), 6)

    history = []
    for row in wb["历史输入"].iter_rows(min_row=2, values_only=True):
        if not row[0] or row[1] is None:
            continue
        history.append(
            {
                "month": month_key(row[0]),
                "USA": round(float(row[1]), 3),
                "CAN": round(float(row[2]), 3),
                "AUS": round(float(row[3]), 3),
                "HRW": round(float(row[4]), 3),
            }
        )

    ws_fc = wb["预测结果"]
    forecast = []
    for row in ws_fc.iter_rows(min_row=2, values_only=True):
        if not row[0] or not isinstance(row[1], (int, float)):
            continue
        forecast.append(
            {
                "month": month_key(row[0]),
                "step": int(row[1]),
                "kind": str(row[2]),
                "hrw": round(float(row[3]), 3),
                "USA": round(float(row[4]), 3),
                "CAN": round(float(row[5]), 3),
                "AUS": round(float(row[6]), 3),
            }
        )

    # 区间表：表头含“区间下限”，其后每行一个月 × 一个国家
    intervals = []
    header_index, _ = _find_row(ws_fc, lambda r: "区间下限" in [str(c) for c in r[:6]])
    if header_index:
        for row in ws_fc.iter_rows(min_row=header_index + 1, values_only=True):
            if row[0] is None or row[1] not in COUNTRY_CODES:
                break
            intervals.append(
                {
                    "month": month_key(row[0]),
                    "country": COUNTRY_CODES[row[1]],
                    "point": round(float(row[2]), 3),
                    "low": round(float(row[3]), 3),
                    "high": round(float(row[4]), 3),
                }
            )

    backtest = []
    for row in ws_model.iter_rows(values_only=True):
        if (
            isinstance(row[0], (int, float))
            and row[1] in COUNTRY_CODES
            and isinstance(row[2], (int, float))
        ):
            backtest.append(
                {
                    "step": int(row[0]),
                    "country": COUNTRY_CODES[row[1]],
                    "mae": round(float(row[2]), 4),
                    "rmse": round(float(row[3]), 4),
                    "bias": round(float(row[4]), 4),
                    "sd": round(float(row[5]), 4),
                    "half": round(float(row[6]), 4),
                }
            )

    return {
        "model": {
            "form": "带国家截距的共用最小二乘回归",
            "beta1": round(beta1, 6),
            "beta2": round(beta2, 6),
            "samples": 378,
            "intercepts": intercepts,
        },
        "history": history,
        "forecast": forecast,
        "intervals": intervals,
        "backtest": backtest,
    }


def main() -> None:
    panel = load_panel()
    wb = openpyxl.load_workbook(XLSX, data_only=True)
    price = load_price(wb)

    can_pred = canada_trend_prediction()
    adopted = {code: dict(item) for code, item in ADOPTED.items()}
    adopted["CAN"]["pred_mt"] = round(can_pred, 4)
    adopted["CAN"]["err_pct"] = round(
        abs(can_pred - ACTUAL_MT["CAN"]) / ACTUAL_MT["CAN"] * 100, 2
    )

    candidates = {
        code: [
            {"model": model, "mae_wt": mae, "err_pct": err, "adopted": flag}
            for model, mae, err, flag in rows
        ]
        for code, rows in CANDIDATES.items()
    }

    summary = {
        "generated": date.today().isoformat(),
        "panel": panel,
        "production": {
            "target": "2025/26",
            "actual_mt": ACTUAL_MT,
            "adopted": adopted,
            "candidates": candidates,
            "notes": NOTES,
        },
        "price": price,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size / 1024:.1f} KB)")
    print("panel:", panel)
    print("CAN pred:", adopted["CAN"]["pred_mt"], "err:", adopted["CAN"]["err_pct"])
    print(
        "history:", len(price["history"]),
        "forecast:", len(price["forecast"]),
        "intervals:", len(price["intervals"]),
        "backtest:", len(price["backtest"]),
    )
    print("intercepts:", price["model"]["intercepts"], "beta1:", price["model"]["beta1"])


if __name__ == "__main__":
    main()
