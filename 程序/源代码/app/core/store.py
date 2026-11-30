"""每个账户自己的产量数据：导入、落盘、读取、模型选择。

数据只存在 `用户数据/users/u<id>/datasets/` 下，数据库里只记元信息，
因此换账户看不到别人的数据，换机器把 `用户数据/` 拷走即可。
"""

from __future__ import annotations

import csv
import shutil
from datetime import datetime
from pathlib import Path

from .. import config
from . import db

COUNTRY_NAMES = {"CAN": "加拿大", "USA": "美国", "AUS": "澳大利亚"}
COUNTRY_ORDER = ("CAN", "USA", "AUS")

_ALIASES = {
    "can": "CAN",
    "canada": "CAN",
    "加拿大": "CAN",
    "usa": "USA",
    "us": "USA",
    "united states": "USA",
    "美国": "USA",
    "aus": "AUS",
    "australia": "AUS",
    "澳大利亚": "AUS",
}

YEAR_KEYS = ("年份", "年", "目标市场年", "market_year", "year")
PROD_KEYS = ("产量_吨", "产量", "production_t", "production", "实际训练标签_吨")
VERIFY_KEYS = ("核验产量_吨", "核验产量", "实际产量_吨", "verify_t", "verify")
MEAN5_KEYS = ("五年均值_吨", "五年均值", "mean5_t")
CODE_KEYS = ("国家代码", "代码", "code", "country_code")
NAME_KEYS = ("国家", "country", "country_name")

# 这些列不当作特征
_RESERVED = set(YEAR_KEYS + PROD_KEYS + VERIFY_KEYS + MEAN5_KEYS + CODE_KEYS + NAME_KEYS)


class DatasetError(Exception):
    """导入失败时抛出的可读错误。"""


# --------------------------------------------------------------------------- 路径
def datasets_dir(user_id: int) -> Path:
    path = config.user_dir(user_id) / "datasets"
    path.mkdir(parents=True, exist_ok=True)
    return path


def dataset_path(user_id: int, code: str) -> Path:
    return datasets_dir(user_id) / f"{code}.csv"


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


def detect_country(filename: str, rows: list[dict]) -> str | None:
    stem = Path(filename).stem.lower()
    for alias, code in _ALIASES.items():
        if alias in stem:
            return code
    for row in rows[:3]:
        for key in CODE_KEYS + NAME_KEYS:
            value = (row.get(key) or "").strip()
            code = _ALIASES.get(value.lower())
            if code:
                return code
    return None


def parse_csv(path: Path) -> dict:
    """把 CSV 解析成 {points, features, country}，格式不对时抛 DatasetError。"""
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


# --------------------------------------------------------------------------- 导入 / 读取
def import_dataset(user_id: int, source: Path, code: str | None = None) -> dict:
    parsed = parse_csv(source)
    code = code or parsed["country"]
    if code not in COUNTRY_NAMES:
        raise DatasetError("认不出是哪个国家，请在文件名里带上「加拿大 / 美国 / 澳大利亚」")

    target = dataset_path(user_id, code)
    if source.resolve() != target.resolve():
        shutil.copyfile(source, target)

    rows = len(parsed["points"])
    with db.connect() as con:
        con.execute(
            "DELETE FROM datasets WHERE user_id = ? AND kind = 'production' AND name = ?",
            (user_id, code),
        )
        con.execute(
            "INSERT INTO datasets (user_id, name, kind, filename, rows, created_at)"
            " VALUES (?, ?, 'production', ?, ?, ?)",
            (user_id, code, target.name, rows, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )

    return {
        "code": code,
        "rows": rows,
        "year_min": parsed["points"][0]["year"],
        "year_max": parsed["points"][-1]["year"],
        "features": parsed["features"],
    }


def list_datasets(user_id: int) -> dict[str, dict]:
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


def load_points(user_id: int, code: str) -> list[dict]:
    path = dataset_path(user_id, code)
    if not path.exists():
        return []
    return parse_csv(path)["points"]


def remove_dataset(user_id: int, code: str) -> None:
    with db.connect() as con:
        con.execute(
            "DELETE FROM datasets WHERE user_id = ? AND kind = 'production' AND name = ?",
            (user_id, code),
        )
        con.execute("DELETE FROM model_choices WHERE user_id = ? AND code = ?", (user_id, code))
    path = dataset_path(user_id, code)
    if path.exists():
        path.unlink()


# --------------------------------------------------------------------------- 模型选择
def get_choice(user_id: int, code: str) -> str | None:
    with db.connect() as con:
        row = con.execute(
            "SELECT model FROM model_choices WHERE user_id = ? AND code = ?", (user_id, code)
        ).fetchone()
    return row["model"] if row else None


def set_choice(user_id: int, code: str, model: str | None) -> None:
    with db.connect() as con:
        if model is None:
            con.execute("DELETE FROM model_choices WHERE user_id = ? AND code = ?", (user_id, code))
            return
        con.execute(
            "INSERT INTO model_choices (user_id, code, model, updated_at) VALUES (?, ?, ?, ?)"
            " ON CONFLICT(user_id, code) DO UPDATE SET model = excluded.model,"
            " updated_at = excluded.updated_at",
            (user_id, code, model, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
