"""离屏渲染界面截图，便于在没有显示器/不想弹窗时检查 UI。

用法：python tools/shot.py
输出：程序/截图/*.png

截图用演示账户（demo / 示例用户）与演示数据目录，避免把真实用户名和本机路径带进图片。
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
os.environ["WHEATAPP_SHOT"] = "1"

ROOT = Path(__file__).resolve().parent.parent
DEMO_DATA = ROOT.parent / "用户数据" / "截图演示"
shutil.rmtree(DEMO_DATA, ignore_errors=True)
DEMO_DATA.mkdir(parents=True, exist_ok=True)
os.environ["WHEATAPP_DATA"] = str(DEMO_DATA)

sys.path.insert(0, str(ROOT))

from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.core import auth, db, models, store  # noqa: E402
from app.ui.controller import load_summary  # noqa: E402
from app.ui.login_window import LoginWindow  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.theme import apply_theme  # noqa: E402


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont("Microsoft YaHei UI", 10))
    apply_theme(app)
    db.init_db()

    out = ROOT.parent / "截图"
    out.mkdir(exist_ok=True)

    def settle() -> None:
        for _ in range(3):
            app.processEvents()

    login = LoginWindow()
    login.show()
    settle()
    login.grab().save(str(out / "01_login.png"))

    login.login_user.setText("demo")
    login.login_pwd.setText("demo1234")
    login.show_register()
    settle()
    login.grab().save(str(out / "02_register.png"))

    try:
        auth.register("demo", "demo1234", "示例用户")
    except auth.AuthError:
        pass
    user = auth.login("demo", "demo1234")

    # 给演示账户导入示例数据，并采用美国那一栏的推荐模型
    samples = ROOT.parent / "示例数据"
    imported = []
    for name in ("加拿大", "美国", "澳大利亚"):
        path = samples / f"{name}.csv"
        if path.exists():
            imported.append(store.import_production(user["id"], path)["country"])
    price_sample = samples / "出口单价.csv"
    if price_sample.exists():
        store.import_price(user["id"], price_sample)
    # 每个国家都采用回测误差最小的模型，截图里就能看到「已采用」而不是「推荐」
    for name in imported:
        evaluation = models.evaluate(store.load_production(user["id"], name))
        if evaluation.get("best"):
            store.set_choice(user["id"], name, evaluation["best"])
    window = MainWindow(user, load_summary())
    if imported:
        page = window.pages["production"]
        page.country = "美国" if "美国" in imported else imported[0]
        page._refresh()
    window.show()
    settle()

    pages = ["overview", "production", "price", "errors", "report", "settings"]
    for index, key in enumerate(pages, start=3):
        window._select(key)
        settle()
        if key == "report":
            window.pages["report"]._export_price()
            settle()
        window.grab().save(str(out / f"{index:02d}_{key}.png"))
        print("saved", key)

    # 额外一张：展开一个模型的公式面板，截「模型行 + 公式卡」
    if imported:
        window._select("production")
        settle()
        page = window.pages["production"]
        page.expanded.add("trend15")
        page._refresh()
        settle()
        page.body.adjustSize()
        row = page.row_widgets.get("trend15")
        if row is not None:
            row.layout().activate()
            row.grab().save(str(out / "09_formula.png"))
            print("saved formula")

    print("done:", out)
    shutil.rmtree(DEMO_DATA, ignore_errors=True)


if __name__ == "__main__":
    main()
