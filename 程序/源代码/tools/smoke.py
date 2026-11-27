"""无界面冒烟测试：注册 → 登录 → 主窗口 → 退出登录 → 错误密码 → 账户隔离。

用法：python tools/smoke.py
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", r"C:\Windows\Fonts")

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT.parent / ".tmp" / "smoke"
shutil.rmtree(DATA_DIR, ignore_errors=True)
os.environ["WHEATAPP_DATA"] = str(DATA_DIR)
os.environ["WHEATAPP_SHOT"] = "1"

sys.path.insert(0, str(ROOT))

from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import config  # noqa: E402
from app.core import auth, db  # noqa: E402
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

    # 1) 注册 alice
    login.show_register()
    login.reg_user.setText("alice")
    login.reg_name.setText("爱丽丝")
    login.reg_pwd.setText("secret1")
    login.reg_pwd2.setText("secret1")
    login._do_register()
    pump()
    check("注册成功" in login.login_msg.text(), "注册成功后回到登录页并提示")

    # 2) 重复注册被拒绝
    login.show_register()
    login.reg_user.setText("alice")
    login.reg_pwd.setText("secret1")
    login.reg_pwd2.setText("secret1")
    login._do_register()
    pump()
    check("已被注册" in login.reg_msg.text(), "重复用户名被拒绝")

    # 3) 错误密码
    login.show_login()
    login.login_user.setText("alice")
    login.login_pwd.setText("wrong-pass")
    login._do_login()
    pump()
    check("不正确" in login.login_msg.text(), "错误密码被拒绝")
    check(controller.main is None, "错误密码不会创建主窗口")

    # 4) 正确登录
    login.login_pwd.setText("secret1")
    login._do_login()
    pump()
    check(controller.main is not None, "正确密码创建主窗口")
    check(not login.isVisible(), "登录窗口隐藏")
    alice = controller.main.user
    check(alice["username"] == "alice", "主窗口绑定当前账户")
    check("salt" not in alice and "pwd_hash" not in alice, "账户对象不含盐值/散列")
    check(config.user_dir(alice["id"]).exists(), "个人工作目录已创建")

    # 给 alice 写一条预测记录，稍后验证 bob 看不到
    with db.connect() as con:
        con.execute(
            "INSERT INTO forecasts (user_id, kind, title, payload, created_at)"
            " VALUES (?, 'production', '测试记录', '{}', '2026-11-27 12:00:00')",
            (alice["id"],),
        )

    # 5) 页面切换不报错
    for key in ("production", "price", "errors", "report", "settings", "overview"):
        controller.main._select(key)
        pump()
    check(True, "六个页面均可切换")

    # 6) 退出登录
    controller.main._logout()
    pump()
    check(controller.main is None and login.isVisible(), "退出登录回到登录窗口")

    # 7) 第二个账户：数据独立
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
    check(bob["id"] != alice["id"], "两个账户 id 不同")
    check(config.user_dir(alice["id"]) != config.user_dir(bob["id"]), "两个账户目录不同")

    with db.connect() as con:
        bob_rows = con.execute(
            "SELECT id FROM forecasts WHERE user_id = ?", (bob["id"],)
        ).fetchall()
        alice_rows = con.execute(
            "SELECT id FROM forecasts WHERE user_id = ?", (alice["id"],)
        ).fetchall()
    check(len(bob_rows) == 0, "bob 查不到 alice 的预测记录")
    check(len(alice_rows) == 1, "alice 的记录仍在")

    # 8) 数据库里没有明文口令
    db_bytes = Path(config.data_root(), "app.db").read_bytes()
    check(b"secret1" not in db_bytes and b"secret2" not in db_bytes, "数据库不存明文口令")

    print(f"\nALL PASSED ({PASSED} checks)")
    shutil.rmtree(DATA_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
