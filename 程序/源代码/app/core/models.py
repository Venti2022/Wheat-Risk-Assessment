"""候选产量模型：只用本账户导入的数据，现场拟合、滚动回测、给出推荐。

模型全部纯 Python 实现（不依赖 numpy / pandas / sklearn）：
- 趋势类：15 年窗口线性、全样本线性、对数线性、十年平均增量外推；
- 平均类：近五年均值、三年移动平均；
- 多源特征：标准化后的岭回归（只有导入文件带特征列时才出现）。
"""

from __future__ import annotations

import html
import math

from . import stats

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


def backtest_residuals(key: str, points: list[dict], target: int) -> list[dict]:
    """某个模型的滚动回测残差（实际 − 预测），用于误差分析。"""
    labelled = [p for p in points if p["production"] and p["year"] < target]
    if not labelled:
        return []
    feature_keys = sorted({k for p in points for k in p["features"]})
    start = max(BACKTEST_START, min(p["year"] for p in labelled))
    rows = []
    for year in range(start, target):
        actual = next((p["production"] for p in points if p["year"] == year), None)
        if actual is None:
            continue
        predicted = _predict(key, points, year, feature_keys)
        if predicted is None or predicted <= 0:
            continue
        rows.append(
            {
                "year": year,
                "actual": actual,
                "predicted": predicted,
                "error": actual - predicted,
            }
        )
    return rows


def _signed(value: float, digits: int = 2) -> str:
    return f"{value:+.{digits}f}".replace("-", "−")


MODEL_NOTES = {
    "trend15": "只取最近 15 年，对结构性变化反应快；转折年（如加拿大 2025）会滞后，单年误差可能偏大。",
    "trend_all": "用全部样本，估计最稳；对近年的结构变化不敏感，适合长期缓慢增长。",
    "logtrend": "假设相对增长率恒定，适合指数型扩张；产量接近 0 或负值时不可用。",
    "mean5": "不假设趋势，抗异常值；遇到跳升年会明显低估（加拿大 2025 就是这种情况）。",
    "ma3": "只看最近三年，跟得住近期水平，但波动大、对单年异常敏感。",
    "inc10": "按近十年平均年增量外推，适合近似线性增长；增量不稳定时会放大误差。",
    "ridge": "多源特征共线时把系数往 0 收缩，估计更稳；需要至少 10 条带特征的记录、至少 2 项特征。",
}


