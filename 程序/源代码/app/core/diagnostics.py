"""误差分析计算：粗大误差、系统误差、随机误差、误差合成、不确定度与供给风险。

所有数字都来自本账户导入的数据现场计算，页面只负责排版；报告与界面共用这里的口径。
"""

from __future__ import annotations

import math

from . import models, stats

# 产量数据口径差异：USDA 与 FAOSTAT 的年值相对差约 ±0.5%，按均匀分布取半宽 a，
# B 类标准不确定度 u_B = a/√3。作为「数据来源本身」的误差进入合成。
B_REL = 0.005
B_DIVISOR = math.sqrt(3.0)


def _mean5_at(points: list[dict], target: int) -> float | None:
    row = next((p for p in points if p["year"] == target), None)
    if row and row.get("mean5"):
        return row["mean5"]
    history = [p["production"] for p in points if p["production"] and p["year"] < target]
    if len(history) < 5:
        return sum(history) / len(history) if history else None
    return sum(history[-5:]) / 5


def production_diagnostics(points: list[dict], result: dict, chosen: str | None) -> dict | None:
    """某个国家、当前采用模型的完整误差诊断。"""
    target = result.get("target_year")
    if not chosen or not target:
        return None
    picked = next((r for r in result["results"] if r["key"] == chosen), None)
    if picked is None or picked.get("pred_mt") is None:
        return None

    rows = models.backtest_residuals(chosen, points, target)
    if len(rows) < 4:
        return None
    errors = [row["error"] for row in rows]
    years = [row["year"] for row in rows]
    n = len(errors)
    bias = stats.mean(errors)
    s = stats.sd(errors)
    prediction = picked["pred_mt"] * 1e6

    t_bias = None
    if s is not None and s > 0:
        t_bias = stats.t_test(bias, s / math.sqrt(n), n - 1)

    trend_fit = stats.linear_fit([float(y) for y in years], errors)
    trend_test = stats.t_slope(trend_fit) if trend_fit else None

    grubbs = stats.grubbs(errors)
    if grubbs is not None:
        grubbs["year"] = years[grubbs["index"]]
        grubbs["actual_mt"] = rows[grubbs["index"]]["actual"] / 1e6
        grubbs["predicted_mt"] = rows[grubbs["index"]]["predicted"] / 1e6

    u_a = s if s is not None else None
    u_b = prediction * B_REL / B_DIVISOR
    u_c = math.sqrt(u_a * u_a + u_b * u_b) if u_a is not None else None
    expanded = 2.0 * u_c if u_c is not None else None

    return {
        "country": None,
        "model": chosen,
        "model_label": picked["label"],
        "target_year": target,
        "pred_mt": picked["pred_mt"],
        "prediction_t": prediction,
        "n": n,
        "years": (years[0], years[-1]),
        "bias": bias,
        "bias_pct": bias / prediction * 100 if prediction else None,
        "sd": s,
        "rmse": stats.rmse(errors),
        "mae": stats.mae(errors),
        "t_bias": t_bias,
        "trend": trend_test,
        "grubbs": grubbs,
        "u_a": u_a,
        "u_b": u_b,
        "u_c": u_c,
        "expanded": expanded,
        "rel_u": expanded / prediction if expanded and prediction else None,
        "residuals": rows,
    }


def price_diagnostics(price_result: dict) -> dict:
    """价格回归的显著性 + 各国回测残差的随机/粗大误差。"""
    fit = price_result.get("fit", {})
    countries = []
    for country, stat in price_result["backtest"].items():
        errors = stat.get("errors") or []
        grubbs = stats.grubbs(errors) if len(errors) >= 3 else None
        bias = stats.mean(errors)
        s = stats.sd(errors)
        t_bias = None
        if s and s > 0 and errors:
            t_bias = stats.t_test(bias, s / math.sqrt(len(errors)), len(errors) - 1)
        countries.append(
            {
                "country": country,
                "n": len(errors),
                "bias": bias,
                "sd": s,
                "rmse": stats.rmse(errors),
                "mae": stat.get("mae"),
                "t_bias": t_bias,
                "grubbs": grubbs,
            }
        )
    return {"regression": fit.get("stats") or {}, "countries": countries}


