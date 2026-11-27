"""生成程序图标（assets/app.ico 与 assets/app.png）。

用法：python tools/make_icon.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402
from PIL import Image  # noqa: E402

from app.ui.icons import app_pixmap  # noqa: E402


def main() -> None:
    QApplication(sys.argv)
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)

    png = assets / "app.png"
    app_pixmap(256).save(str(png))

    image = Image.open(png).convert("RGBA")
    ico = assets / "app.ico"
    image.save(
        ico,
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print("wrote", png, png.stat().st_size, "bytes")
    print("wrote", ico, ico.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
