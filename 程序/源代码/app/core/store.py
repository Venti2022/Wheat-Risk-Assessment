"""每个账户自己的数据：产量（按国家）与出口单价，导入、落盘、读取、模型选择。

程序不预设任何国家或年份：国家名来自文件名或 `国家` 列，能导入几个就算几个。
数据只存在 `用户数据/users/u<id>/datasets/` 下，数据库里只记元信息。
"""

from __future__ import annotations

import csv
import re
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from .. import config
from . import db

YEAR_KEYS = ("年份", "年", "目标市场年", "market_year", "year")
PROD_KEYS = ("产量_吨", "产量", "production_t", "production", "实际训练标签_吨")
VERIFY_KEYS = ("核验产量_吨", "核验产量", "实际产量_吨", "verify_t", "verify")
MEAN5_KEYS = ("五年均值_吨", "五年均值", "mean5_t")
CODE_KEYS = ("国家代码", "代码", "code", "country_code")
NAME_KEYS = ("国家", "country", "country_name")

MONTH_KEYS = ("月份", "月", "month", "date")
PRICE_KEYS = ("出口单价", "单价", "价格", "price", "出口单价_美元吨")
HRW_KEYS = ("基准价", "HRW", "hrw", "基准价_美元吨", "世界银行基准价")

_RESERVED = set(
    YEAR_KEYS + PROD_KEYS + VERIFY_KEYS + MEAN5_KEYS + CODE_KEYS + NAME_KEYS
)
_BAD_CHARS = re.compile(r'[\\/:*?"<>|]+')


class DatasetError(Exception):
    """导入失败时抛出的可读错误。"""


# --------------------------------------------------------------------------- 路径
def datasets_dir(user_id: int) -> Path:
    path = config.user_dir(user_id) / "datasets"
    path.mkdir(parents=True, exist_ok=True)
    return path


def dataset_path(user_id: int, name: str) -> Path:
    return datasets_dir(user_id) / f"{safe_name(name)}.csv"


def safe_name(name: str) -> str:
    cleaned = _BAD_CHARS.sub("_", (name or "").strip())
    return cleaned or "数据"


# --------------------------------------------------------------------------- 解析
def _pick(headers: list[str], keys: tuple[str, ...]) -> str | None:
    lowered = {h.lower(): h for h in headers}
    for key in keys:
        if key in headers:
            return key
        if key.lower() in lowered:
            return lowered[key.lower()]
    return None


