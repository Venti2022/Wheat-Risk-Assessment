"""无界面冒烟测试：账户 → 导入数据 → 建模 → 采用 → 导出 → 账户隔离。

用法：python tools/smoke.py
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")
DATA_DIR = tempfile.mkdtemp(prefix="wheat_smoke_")
os.environ["WHEATAPP_DATA"] = DATA_DIR
os.environ["WHEATAPP_SHOT"] = "1"

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT.parent / "示例数据"
sys.path.insert(0, str(ROOT))

from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import config  # noqa: E402
from app.core import auth, db, models, store  # noqa: E402
from app.ui.controller import AppController  # noqa: E402
from app.ui.theme import apply_theme  # noqa: E402

PASSED = 0


def check(condition: bool, message: str) -> None:
    global PASSED
    if not condition:
        raise AssertionError(message)
    PASSED += 1
    print(f"  ok  {message}")


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont("Microsoft YaHei UI", 10))
    apply_theme(app)
    db.init_db()

    controller = AppController(app)
    controller.start()
    login = controller.login

    def pump() -> None:
        for _ in range(3):
            app.processEvents()

    # 1) 注册与登录
    login.show_register()
    login.reg_user.setText("alice")
    login.reg_name.setText("爱丽丝")
    login.reg_pwd.setText("secret1")
    login.reg_pwd2.setText("secret1")
    login._do_register()
    pump()
    check("注册成功" in login.login_msg.text(), "注册成功后回到登录页并提示")

    login.show_register()
    login.reg_user.setText("alice")
    login.reg_pwd.setText("secret1")
    login.reg_pwd2.setText("secret1")
    login._do_register()
    pump()
    check("已被注册" in login.reg_msg.text(), "重复用户名被拒绝")

    login.show_login()
    login.login_user.setText("alice")
    login.login_pwd.setText("wrong-pass")
    login._do_login()
    pump()
    check("不正确" in login.login_msg.text(), "错误密码被拒绝")
    check(controller.main is None, "错误密码不会创建主窗口")

    login.login_pwd.setText("secret1")
    login._do_login()
    pump()
    check(controller.main is not None, "正确密码创建主窗口")
    alice = controller.main.user
    check("salt" not in alice and "pwd_hash" not in alice, "账户对象不含盐值/散列")

    # 2) 新账户没有任何国家数据
    check(store.list_datasets(alice["id"]) == {}, "新账户默认没有产量数据")
    page = controller.main.pages["production"]
    check(page.empty_card.isVisible() or not page.data_box.isVisible(), "产量页显示空状态")

    # 3) 导入三个示例文件
    codes = []
    for name in ("加拿大", "美国", "澳大利亚"):
        path = SAMPLES / f"{name}.csv"
        info = store.import_dataset(alice["id"], path)
        codes.append(info["code"])
    datasets = store.list_datasets(alice["id"])
    check(len(datasets) == 3, "三国数据都已导入")
    check(store.dataset_path(alice["id"], "CAN").exists(), "数据文件落在本账户 datasets 目录")

    # 4) 建模与采用
    points = store.load_points(alice["id"], "USA")
    result = models.evaluate(points)
    check(result["best"] is not None, "美国数据能算出推荐模型")
    check(len(result["results"]) >= 6, "候选模型至少 6 个")
    store.set_choice(alice["id"], "USA", result["best"])
    check(store.get_choice(alice["id"], "USA") == result["best"], "采用结果写入数据库")

    page.reload()
    page.code = "USA"
    page.country_box.setCurrentIndex(page.country_box.findData("USA"))
    pump()
    check("Mt" in page.kpi_pred.value_label.text(), "产量页显示采用模型的预测值")

    # 5) 导出产量选型
    report = controller.main.pages["report"]
    report._export_production()
    pump()
    check("已导出" in report.status.text(), "产量选型 CSV 导出成功")

    # 6) 账户隔离
    controller.main._logout()
    pump()
    login.show_register()
    login.reg_user.setText("bob")
    login.reg_name.setText("鲍勃")
    login.reg_pwd.setText("secret2")
    login.reg_pwd2.setText("secret2")
    login._do_register()
    login.login_user.setText("bob")
    login.login_pwd.setText("secret2")
    login._do_login()
    pump()
    bob = controller.main.user
    check(store.list_datasets(bob["id"]) == {}, "bob 看不到 alice 导入的数据")
    check(store.get_choice(bob["id"], "USA") is None, "bob 没有 alice 的模型选择")
    check(store.dataset_path(alice["id"], "USA").exists(), "alice 的数据文件仍在")

    # 7) 移除数据
    store.remove_dataset(alice["id"], "CAN")
    check(not store.dataset_path(alice["id"], "CAN").exists(), "移除后文件被删除")
    check("CAN" not in store.list_datasets(alice["id"]), "移除后数据库记录被删除")
    check(store.get_choice(alice["id"], "CAN") is None, "移除后模型选择被清空")

    # 8) 数据库不存明文口令
    db_bytes = Path(config.data_root(), "app.db").read_bytes()
    check(b"secret1" not in db_bytes and b"secret2" not in db_bytes, "数据库不存明文口令")

    print(f"\nALL PASSED ({PASSED} checks)")
    shutil.rmtree(DATA_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
