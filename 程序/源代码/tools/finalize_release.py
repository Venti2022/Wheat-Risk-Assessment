"""把 PyInstaller 的 ASCII 产物改成中文名，并写入 datadir.txt。

用法：python tools/finalize_release.py <dist_dir>
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

TARGET = "三国小麦预测系统"
EXE = "三国小麦预测系统.exe"


def main() -> None:
    dist = Path(sys.argv[1] if len(sys.argv) > 1 else "dist")
    source = dist / "WheatForecast"
    if not source.exists():
        raise SystemExit(f"没有找到构建产物：{source}")

    target = dist / TARGET
    if target.exists():
        shutil.rmtree(target)
    os.replace(source, target)

    built = target / "WheatForecast.exe"
    if built.exists():
        built.replace(target / EXE)

    (target / "datadir.txt").write_text(
        "..\\..\\用户数据\n", encoding="utf-8", newline="\n"
    )
    print("release:", target)


if __name__ == "__main__":
    main()