def _number(text: str) -> float | None:
    text = (text or "").strip().replace(",", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _read_rows(path: Path) -> tuple[list[str], list[dict]]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            headers = [(name or "").strip() for name in (reader.fieldnames or [])]
            rows = [
                {(key or "").strip(): (value or "").strip() for key, value in row.items()}
                for row in reader
            ]
    except UnicodeDecodeError as exc:
        raise DatasetError("文件不是 UTF-8 编码，请另存为 CSV UTF-8 后再导入") from exc
    except OSError as exc:
        raise DatasetError(f"读不了这个文件：{exc}") from exc
    if not rows:
        raise DatasetError("文件里没有数据行")
    return headers, rows


def _first_text(rows: list[dict], keys: tuple[str, ...]) -> str:
    for row in rows[:5]:
        for key in keys:
            value = (row.get(key) or "").strip()
            if value:
                return value
    return ""


def _clean_country(value: str) -> str:
    name = (value or "").strip()
    for suffix in ("产量", "数据", "面板", "年度"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
    return name.strip()


def detect_country(filename: str, rows: list[dict]) -> str:
    """国家名优先取 `国家` / `国家代码` 列，其次用文件名（去掉“产量/数据”等后缀）。"""
    from_column = _first_text(rows, NAME_KEYS) or _first_text(rows, CODE_KEYS)
    if from_column:
        return _clean_country(from_column)
    return _clean_country(Path(filename).stem)


# --------------------------------------------------------------------------- 产量
def parse_production(path: Path) -> dict:
    headers, rows = _read_rows(path)
    year_key = _pick(headers, YEAR_KEYS)
    prod_key = _pick(headers, PROD_KEYS)
    if not year_key or not prod_key:
        raise DatasetError("缺少必需列：年份（或 year）与产量（产量_吨 / production）")

    verify_key = _pick(headers, VERIFY_KEYS)
    mean5_key = _pick(headers, MEAN5_KEYS)
    feature_keys = [h for h in headers if h and h not in _RESERVED]

    points: list[dict] = []
    for row in rows:
        try:
            year = int(float(row.get(year_key, "")))
        except (TypeError, ValueError):
            continue
        production = _number(row.get(prod_key, ""))
        verify = _number(row.get(verify_key, "")) if verify_key else None
        mean5 = _number(row.get(mean5_key, "")) if mean5_key else None
        features = {}
        for key in feature_keys:
            value = _number(row.get(key, ""))
            if value is not None:
                features[key] = value
        points.append(
            {
                "year": year,
                "production": production,
                "verify": verify,
                "mean5": mean5,
                "features": features,
            }
        )

    points.sort(key=lambda item: item["year"])
    labelled = [p for p in points if p["production"]]
    if len(labelled) < 8:
        raise DatasetError(f"有效产量只有 {len(labelled)} 年，至少要 8 年才能建模")

    return {
        "points": points,
        "features": feature_keys,
        "country": detect_country(path.name, rows),
    }


def _register_production(
    user_id: int, country: str, filename: str, rows: int
) -> None:
    with db.connect() as con:
        con.execute(
            "DELETE FROM datasets WHERE user_id = ? AND kind = 'production' AND name = ?",
            (user_id, country),
        )
        con.execute(
            "INSERT INTO datasets (user_id, name, kind, filename, rows, created_at)"
            " VALUES (?, ?, 'production', ?, ?, ?)",
            (
                user_id,
                country,
                filename,
                rows,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )


def import_production(user_id: int, source: Path) -> dict:
    parsed = parse_production(source)
    country = parsed["country"]
    if not country:
        raise DatasetError("认不出国家：请在文件名或「国家」列里写上国家名")

    target = dataset_path(user_id, country)
    if source.resolve() != target.resolve():
        shutil.copyfile(source, target)

    _register_production(user_id, country, target.name, len(parsed["points"]))

    return {
        "country": country,
        "rows": len(parsed["points"]),
        "year_min": parsed["points"][0]["year"],
        "year_max": parsed["points"][-1]["year"],
        "features": parsed["features"],
    }


def _num_text(value: float | None) -> str:
    if value is None:
        return ""
    return f"{value:.6f}".rstrip("0").rstrip(".")


def save_production(user_id: int, country: str, points: list[dict]) -> dict:
    """把界面里手填的年度产量存成 CSV，并登记到 datasets。"""
    name = _clean_country(country)
    if not name:
        raise DatasetError("请填一个国家和一份数据")
    cleaned = []
    for item in points:
        year = item.get("year")
        production = item.get("production")
        mean5 = item.get("mean5")
        if year is None or production is None:
            continue
        cleaned.append({"year": int(year), "production": production, "mean5": mean5})
    cleaned.sort(key=lambda item: item["year"])
    if len(cleaned) < 8:
        raise DatasetError(f"有效产量只有 {len(cleaned)} 年，至少要 8 年才能建模")

    target = dataset_path(user_id, name)
    has_mean5 = any(item["mean5"] is not None for item in cleaned)
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["年份", "产量_吨"] + (["五年均值_吨"] if has_mean5 else []))
        for item in cleaned:
            row = [item["year"], _num_text(item["production"])]
            if has_mean5:
                row.append(_num_text(item["mean5"]))
            writer.writerow(row)

    _register_production(user_id, name, target.name, len(cleaned))
    return {
        "country": name,
        "rows": len(cleaned),
        "year_min": cleaned[0]["year"],
        "year_max": cleaned[-1]["year"],
        "features": [],
    }


def list_production(user_id: int) -> dict[str, dict]:
    with db.connect() as con:
        rows = con.execute(
            "SELECT name, filename, rows, created_at FROM datasets"
            " WHERE user_id = ? AND kind = 'production' ORDER BY created_at",
            (user_id,),
        ).fetchall()
    return {
        row["name"]: {
            "rows": row["rows"],
            "filename": row["filename"],
            "created_at": row["created_at"],
        }
        for row in rows
    }


def load_production(user_id: int, country: str) -> list[dict]:
    path = dataset_path(user_id, country)
    if not path.exists():
        return []
    return parse_production(path)["points"]


def remove_production(user_id: int, country: str) -> None:
    with db.connect() as con:
        con.execute(
            "DELETE FROM datasets WHERE user_id = ? AND kind = 'production' AND name = ?",
            (user_id, country),
        )
        con.execute(
            "DELETE FROM model_choices WHERE user_id = ? AND code = ?", (user_id, country)
        )
    path = dataset_path(user_id, country)
    if path.exists():
        path.unlink()


# --------------------------------------------------------------------------- 模型选择
def get_choice(user_id: int, country: str) -> str | None:
    with db.connect() as con:
        row = con.execute(
            "SELECT model FROM model_choices WHERE user_id = ? AND code = ?",
            (user_id, country),
        ).fetchone()
    return row["model"] if row else None


def set_choice(user_id: int, country: str, model: str | None) -> None:
    with db.connect() as con:
        if model is None:
            con.execute(
                "DELETE FROM model_choices WHERE user_id = ? AND code = ?", (user_id, country)
            )
            return
        con.execute(
            "INSERT INTO model_choices (user_id, code, model, updated_at) VALUES (?, ?, ?, ?)"
            " ON CONFLICT(user_id, code) DO UPDATE SET model = excluded.model,"
            " updated_at = excluded.updated_at",
            (user_id, country, model, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )


# --------------------------------------------------------------------------- 价格
def _normalize_month(text: str) -> str | None:
    """把各种月份写法归一成 YYYY-MM：2023-01 / 2023/1 / 2023年1月 / 2023-01-01 / Excel 序列号。"""
    value = (text or "").strip()
    if not value:
        return None
    match = re.match(
        r"^(\d{4})\s*[-/.年]\s*(\d{1,2})\s*月?(?:\s*[-/.]\s*\d{1,2}\s*日?)?(?:\s+.*)?$",
        value,
    )
    if match:
        month = int(match.group(2))
        if 1 <= month <= 12:
            return f"{int(match.group(1)):04d}-{month:02d}"
        return None
    # Excel 把日期复制成数字（距 1899-12-30 的天数）
    if re.fullmatch(r"\d{5}(?:\.0+)?", value):
        try:
            day = datetime(1899, 12, 30) + timedelta(days=int(float(value)))
        except (ValueError, OverflowError):
            return None
        return f"{day.year:04d}-{day.month:02d}"
    return None


def _price_table(text: str) -> tuple[list[str], list[list[str]]]:
    """按行识别分隔符：制表符（Excel 复制）、英文/中文逗号、或空格。"""
    lines = [
        line
        for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        if line.strip()
    ]
    if not lines:
        raise DatasetError("文件里没有数据行")
    table: list[list[str]] = []
    for line in lines:
        if "\t" in line:
            cells = next(csv.reader([line], delimiter="\t"))
        elif "," in line or "，" in line:
            cells = next(csv.reader([line.replace("，", ",")]))
        else:
            cells = line.split()
        table.append([cell.strip() for cell in cells])
    return table[0], table[1:]


def parse_price(path: Path) -> dict:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DatasetError("文件不是 UTF-8 编码，请另存为 CSV UTF-8 后再导入") from exc
    except OSError as exc:
        raise DatasetError(f"读不了这个文件：{exc}") from exc
    headers, table_rows = _price_table(text)
    month_key = _pick(headers, MONTH_KEYS)
    price_key = _pick(headers, PRICE_KEYS)
    hrw_key = _pick(headers, HRW_KEYS)
    name_key = _pick(headers, NAME_KEYS + CODE_KEYS)
    if not month_key or not price_key:
        raise DatasetError("缺少必需列：月份（或 month）与出口单价（或 价格 / price）")
    if not name_key:
        raise DatasetError("缺少「国家」列：一份价格文件里可以放多个国家，用这一列区分")
    name_index = headers.index(name_key)

    rows: list[dict] = []
    for cells in table_rows:
        extra = len(cells) - len(headers)
        if extra > 0:
            # 空格分隔时国家名本身带空格（如 United States），把多出来的格子并回国家列
            cells = (
                cells[:name_index]
                + [" ".join(cells[name_index : name_index + extra + 1])]
                + cells[name_index + extra + 1 :]
            )
        rows.append(dict(zip(headers, cells)))

    data = {}
    for row in rows:
        month = _normalize_month(row.get(month_key, ""))
        if not month:
            continue
        country = _clean_country(row.get(name_key, ""))
        price = _number(row.get(price_key, ""))
        if not country or price is None:
            continue
        hrw = _number(row.get(hrw_key, "")) if hrw_key else None
        data.setdefault(month, {"month": month, "countries": {}, "hrw": None})
        data[month]["countries"][country] = price
        if hrw is not None:
            data[month]["hrw"] = hrw

    months = sorted(data)
    if len(months) < 18:
        hint = "；请检查月份列是否为 2023-01、2023/1、2023年1月 这类格式" if not months else ""
        raise DatasetError(
            f"只有 {len(months)} 个月的数据，至少需要 18 个月才能估计滞后回归{hint}"
        )
    if not any(item.get("hrw") for item in data.values()):
        raise DatasetError(
            "缺少「基准价」数据：回归式要用到上期世界银行 HRW 基准价 W（β₂·Wₜ₋₁），"
            "请补上「基准价」这一列并保证每个月都有数值"
        )

    countries = sorted({name for item in data.values() for name in item["countries"]})
    if len(countries) < 1:
        raise DatasetError("没有识别到任何国家：请加一列「国家」或在文件名里写国家名")

    return {
        "months": months,
        "countries": countries,
        "rows": [data[month] for month in months],
    }


def import_price(user_id: int, source: Path) -> dict:
    parsed = parse_price(source)
    target = dataset_path(user_id, "出口单价")
    if source.resolve() != target.resolve():
        shutil.copyfile(source, target)

    with db.connect() as con:
        con.execute(
            "DELETE FROM datasets WHERE user_id = ? AND kind = 'price'", (user_id,)
        )
        con.execute(
            "INSERT INTO datasets (user_id, name, kind, filename, rows, created_at)"
            " VALUES (?, ?, 'price', ?, ?, ?)",
            (
                user_id,
                "price",
                target.name,
                len(parsed["months"]),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
    return {
        "rows": len(parsed["months"]),
        "months": parsed["months"],
        "countries": parsed["countries"],
    }


def has_price(user_id: int) -> bool:
    with db.connect() as con:
        row = con.execute(
            "SELECT 1 FROM datasets WHERE user_id = ? AND kind = 'price' LIMIT 1", (user_id,)
        ).fetchone()
    return row is not None


def load_price(user_id: int) -> dict | None:
    path = dataset_path(user_id, "出口单价")
    if not path.exists():
        return None
    return parse_price(path)


def remove_price(user_id: int) -> None:
    with db.connect() as con:
        con.execute("DELETE FROM datasets WHERE user_id = ? AND kind = 'price'", (user_id,))
    path = dataset_path(user_id, "出口单价")
    if path.exists():
        path.unlink()


# --------------------------------------------------------------------------- 清空
def clear_user_data(user_id: int) -> dict:
    """删除本账户导入的数据、模型选择、导出文件与旧预测记录；账户本身保留。"""
    with db.connect() as con:
        datasets = con.execute(
            "SELECT name, kind FROM datasets WHERE user_id = ?", (user_id,)
        ).fetchall()
        con.execute("DELETE FROM datasets WHERE user_id = ?", (user_id,))
        con.execute("DELETE FROM model_choices WHERE user_id = ?", (user_id,))
        con.execute("DELETE FROM forecasts WHERE user_id = ?", (user_id,))
        con.execute("DELETE FROM activity WHERE user_id = ?", (user_id,))

    for row in datasets:
        name = "出口单价" if row["kind"] == "price" else row["name"]
        path = dataset_path(user_id, name)
        if path.exists():
            path.unlink()

    folder = config.user_dir(user_id) / "导出"
    removed_exports = 0
    if folder.exists():
        for path in folder.glob("*"):
            if path.is_file():
                path.unlink()
                removed_exports += 1

    return {"datasets": len(datasets), "exports": removed_exports}
