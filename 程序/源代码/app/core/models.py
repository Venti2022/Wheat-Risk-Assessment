"""候选产量模型：只用本账户导入的数据，现场拟合、滚动回测、给出推荐。

模型全部纯 Python 实现（不依赖 numpy / pandas / sklearn）：
- 趋势类：15 年窗口线性、全样本线性、对数线性、十年平均增量外推；
- 平均类：近五年均值、三年移动平均；
- 多源特征：标准化后的岭回归（只有导入文件带特征列时才出现）。
"""

from __future__ import annotations

import math

MODEL_SPECS = [
    ("trend15", "15 年窗口线性趋势"),
    ("trend_all", "全样本线性趋势"),
    ("logtrend", "对数线性趋势"),
    ("mean5", "近五年均值"),
    ("ma3", "三年移动平均"),
    ("inc10", "十年平均增量外推"),
    ("ridge", "多源特征 · 岭回归"),
]

MODEL_LABELS = dict(MODEL_SPECS)
RIDGE_ALPHA = 10.0
BACKTEST_START = 2016
MIN_HISTORY = 6


def _ols(xs: list[float], ys: list[float]) -> tuple[float, float]:
    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    sxx = sum((x - mean_x) ** 2 for x in xs)
    sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    slope = sxy / sxx if sxx else 0.0
    return slope, mean_y - slope * mean_x


