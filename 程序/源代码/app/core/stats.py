"""纯 Python 统计内核：t / F 分布、Grubbs 判别、线性回归与矩阵求逆。

程序不依赖 numpy / scipy，打包体积与离线运行都不受影响；这里的实现只覆盖
误差分析用得到的部分：双侧 t 临界值、F 检验 p 值、Grubbs 临界值表、OLS 回归
的系数标准误与显著性。

所有函数对「样本太少」都返回 None 而不是抛异常，界面据此显示「—」。
"""

from __future__ import annotations

import math

# --------------------------------------------------------------------------- 基础统计
def mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def variance(values: list[float], ddof: int = 1) -> float | None:
    n = len(values)
    if n - ddof <= 0:
        return None
    mu = sum(values) / n
    return sum((v - mu) ** 2 for v in values) / (n - ddof)


def sd(values: list[float], ddof: int = 1) -> float | None:
    var = variance(values, ddof)
    return math.sqrt(var) if var is not None else None


def rmse(errors: list[float]) -> float | None:
    return math.sqrt(sum(e * e for e in errors) / len(errors)) if errors else None


def mae(errors: list[float]) -> float | None:
    return sum(abs(e) for e in errors) / len(errors) if errors else None


def normal_cdf(z: float) -> float:
    """标准正态分布函数 Φ(z)。"""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


# --------------------------------------------------------------------------- 不完全 Beta
def _betacf(a: float, b: float, x: float) -> float:
    """不完全 Beta 函数的连分式（Numerical Recipes 6.4）。"""
    max_iter, eps, tiny = 200, 3.0e-14, 1.0e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        h *= d * c

        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def beta_inc(a: float, b: float, x: float) -> float:
    """正则化不完全 Beta 函数 I_x(a, b)。"""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    log_bt = (
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log(1.0 - x)
    )
    bt = math.exp(log_bt)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


# --------------------------------------------------------------------------- t 分布
def t_two_sided_p(t: float, df: float) -> float | None:
    """双侧 t 检验 p 值。"""
    if df <= 0:
        return None
    return beta_inc(df / 2.0, 0.5, df / (df + t * t))


def t_critical(alpha: float, df: float) -> float | None:
    """双侧临界值 t_{1-α/2, df}（二分法反解）。"""
    if df <= 0 or not 0.0 < alpha < 1.0:
        return None
    target = 1.0 - alpha / 2.0
    lo, hi = 0.0, 200.0
    for _ in range(120):
        mid = (lo + hi) / 2.0
        if t_two_sided_p(mid, df) is not None and t_two_sided_p(mid, df) > alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def t_test(value: float, se: float, df: float) -> dict | None:
    """单参数 t 检验：返回 t 值、双侧 p 值与是否显著（α = 0.05）。"""
    if se is None or se <= 0 or df <= 0:
        return None
    t = value / se
    p = t_two_sided_p(t, df)
    if p is None:
        return None
    return {"t": t, "p": p, "df": df}


# --------------------------------------------------------------------------- F 分布
def f_upper_p(f: float, d1: float, d2: float) -> float | None:
    """F 检验上尾 p 值 P(F > f)。"""
    if f <= 0 or d1 <= 0 or d2 <= 0:
        return None
    return beta_inc(d2 / 2.0, d1 / 2.0, d2 / (d2 + d1 * f))


def f_critical(alpha: float, d1: float, d2: float) -> float | None:
    """F 临界值 F_{1-α}(d1, d2)（二分法反解）。"""
    if d1 <= 0 or d2 <= 0 or not 0.0 < alpha < 1.0:
        return None
    lo, hi = 0.0, 1.0e7
    for _ in range(160):
        mid = (lo + hi) / 2.0
        p = f_upper_p(mid, d1, d2)
        if p is not None and p > alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


