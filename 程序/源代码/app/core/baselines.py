"""可复现的产量基准模型（纯 Python，不依赖 numpy / pandas）。

页面上的“采用模型”结果来自离线建模项目；这里提供几套能在程序内直接复算的
基准模型，用来说明“为什么简单趋势在 2025 年不够用”。

面板列：国家代码 / 目标市场年 / 实际训练标签_吨 / 五年均值_吨 / 18 项异常特征。
"""

from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

from ..config import resource_path

MODELS = {
    "trend15": "15 年窗口线性趋势",
    "mean5": "五年移动平均",
    "logtrend": "对数线性趋势（全样本）",
}


@lru_cache(maxsize=1)
def load_panel() -> dict[str, list[dict]]:
    path: Path = resource_path("app", "data", "panel.csv")
    rows: dict[str, list[dict]] = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            code = row["国家代码"]
            rows.setdefault(code, []).append(
                {
                    "year": int(row["目标市场年"]),
                    "label": _float(row.get("实际训练标签_吨")),
                    "mean5": _float(row.get("五年均值_吨")),
                }
            )
    for items in rows.values():
        items.sort(key=lambda item: item["year"])
    return rows


def _float(text: str | None) -> float | None:
    if text is None or text.strip() == "":
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _ols(xs: list[float], ys: list[float]) -> tuple[float, float]:
    """最小二乘直线：返回 (斜率, 截距)。"""
    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    sxx = sum((x - mean_x) ** 2 for x in xs)
    sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    slope = sxy / sxx if sxx else 0.0
    return slope, mean_y - slope * mean_x


def _fit_predict_trend(points: list[tuple[int, float]], target_year: int) -> float:
    slope, intercept = _ols([float(y) for y, _ in points], [v for _, v in points])
    return slope * target_year + intercept


def _fit_predict_log(points: list[tuple[int, float]], target_year: int) -> float:
    import math

    slope, intercept = _ols(
        [float(y) for y, _ in points], [math.log(v) for _, v in points]
    )
    return math.exp(slope * target_year + intercept)


def _predict(model: str, history: list[tuple[int, float]], target_year: int) -> float:
    if model == "mean5":
        raise ValueError("mean5 由调用方直接取值")
    window = history[-15:] if model == "trend15" else history
    if model == "logtrend":
        return _fit_predict_log(window, target_year)
    return _fit_predict_trend(window, target_year)


def forecast(country: str, model: str = "trend15", target_year: int = 2025) -> dict:
    """用指定基准模型预测目标年，并用滚动回测给出 MAE（万吨）。"""
    items = load_panel().get(country, [])
    labelled = [(item["year"], item["label"]) for item in items if item["label"]]

    if model == "mean5":
        target_row = next((i for i in items if i["year"] == target_year), None)
        pred_t = target_row["mean5"] if target_row and target_row["mean5"] else None
    else:
        pred_t = _predict(model, labelled, target_year)

    errors: list[float] = []
    for year in range(2016, target_year):
        actual = next((v for y, v in labelled if y == year), None)
        if not actual:
            continue
        if model == "mean5":
            row = next((i for i in items if i["year"] == year), None)
            if not row or not row["mean5"]:
                continue
            predicted = row["mean5"]
        else:
            history = [(y, v) for y, v in labelled if y < year]
            if len(history) < 10:
                continue
            predicted = _predict(model, history, year)
        errors.append(abs(predicted - actual))

    return {
        "model": model,
        "label": MODELS.get(model, model),
        "pred_mt": pred_t / 1e6 if pred_t else None,
        "mae_wt": sum(errors) / len(errors) / 1e4 if errors else None,
        "n_backtest": len(errors),
    }