def model_detail(key: str, points: list[dict], target: int) -> dict | None:
    """给某个候选模型生成「公式 + 本账户系数 + 拟合统计 + 选用提示」。

    返回的 symbolic / fitted 是 HTML 片段，界面用富文本标签、PDF 报告直接复用。
    """
    labelled = [p for p in points if p["production"] and p["year"] < target]
    if not labelled:
        return None
    history = [(p["year"], p["production"]) for p in labelled]
    label = MODEL_LABELS.get(key, key)
    note = MODEL_NOTES.get(key, "")
    detail = {"key": key, "label": label, "note": note, "params": [], "stats": {}}

    if key in ("trend15", "trend_all"):
        window = history[-15:] if key == "trend15" else history
        xs = [float(year) for year, _ in window]
        ys = [value for _, value in window]
        fit = stats.linear_fit(xs, ys)
        if not fit:
            return None
        base = 2000.0
        level = fit["slope"] * base + fit["intercept"]
        slope_mt = fit["slope"] / 1e6
        level_mt = level / 1e6
        detail["symbolic"] = "ŷ(t) = a·(t − 2000) + b"
        detail["fitted"] = (
            f"ŷ(t) = {_signed(slope_mt, 3)}·(t − 2000) {_signed(level_mt)}"
            f"　<span style='color:#7D8C85;'>（Mt，t 为年份）</span>"
        )
        detail["params"] = [
            ("a（年斜率）", f"{slope_mt:+.3f} Mt/年"),
            ("b（2000 年拟合水平）", f"{level_mt:.2f} Mt"),
            ("样本年数 n", str(fit["n"])),
            ("R²", stats.fmt(fit["r2"], 4)),
            ("F", stats.fmt(fit["f"], 2)),
            ("p", stats.p_text(fit.get("p_f"))),
        ]
        detail["stats"] = {
            "n": fit["n"],
            "r2": fit["r2"],
            "f": fit["f"],
            "p": fit.get("p_f"),
            "s": fit["s"],
        }
        return detail

    if key == "logtrend":
        pairs = [(float(year), value) for year, value in history if value > 0]
        fit = stats.linear_fit([x for x, _ in pairs], [math.log(y) for _, y in pairs])
        if not fit:
            return None
        base = 2000.0
        level = math.exp(fit["slope"] * base + fit["intercept"])
        growth = (math.exp(fit["slope"]) - 1.0) * 100.0
        detail["symbolic"] = "ln ŷ(t) = a·(t − 2000) + b"
        detail["fitted"] = (
            f"ln ŷ(t) = {fit['slope']:.4f}·(t − 2000) {_signed(math.log(level))}"
            f"　→　年增长率 {growth:+.2f}%"
        )
        detail["params"] = [
            ("a（对数斜率）", f"{fit['slope']:+.4f} /年"),
            ("年增长率 eᵃ−1", f"{growth:+.2f}%"),
            ("b（2000 年拟合水平）", f"{level / 1e6:.2f} Mt"),
            ("样本年数 n", str(fit["n"])),
            ("R²（对数尺度）", stats.fmt(fit["r2"], 4)),
            ("p", stats.p_text(fit.get("p_f"))),
        ]
        detail["stats"] = {"n": fit["n"], "r2": fit["r2"], "p": fit.get("p_f")}
        return detail

    if key in ("mean5", "ma3"):
        window = 5 if key == "mean5" else 3
        rows = history[-window:]
        value = sum(v for _, v in rows) / len(rows)
        years = "、".join(f"{year}" for year, _ in rows)
        detail["symbolic"] = (
            f"ŷ(T+1) = (y<sub>T</sub> + … + y<sub>T−{len(rows) - 1}</sub>) / {len(rows)}"
        )
        detail["fitted"] = (
            f"ŷ = ({' + '.join(f'{v / 1e6:.2f}' for _, v in rows)}) / {len(rows)}"
            f" = <b>{value / 1e6:.2f} Mt</b>"
        )
        detail["params"] = [
            (f"参与平均的年份", years),
            ("窗口长度", f"{len(rows)} 年"),
            ("预测值", f"{value / 1e6:.2f} Mt"),
        ]
        return detail

    if key == "inc10":
        window = history[-10:]
        if len(window) < 2:
            return None
        steps = [
            (window[i][1] - window[i - 1][1]) / (window[i][0] - window[i - 1][0])
            for i in range(1, len(window))
        ]
        average = sum(steps) / len(steps)
        last_year, last_value = window[-1]
        detail["symbolic"] = (
            "ŷ(T+k) = y<sub>T</sub> + k·Δ̄，"
            "Δ̄ = (1/m)·Σ(y<sub>i</sub> − y<sub>i−1</sub>)"
        )
        detail["fitted"] = (
            f"ŷ = {last_value / 1e6:.2f} + k·({_signed(average / 1e6, 3)})"
            f"　<span style='color:#7D8C85;'>（Mt，k = 目标年 − {last_year}）</span>"
        )
        detail["params"] = [
            ("基准年 y_T", f"{last_year} 年 {last_value / 1e6:.2f} Mt"),
            ("平均年增量 Δ̄", f"{average / 1e6:+.3f} Mt/年"),
            ("增量个数 m", str(len(steps))),
        ]
        return detail

    if key == "ridge":
        feature_keys = sorted({k for p in points for k in p["features"]})
        rows = [
            p
            for p in labelled
            if p.get("mean5") and all(k in p["features"] for k in feature_keys)
        ]
        if len(rows) < 10 or len(feature_keys) < 2:
            return None
        model = _ridge_fit(rows, feature_keys)
        if not model["keys"]:
            return None
        fitted = [
            model["y_mean"]
            + sum(b * (row["features"][k] - model["means"][k]) / model["stds"][k]
                  for k, b in zip(model["keys"], model["beta"]))
            for row in rows
        ]
        targets = [row["production"] / row["mean5"] for row in rows]
        sse = sum((a - b) ** 2 for a, b in zip(targets, fitted))
        mean_target = sum(targets) / len(targets)
        sst = sum((t - mean_target) ** 2 for t in targets)
        r2 = 1.0 - sse / sst if sst > 0 else None
        top = sorted(
            zip(model["keys"], model["beta"]), key=lambda item: abs(item[1]), reverse=True
        )[:3]
        detail["symbolic"] = (
            "ŷ = m₅·(ȳ + Σ β<sub>j</sub>z<sub>j</sub>)，"
            "z<sub>j</sub> = (x<sub>j</sub> − μ<sub>j</sub>)/σ<sub>j</sub>"
        )
        detail["fitted"] = (
            "ŷ = m₅·("
            f"{model['y_mean']:.3f}"
            + "".join(
                f" {_signed(beta, 3)}·z<sub>{html.escape(key)}</sub>"
                for key, beta in top
            )
            + f" + … )　<span style='color:#7D8C85;'>（共 {len(model['keys'])} 项特征，λ = {RIDGE_ALPHA:g}）</span>"
        )
        detail["params"] = [
            ("特征项数 p", str(len(model["keys"]))),
            ("样本年数 n", str(len(rows))),
            ("ȳ（产量/五年均值）", f"{model['y_mean']:.4f}"),
            ("R²（样本内）", stats.fmt(r2, 4)),
            *[
                (f"β·{key}", f"{beta:+.4f}")
                for key, beta in top
            ],
        ]
        detail["stats"] = {"n": len(rows), "r2": r2}
        return detail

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
    recent_year = max(p["year"] for p in labelled)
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

        recent_actual = next(
            (p["production"] for p in points if p["year"] == recent_year), None
        )
        recent_pred = _predict(key, points, recent_year, feature_keys)
        recent_err = (
            abs(recent_pred - recent_actual) / recent_actual * 100
            if recent_pred and recent_actual
            else None
        )

        mae_wt = sum(errors) / len(errors) / 1e4 if errors else None
        err_pct = abs(pred - verify) / verify * 100 if pred and verify else None
        results.append(
            {
                "key": key,
                "label": label,
                "pred_mt": pred / 1e6 if pred and pred > 0 else None,
                "mae_wt": mae_wt,
                "err_pct": err_pct,
                "recent_year": recent_year,
                "recent_pred_mt": recent_pred / 1e6 if recent_pred and recent_pred > 0 else None,
                "recent_err_pct": recent_err,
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
        "recent_year": recent_year,
        "results": results,
        "best": best,
        "n_labelled": len(labelled),
        "verify_t": verify,
        "features": len(feature_keys),
    }


# --------------------------------------------------------------------------- 价格模型
def month_add(month: str, offset: int) -> str:
    year, mon = (int(part) for part in month.split("-"))
    total = year * 12 + (mon - 1) + offset
    return f"{total // 12:04d}-{total % 12 + 1:02d}"


def _fit_shared(rows: list[dict], countries: list[str], with_stats: bool = False) -> dict:
    """共用斜率、各国截距：P_it = α_i + β1·P_i,t-1 + β2·W_t-1。

    with_stats=True 时同时给出回归显著性：残差标准差 s、R²、F、各系数标准误与 t 检验。
    """
    index = {name: i for i, name in enumerate(countries)}
    k = len(countries) + 2
    xtx = [[0.0] * k for _ in range(k)]
    xty = [0.0] * k
    for row in rows:
        country = row["country"]
        vector = [0.0] * k
        vector[index[country]] = 1.0
        vector[-2] = row["prev_price"]
        vector[-1] = row["prev_hrw"]
        for i in range(k):
            if vector[i] == 0:
                continue
            xty[i] += vector[i] * row["price"]
            for j in range(k):
                if vector[j] == 0:
                    continue
                xtx[i][j] += vector[i] * vector[j]
    for i in range(k):
        xtx[i][i] += 1e-8
    beta = _solve(xtx, xty)
    result = {
        "intercepts": {name: beta[index[name]] for name in countries},
        "beta1": beta[-2],
        "beta2": beta[-1],
    }
    if not with_stats:
        return result

    n = len(rows)
    df = n - k
    sse = 0.0
    sst = 0.0
    mean_price = sum(row["price"] for row in rows) / n
    for row in rows:
        vector = [0.0] * k
        vector[index[row["country"]]] = 1.0
        vector[-2] = row["prev_price"]
        vector[-1] = row["prev_hrw"]
        predicted = sum(b * v for b, v in zip(beta, vector))
        error = row["price"] - predicted
        sse += error * error
        sst += (row["price"] - mean_price) ** 2

    s2 = sse / df if df > 0 else None
    s = math.sqrt(s2) if s2 is not None else None
    r2 = 1.0 - sse / sst if sst > 0 else None
    f_value = (
        (r2 / (k - 1)) / ((1.0 - r2) / df)
        if r2 is not None and r2 < 1.0 and df > 0 and k > 1
        else None
    )
    cov = stats.inverse(xtx)
    params = []
    for name in countries:
        params.append(_param_row(f"α（{name}）", beta[index[name]], cov, index[name], s2, df))
    params.append(_param_row("β₁（上期本国价）", beta[-2], cov, k - 2, s2, df))
    params.append(_param_row("β₂（上期基准价）", beta[-1], cov, k - 1, s2, df))

    result["stats"] = {
        "n": n,
        "k": k,
        "df": df,
        "s": s,
        "r2": r2,
        "adj_r2": 1.0 - (1.0 - r2) * (n - 1) / df if r2 is not None and df > 0 else None,
        "f": f_value,
        "p_f": stats.f_upper_p(f_value, k - 1, df) if f_value is not None else None,
        "params": params,
    }
    return result


def _param_row(
    name: str,
    value: float,
    cov: list[list[float]] | None,
    index: int,
    s2: float | None,
    df: int,
) -> dict:
    se = None
    test = None
    if cov is not None and s2 is not None and df > 0:
        variance = s2 * cov[index][index]
        if variance > 0:
            se = math.sqrt(variance)
            test = stats.t_test(value, se, df)
    return {
        "name": name,
        "value": value,
        "se": se,
        "t": test["t"] if test else None,
        "p": test["p"] if test else None,
    }


def _price_rows(months: list[dict], upto: int | None = None) -> list[dict]:
    """把月份行摊平成「国家—月」样本，只保留有上期价格与上期基准价的月份。"""
    rows = []
    limit = len(months) if upto is None else upto
    for i in range(1, limit):
        prev = months[i - 1]
        current = months[i]
        if not prev.get("hrw") or not current.get("hrw"):
            continue
        for country, price in current["countries"].items():
            prev_price = prev["countries"].get(country)
            if prev_price is None:
                continue
            rows.append(
                {
                    "month": current["month"],
                    "country": country,
                    "price": price,
                    "prev_price": prev_price,
                    "prev_hrw": prev["hrw"],
                }
            )
    return rows


def evaluate_price(
    parsed: dict,
    horizon: int = 12,
    backtest_months: int = 33,
    scenario_hrw: float | None = None,
) -> dict:
    months = parsed["rows"]
    countries = parsed["countries"]
    fitted_rows = _price_rows(months)
    if len(fitted_rows) < 12:
        raise ValueError("可用于回归的样本太少：至少需要 12 个国家—月观测")

    fit = _fit_shared(fitted_rows, countries, with_stats=True)

    # 逐月滚动回测：只用当月之前的数据拟合，预测当月
    errors: dict[str, list[float]] = {name: [] for name in countries}
    start = max(1, len(months) - backtest_months)
    for t in range(start, len(months)):
        train = _price_rows(months, upto=t)
        if len(train) < 12:
            continue
        model = _fit_shared(train, countries)
        prev = months[t - 1]
        for country, price in months[t]["countries"].items():
            prev_price = prev["countries"].get(country)
            if prev_price is None or not prev.get("hrw"):
                continue
            pred = (
                model["intercepts"][country]
                + model["beta1"] * prev_price
                + model["beta2"] * prev["hrw"]
            )
            errors[country].append(price - pred)

    backtest = {}
    for country, errs in errors.items():
        n = len(errs)
        mae = sum(abs(e) for e in errs) / n if n else None
        bias = sum(errs) / n if n else None
        sd = (
            (sum((e - bias) ** 2 for e in errs) / (n - 1)) ** 0.5 if n > 1 else None
        )
        backtest[country] = {
            "mae": mae,
            "rmse": (sum(e * e for e in errs) / n) ** 0.5 if n else None,
            "bias": bias,
            "sd": sd,
            "half": 1.96 * sd if sd else None,
            "n": n,
            "errors": errs,
        }

    last = months[-1]
    last_hrw = next(
        (months[i]["hrw"] for i in range(len(months) - 1, -1, -1) if months[i]["hrw"]),
        None,
    )
    baseline = scenario_hrw if scenario_hrw and scenario_hrw > 0 else last_hrw
    forecast = []
    predicted = dict(last["countries"])
    for step in range(1, horizon + 1):
        month = month_add(last["month"], step)
        prices = {}
        for country in countries:
            prev_price = predicted.get(country, last["countries"].get(country))
            if prev_price is None:
                continue
            value = (
                fit["intercepts"][country]
                + fit["beta1"] * prev_price
                + fit["beta2"] * (baseline or 0)
            )
            prices[country] = value
            predicted[country] = value
        forecast.append(
            {
                "month": month,
                "step": step,
                "kind": "当月预测" if step == 1 else "基准价不变情景",
                "hrw": baseline,
                "prices": prices,
            }
        )

    intervals = []
    for step in (1, 2, 3):
        if step > len(forecast):
            break
        for country in countries:
            stat = backtest.get(country, {})
            half = stat.get("half")
            point = forecast[step - 1]["prices"].get(country)
            if half is None or point is None:
                continue
            scaled = half * (step ** 0.5)
            intervals.append(
                {
                    "month": forecast[step - 1]["month"],
                    "step": step,
                    "country": country,
                    "point": point,
                    "low": point - scaled,
                    "high": point + scaled,
                }
            )

    return {
        "months": [item["month"] for item in months],
        "countries": countries,
        "fit": fit,
        "samples": len(fitted_rows),
        "backtest": backtest,
        "forecast": forecast,
        "intervals": intervals,
        "last_hrw": last_hrw,
        "scenario_hrw": baseline,
        "history": months,
    }