# --------------------------------------------------------------------------- 矩阵
def inverse(matrix: list[list[float]]) -> list[list[float]] | None:
    """高斯—约当消元求逆；奇异时返回 None。"""
    n = len(matrix)
    a = [row[:] + [1.0 if i == j else 0.0 for j in range(n)] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-12:
            return None
        a[col], a[pivot] = a[pivot], a[col]
        factor = a[col][col]
        a[col] = [value / factor for value in a[col]]
        for row in range(n):
            if row == col:
                continue
            ratio = a[row][col]
            if ratio:
                a[row] = [value - ratio * base for value, base in zip(a[row], a[col])]
    return [row[n:] for row in a]


# --------------------------------------------------------------------------- 线性回归
def linear_fit(xs: list[float], ys: list[float]) -> dict | None:
    """一元最小二乘：返回斜率、截距、标准误、R²、F 与残差标准差。"""
    n = len(xs)
    if n < 3:
        return None
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return None
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    intercept = my - slope * mx
    residuals = [y - (slope * x + intercept) for x, y in zip(xs, ys)]
    sse = sum(e * e for e in residuals)
    sst = sum((y - my) ** 2 for y in ys)
    df = n - 2
    s = math.sqrt(sse / df) if df > 0 else None
    se_slope = s / math.sqrt(sxx) if s is not None else None
    se_intercept = (
        s * math.sqrt(1.0 / n + mx * mx / sxx) if s is not None else None
    )
    r2 = 1.0 - sse / sst if sst > 0 else None
    f_value = (r2 / (1.0 - r2) * df) if r2 is not None and r2 < 1.0 and df > 0 else None
    return {
        "n": n,
        "slope": slope,
        "intercept": intercept,
        "se_slope": se_slope,
        "se_intercept": se_intercept,
        "df": df,
        "s": s,
        "r2": r2,
        "f": f_value,
        "p_f": f_upper_p(f_value, 1, df) if f_value is not None else None,
        "residuals": residuals,
    }


def t_slope(fit: dict) -> dict | None:
    if not fit or fit.get("se_slope") in (None, 0):
        return None
    return t_test(fit["slope"], fit["se_slope"], fit["df"])


# --------------------------------------------------------------------------- Grubbs
# 双侧 α = 0.05 的 Grubbs 临界值表（n = 3…40）
_GRUBBS_05 = {
    3: 1.154, 4: 1.481, 5: 1.715, 6: 1.887, 7: 2.020, 8: 2.126, 9: 2.215,
    10: 2.290, 11: 2.355, 12: 2.412, 13: 2.462, 14: 2.507, 15: 2.549,
    16: 2.585, 17: 2.620, 18: 2.651, 19: 2.681, 20: 2.709, 21: 2.733,
    22: 2.758, 23: 2.781, 24: 2.802, 25: 2.822, 26: 2.841, 27: 2.859,
    28: 2.876, 29: 2.893, 30: 2.908, 31: 2.924, 32: 2.938, 33: 2.952,
    34: 2.965, 35: 2.979, 36: 2.991, 37: 3.003, 38: 3.014, 39: 3.025,
    40: 3.036,
}


def grubbs_critical(n: int, alpha: float = 0.05) -> float | None:
    """Grubbs 临界值：n ≤ 40 查表，更大样本用 t 近似。"""
    if n < 3:
        return None
    if alpha == 0.05 and n in _GRUBBS_05:
        return _GRUBBS_05[n]
    t = t_critical(alpha / n, n - 2)
    if t is None:
        return None
    return (n - 1) / math.sqrt(n) * math.sqrt(t * t / (n - 2 + t * t))


def grubbs(values: list[float], alpha: float = 0.05) -> dict | None:
    """对一组数做 Grubbs 检验，返回最大值点的 G、临界值与是否判为粗大误差。

    只报「最极端」的一个点，符合课程里逐次剔除的用法；界面列出年份与残差即可。
    """
    n = len(values)
    if n < 3:
        return None
    mu = sum(values) / n
    s = sd(values)
    if s is None or s <= 0:
        return None
    index = max(range(n), key=lambda i: abs(values[i] - mu))
    g = abs(values[index] - mu) / s
    critical = grubbs_critical(n, alpha)
    return {
        "index": index,
        "value": values[index],
        "mean": mu,
        "sd": s,
        "g": g,
        "critical": critical,
        "outlier": critical is not None and g > critical,
        "n": n,
        "alpha": alpha,
    }


# --------------------------------------------------------------------------- 显示
def p_text(p: float | None) -> str:
    if p is None:
        return "—"
    if p < 0.001:
        return "＜0.001"
    return f"{p:.3f}"


def stars(p: float | None) -> str:
    if p is None:
        return ""
    if p < 0.01:
        return "**"
    if p < 0.05:
        return "*"
    return ""


def fmt(value: float | None, digits: int = 2, signed: bool = False) -> str:
    if value is None:
        return "—"
    return f"{value:+.{digits}f}" if signed else f"{value:.{digits}f}"