def risk_assessment(items: list[dict], price_result: dict | None) -> dict:
    """把产量缺口概率与价格 12 个月方向合成供给风险等级（定性阈值）。

    items: [{"country", "points", "result", "chosen", "diagnostics"}]
    """
    forecast = (price_result or {}).get("forecast") or []
    last_prices = {}
    if price_result:
        last_prices = price_result["history"][-1]["countries"]
    step12 = forecast[-1] if len(forecast) >= 12 else (forecast[-1] if forecast else None)

    rows = []
    for item in items:
        diag = item.get("diagnostics")
        if not diag:
            continue
        pred_mt = diag["pred_mt"]
        mean5 = _mean5_at(item["points"], diag["target_year"])
        sigma = diag.get("rmse")
        gap_prob = None
        if sigma and mean5:
            z = (pred_mt * 1e6 - mean5) / sigma
            gap_prob = 1.0 - stats.normal_cdf(z)  # P(实际 < 五年均值)

        country = item["country"]
        price_change = None
        price_level = None
        relative_price_u = None
        if country in last_prices and step12 and country in step12["prices"]:
            first = last_prices[country]
            final = step12["prices"][country]
            if first:
                price_change = (final - first) / first * 100
                price_level = "高" if price_change > 2.0 else ("低" if price_change < -2.0 else "平")
            stat = price_result["backtest"].get(country, {})
            sd = stat.get("sd")
            if sd and final:
                relative_price_u = sd * math.sqrt(12) / final

        supply = None
        if gap_prob is not None:
            supply = "紧" if gap_prob > 0.55 else ("松" if gap_prob < 0.45 else "平")

        if supply == "紧" and price_level == "高":
            level = "高"
        elif supply == "松" and price_level == "低":
            level = "低"
        elif supply is None or price_level is None:
            level = "待补"
        else:
            level = "中"

        combined = None
        if relative_price_u is not None and diag.get("u_c") and pred_mt:
            combined = math.sqrt((diag["u_c"] / (pred_mt * 1e6)) ** 2 + relative_price_u ** 2)

        rows.append(
            {
                "country": country,
                "pred_mt": pred_mt,
                "mean5_mt": mean5 / 1e6 if mean5 else None,
                "gap_prob": gap_prob,
                "supply": supply,
                "price_change": price_change,
                "price_level": price_level,
                "level": level,
                "combined_u": combined,
            }
        )
    return {"rows": rows}


# --------------------------------------------------------------------------- 公式
FORMULAS = {
    "grubbs": (
        "Grubbs 统计量",
        "G = max|x<sub>i</sub> − x̄| / s，G &gt; G<sub>0.05,n</sub> 判为粗大误差并剔除",
    ),
    "bias": (
        "系统误差的 t 检验",
        "t = x̄ / (s/√n)，|t| &gt; t<sub>1−α/2,n−1</sub> 说明存在恒定系统偏差",
    ),
    "trend": (
        "残余误差的趋势检验",
        "e<sub>i</sub> = a·t<sub>i</sub> + b，对斜率 a 做 t 检验：|t<sub>a</sub>| &gt; t<sub>1−α/2,n−2</sub> 说明误差随年份漂移",
    ),
    "random": (
        "随机误差与标准差",
        "s = √(Σe<sub>i</sub>²/(n−1))，RMSE = √(Σe<sub>i</sub>²/n)，均值标准误 s/√n",
    ),
    "combine": (
        "误差合成",
        "u<sub>c</sub> = √(u<sub>1</sub>² + u<sub>2</sub>²)，相对形式 u<sub>c</sub>/y = √((u<sub>1</sub>/y<sub>1</sub>)² + (u<sub>2</sub>/y<sub>2</sub>)²)",
    ),
    "uncertainty": (
        "测量不确定度评定",
        "A 类 u<sub>A</sub> = s；B 类 u<sub>B</sub> = a/√3；合成 u<sub>c</sub> = √(u<sub>A</sub>² + u<sub>B</sub>²)；扩展 U = k·u<sub>c</sub>（k = 2）",
    ),
    "ftest": (
        "回归显著性 F 检验",
        "F = (R²/(k−1)) / ((1−R²)/(n−k))，p &lt; 0.05 说明回归整体显著",
    ),
    "ttest": (
        "回归系数 t 检验",
        "t<sub>j</sub> = β̂<sub>j</sub> / se(β̂<sub>j</sub>)，|t<sub>j</sub>| &gt; t<sub>1−α/2,n−k</sub> 说明该系数显著",
    ),
    "risk": (
        "缺口概率",
        "P(产量 &lt; 五年均值) = Φ((五年均值 − 预测值)/σ)，σ 取回测 RMSE；再与价格方向合成风险等级",
    ),
}