def _solve(matrix: list[list[float]], vector: list[float]) -> list[float]:
    """高斯消元（带部分选主元），解 A x = b。"""
    n = len(vector)
    a = [row[:] + [vector[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-12:
            continue
        a[col], a[pivot] = a[pivot], a[col]
        for row in range(n):
            if row == col:
                continue
            factor = a[row][col] / a[col][col]
            if factor:
                for k in range(col, n + 1):
                    a[row][k] -= factor * a[col][k]
    return [a[i][n] / a[i][i] if abs(a[i][i]) > 1e-12 else 0.0 for i in range(n)]


def _trend(history: list[tuple[int, float]], target: int) -> float:
    slope, intercept = _ols([float(y) for y, _ in history], [v for _, v in history])
    return slope * target + intercept


def _log_trend(history: list[tuple[int, float]], target: int) -> float:
    slope, intercept = _ols([float(y) for y, _ in history], [math.log(v) for _, v in history])
    return math.exp(slope * target + intercept)


def _increment(history: list[tuple[int, float]], target: int, window: int = 10) -> float:
    window_rows = history[-window:]
    if len(window_rows) < 2:
        return window_rows[-1][1]
    steps = [
        (window_rows[i][1] - window_rows[i - 1][1]) / (window_rows[i][0] - window_rows[i - 1][0])
        for i in range(1, len(window_rows))
    ]
    return window_rows[-1][1] + sum(steps) / len(steps) * (target - window_rows[-1][0])


def _ridge_fit(rows: list[dict], feature_keys: list[str]) -> dict:
    """岭回归：特征是相对五年均值的异常，因此预测"产量 / 五年均值"的比值。"""
    xs = [[row["features"][key] for key in feature_keys] for row in rows]
    ys = [row["production"] / row["mean5"] for row in rows]
    n, p = len(xs), len(feature_keys)
    means = [sum(x[j] for x in xs) / n for j in range(p)]
    stds = []
    for j in range(p):
        var = sum((x[j] - means[j]) ** 2 for x in xs) / n
        stds.append(math.sqrt(var) if var > 1e-12 else 0.0)

    keep = [j for j in range(p) if stds[j] > 0]
    if not keep:
        return {"keys": [], "beta": [], "means": {}, "stds": {}, "y_mean": sum(ys) / n}
    z = [[(x[j] - means[j]) / stds[j] for j in keep] for x in xs]
    y_mean = sum(ys) / n
    y_centered = [v - y_mean for v in ys]

    dim = len(keep)
    xtx = [[0.0] * dim for _ in range(dim)]
    xty = [0.0] * dim
    for row, y in zip(z, y_centered):
        for i in range(dim):
            xty[i] += row[i] * y
            for j in range(dim):
                xtx[i][j] += row[i] * row[j]
    for i in range(dim):
        xtx[i][i] += RIDGE_ALPHA

    beta = _solve(xtx, xty)
    return {
        "keys": [feature_keys[j] for j in keep],
        "beta": beta,
        "means": {feature_keys[j]: means[j] for j in keep},
        "stds": {feature_keys[j]: stds[j] for j in keep},
        "y_mean": y_mean,
    }


def _ridge_predict(model: dict, row: dict) -> float | None:
    """返回预测的「产量 / 五年均值」比值。"""
    keys = model["keys"]
    if not keys:
        return None
    if any(key not in row["features"] for key in keys):
        return None
    z = [(row["features"][key] - model["means"][key]) / model["stds"][key] for key in keys]
    return model["y_mean"] + sum(b * v for b, v in zip(model["beta"], z))


def _predict(key: str, points: list[dict], target: int, feature_keys: list[str]) -> float | None:
    labelled = [p for p in points if p["production"] and p["year"] < target]
    history = [(p["year"], p["production"]) for p in labelled]
    if key == "ridge":
        rows = [
            p
            for p in labelled
            if p.get("mean5") and all(k in p["features"] for k in feature_keys)
        ]
        if len(rows) < 10 or len(feature_keys) < 2:
            return None
        model = _ridge_fit(rows, feature_keys)
        target_row = next((p for p in points if p["year"] == target), None)
        if not target_row or not target_row.get("mean5"):
            return None
        ratio = _ridge_predict(model, target_row)
        return ratio * target_row["mean5"] if ratio and ratio > 0 else None

    if len(history) < MIN_HISTORY:
        return None
    if key == "mean5":
        return sum(v for _, v in history[-5:]) / min(5, len(history))
    if key == "ma3":
        return sum(v for _, v in history[-3:]) / min(3, len(history))
    if key == "trend15":
        return _trend(history[-15:], target)
    if key == "trend_all":
        return _trend(history, target)
    if key == "logtrend":
        return _log_trend([(y, v) for y, v in history if v > 0], target)
    if key == "inc10":
        return _increment(history, target)
    return None


def evaluate(points: list[dict]) -> dict:
    """对一份数据算所有候选模型：预测目标年、滚动回测 MAE、2025 误差率、推荐项。"""
    labelled = [p for p in points if p["production"]]
    if not labelled:
        return {"target_year": None, "results": [], "best": None, "n_labelled": 0}

    last = max(points, key=lambda p: p["year"])
    target = last["year"] if not last["production"] else last["year"] + 1
    feature_keys = sorted({key for p in points for key in p["features"]})
    verify = next((p["verify"] for p in points if p["year"] == target), None)

    results = []
    for key, label in MODEL_SPECS:
        if key == "ridge" and len(feature_keys) < 2:
            continue
        pred = _predict(key, points, target, feature_keys)
        errors = []
        for year in range(max(BACKTEST_START, min(p["year"] for p in labelled)), target):
            actual = next((p["production"] for p in points if p["year"] == year), None)
            if not actual:
                continue
            predicted = _predict(key, points, year, feature_keys)
            if predicted is None or predicted <= 0:
                continue
            errors.append(abs(predicted - actual))

        mae_wt = sum(errors) / len(errors) / 1e4 if errors else None
        err_pct = abs(pred - verify) / verify * 100 if pred and verify else None
        results.append(
            {
                "key": key,
                "label": label,
                "pred_mt": pred / 1e6 if pred and pred > 0 else None,
                "mae_wt": mae_wt,
                "err_pct": err_pct,
                "n_backtest": len(errors),
                "recommended": False,
            }
        )

    scored = [r for r in results if r["mae_wt"] is not None and r["pred_mt"] is not None]
    best = min(scored, key=lambda r: r["mae_wt"])["key"] if scored else None
    for item in results:
        item["recommended"] = item["key"] == best

    return {
        "target_year": target,
        "results": results,
        "best": best,
        "n_labelled": len(labelled),
        "verify_t": verify,
        "features": len(feature_keys),
    }
