"""全局常量与路径。

数据落盘策略（优先级从高到低，全部指向本项目目录，不写 C 盘）：
1. 环境变量 WHEATAPP_DATA 指定的目录（调试 / 演示用）；
2. 程序目录下 `datadir.txt` 第一行指定的目录（支持相对路径，相对程序目录解析）；
3. 程序目录下的 `用户数据` 目录。

`datadir.txt` 让发布版（发布\\三国小麦预测系统）与源码版（源代码）共用同一份
`大作业汇报\\程序\\用户数据`，整个项目拷走也能继续用。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "WheatForecast"
APP_TITLE = "三国小麦产量与价格预测系统"
APP_SUBTITLE = "误差理论与数据处理 · 课程设计"
APP_VERSION = "0.5.0"
ORG = "BJUT"
COURSE = "误差理论与数据处理"

DATA_DIR_NAME = "用户数据"
_DATA_ROOT: Path | None = None


def app_dir() -> Path:
    """程序所在目录（打包后为 exe 目录，开发时为源码根目录）。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource_path(*parts: str) -> Path:
    """只读资源路径（打包后位于 PyInstaller 的资源目录）。"""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", app_dir()))
    else:
        base = app_dir()
    return base.joinpath(*parts)


def configured_data_dir() -> Path | None:
    """读取 datadir.txt；没有配置或内容为空时返回 None。"""
    marker = app_dir() / "datadir.txt"
    try:
        text = marker.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not text:
        return None
    path = Path(text).expanduser()
    if not path.is_absolute():
        path = app_dir() / path
    return path.resolve()


def _ensure_writable(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    probe = path / ".write_probe"
    try:
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        raise RuntimeError(
            f"数据目录不可写：{path}\n请检查程序目录下 datadir.txt 指向的位置。"
        ) from exc
    return path


def data_root() -> Path:
    """可写的本地数据根目录（整个程序的数据都放在这里）。"""
    global _DATA_ROOT
    if _DATA_ROOT is not None:
        return _DATA_ROOT

    env = os.environ.get("WHEATAPP_DATA")
    if env:
        _DATA_ROOT = _ensure_writable(Path(env).expanduser().resolve())
        return _DATA_ROOT

    _DATA_ROOT = _ensure_writable(configured_data_dir() or (app_dir() / DATA_DIR_NAME))
    return _DATA_ROOT


def prefs_path() -> Path:
    """界面偏好（记住的账号等）与数据放在一起，不写注册表。"""
    return data_root() / "prefs.json"


def user_dir(user_id: int) -> Path:
    """每个账户独占的工作目录：导入的数据、导出结果都放这里。"""
    path = data_root() / "users" / f"u{user_id}"
    path.mkdir(parents=True, exist_ok=True)
    return path
