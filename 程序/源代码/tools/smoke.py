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
from app.core import auth, db, diagnostics, models, report_charts, stats, store  # noqa: E402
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

    # 2) 新账户没有任何数据
    check(store.list_production(alice["id"]) == {}, "新账户默认没有产量数据")
    check(not store.has_price(alice["id"]), "新账户默认没有价格数据")
    page = controller.main.pages["production"]
    check(page.empty_card.isVisible() or not page.data_box.isVisible(), "产量页显示空状态")
    price_page = controller.main.pages["price"]
    check(
        price_page.empty_card.isVisible() or not price_page.data_box.isVisible(),
        "价格页显示空状态",
    )

    # 3) 导入三个示例文件
    imported = []
    for name in ("加拿大", "美国", "澳大利亚"):
        path = SAMPLES / f"{name}.csv"
        info = store.import_production(alice["id"], path)
        imported.append(info["country"])
    datasets = store.list_production(alice["id"])
    check(len(datasets) == 3, "三国数据都已导入")
    check(imported == ["加拿大", "美国", "澳大利亚"], "国家名从文件里识别")
    check(store.dataset_path(alice["id"], "美国").exists(), "数据文件落在本账户 datasets 目录")

    # 4) 建模与采用
    points = store.load_production(alice["id"], "美国")
    result = models.evaluate(points)
    check(result["best"] is not None, "美国数据能算出推荐模型")
    check(len(result["results"]) >= 6, "候选模型至少 6 个")
    check(result["target_year"] == 2026, "目标年是数据最后一年 +1")
    store.set_choice(alice["id"], "美国", result["best"])
    check(store.get_choice(alice["id"], "美国") == result["best"], "采用结果写入数据库")

    page.reload()
    page.country = "美国"
    page._refresh()
    pump()
    check("Mt" in page.kpi_pred.value_label.text(), "产量页显示采用模型的预测值")
    check("2026" in page.kpi_pred.caption_label.text(), "产量页 KPI 标明 2026 年")

    # 4b) 价格导入与回归
    price_info = store.import_price(alice["id"], SAMPLES / "出口单价.csv")
    check(store.has_price(alice["id"]), "价格数据导入成功")
    check(len(price_info["countries"]) == 3, "价格文件里的三国都识别出来")
    parsed = store.load_price(alice["id"])
    price_result = models.evaluate_price(parsed)
    check(abs(price_result["fit"]["beta1"] - 0.8376) < 0.01, "共用斜率 β₁ 复现")
    check(len(price_result["forecast"]) == 12, "递推 12 步")
    check(
        max(v["mae"] for v in price_result["backtest"].values()) < 10,
        "回测 MAE 在合理范围",
    )

    # 4c) 统计内核与误差诊断
    check(abs(stats.t_critical(0.05, 10) - 2.228) < 0.01, "t 临界值复现课程表值")
    check(abs(stats.f_critical(0.05, 1, 10) - 4.965) < 0.02, "F 临界值复现")
    check(stats.grubbs_critical(40) == 3.036, "Grubbs 临界值查表")
    detail = models.model_detail(result["best"], points, result["target_year"])
    check(detail is not None and "ŷ" in detail["symbolic"], "推荐模型给出符号公式")
    check("Mt" in detail["fitted"], "公式代入本账户拟合系数")
    diag = diagnostics.production_diagnostics(
        points, result, store.get_choice(alice["id"], "美国") or result["best"]
    )
    check(diag is not None and diag["n"] > 5, "产量回测残差可诊断")
    check(diag["t_bias"] is not None and diag["u_c"] > 0, "偏差 t 检验与不确定度可算")
    regression = price_result["fit"].get("stats") or {}
    check(regression.get("r2", 0) > 0.9, "价格回归 R² 可算")
    check(len(regression.get("params", [])) == 5, "回归系数逐个给出标准误与 t")

    risk = diagnostics.risk_assessment(
        [
            {
                "country": name,
                "points": store.load_production(alice["id"], name),
                "result": models.evaluate(store.load_production(alice["id"], name)),
                "chosen": store.get_choice(alice["id"], name),
                "diagnostics": diag,
            }
            for name in ("美国",)
        ],
        price_result,
    )
    check(risk["rows"] and risk["rows"][0]["level"] in ("高", "中", "低"), "供给风险等级可算")

    formula_widget = page._formula_detail("trend15")
    check(formula_widget is not None, "产量页可展开模型公式卡片")
    errors_page = controller.main.pages["errors"]
    errors_page.reload()
    pump()
    check(len(errors_page.items) >= 3, "误差分析页读入三国数据")
    check(bool(errors_page.risk["rows"]), "误差分析页给出供给风险表")
    check(errors_page.price_diag is not None, "误差分析页读到价格回归")

    # 5) 导出产量选型与价格预测
    report = controller.main.pages["report"]
    report._export_production()
    pump()
    check("已导出" in report.status.text(), "产量选型 CSV 导出成功")
    report._export_price()
    pump()
    check("已导出" in report.status.text(), "价格预测 CSV 导出成功")
    check(hasattr(report, "_generate_report"), "数据导出页有分析报告入口")

    # 5b) 手动录入与 PDF 报告
    manual = store.save_production(
        alice["id"],
        "测试国",
        [
            {"year": 2010 + index, "production": 30e6 + index * 0.6e6, "mean5": None}
            for index in range(10)
        ],
    )
    check(manual["country"] == "测试国", "手动录入能新建国家")
    check("测试国" in store.list_production(alice["id"]), "手动录入写进数据集")
    check(store.dataset_path(alice["id"], "测试国").exists(), "手动录入落到本账户目录")

    # 5c) 对话框路径：点「保存并计算」后应 accept，页面要真的保存并重算
    from PySide6.QtWidgets import QDialog, QTableWidgetItem

    from app.ui.dialogs import ManualProductionDialog

    def fill_dialog(dialog: ManualProductionDialog, name: str) -> None:
        dialog.name_edit.setText(name)
        for row in range(9):
            dialog.table.setItem(row, 0, QTableWidgetItem(str(2014 + row)))
            dialog.table.setItem(row, 1, QTableWidgetItem(str(35_000_000 + row * 400_000)))

    dialog = ManualProductionDialog(None, "")
    fill_dialog(dialog, "对话框国")
    dialog._on_save()
    check(dialog.result() == QDialog.DialogCode.Accepted, "产量手动录入点保存会确认关闭")

    original_exec = ManualProductionDialog.exec

    def fake_exec(self):
        fill_dialog(self, "对话框国")
        self._on_save()
        return self.result()

    ManualProductionDialog.exec = fake_exec
    try:
        production_page = controller.main.pages["production"]
        production_page._manual()
    finally:
        ManualProductionDialog.exec = original_exec
    check("对话框国" in store.list_production(alice["id"]), "手动录入经对话框保存到数据集")
    check(
        production_page.country == "对话框国"
        and production_page._result().get("best") is not None,
        "保存后页面立即重新计算模型",
    )

    price_page = controller.main.pages["price"]
    saved_result = price_page.result
    price_page.result = {
        "fit": {
            "beta1": 0.5,
            "beta2": 0.1,
            "intercepts": {"美国": 1.0},
            "stats": {
                "n": 24, "r2": 1.0, "adj_r2": 1.0, "f": None, "p_f": None, "s": 0.0, "params": [],
            },
        },
        "backtest": {"美国": {"n": 5, "mae": 0.0, "rmse": 0.0, "half": 0.0}},
        "countries": ["美国"],
        "history": [],
        "forecast": [],
        "intervals": [],
        "months": [],
    }
    try:
        price_page._render_formula(["美国"])
        degenerate_ok = True
    except Exception:
        degenerate_ok = False
    finally:
        price_page.result = saved_result
    check(degenerate_ok, "R²=1（F 无定义）时回归说明不崩溃")

    # 5d) 价格手动录入：从 Excel 复制来的制表符 / 空格 / 中文日期都能识别
    from app.ui.dialogs import ManualPriceDialog
    import tempfile as _tempfile

    fmt_dir = Path(_tempfile.mkdtemp(prefix="price_fmt_"))
    tab_rows = ["月份\t国家\t出口单价\t基准价"]
    for i in range(20):
        year, month = 2023 + (i + 5) // 12, (i + 5) % 12 + 1
        tab_rows.append(f"{year}/{month}/1\t美国\t{250 + month + i * 0.5}\t{300 + i % 5}")
    tab_file = fmt_dir / "tabs.csv"
    tab_file.write_text("\n".join(tab_rows), encoding="utf-8-sig")
    check(len(store.parse_price(tab_file)["months"]) == 20, "价格粘贴：制表符+斜杠日期可识别")

    space_rows = ["月份 国家 出口单价 基准价"]
    for i in range(20):
        year, month = 2023 + (i + 5) // 12, (i + 5) % 12 + 1
        space_rows.append(f"{year}年{month}月 美国 {250 + month + i * 0.5} {300 + i % 5}")
    space_file = fmt_dir / "spaces.csv"
    space_file.write_text("\n".join(space_rows), encoding="utf-8")
    check(len(store.parse_price(space_file)["months"]) == 20, "价格粘贴：空格+中文日期可识别")

    original_price_exec = ManualPriceDialog.exec

    def fake_price_exec(self):
        self.edit.setPlainText("\n".join(tab_rows))
        self._on_save()
        return self.result()

    ManualPriceDialog.exec = fake_price_exec
    try:
        price_page._manual()
    finally:
        ManualPriceDialog.exec = original_price_exec
    check(
        price_page.result is not None and len(price_page.result["months"]) == 20,
        "价格手动粘贴保存后立即重新拟合",
    )
    store.import_price(alice["id"], SAMPLES / "出口单价.csv")
    price_page._refresh()

    from app.core import report as core_report

    production = []
    for country in store.list_production(alice["id"]):
        points = store.load_production(alice["id"], country)
        result = models.evaluate(points)
        chosen = store.get_choice(alice["id"], country)
        production.append(
            {
                "country": country,
                "rows": len(points),
                "year_min": points[0]["year"],
                "year_max": points[-1]["year"],
                "result": result,
                "chosen": chosen,
                "chosen_label": None,
                "points": points,
            }
        )
    charts = {
        "chart_price.png": report_charts.price_chart(price_result),
        "chart_residual.png": report_charts.residual_chart(production),
    }
    names = {"price": "chart_price.png", "residual": "chart_residual.png"}
    for index, item in enumerate(production):
        name = f"chart_prod_{index}.png"
        charts[name] = report_charts.production_chart(
            item["points"], item["result"], item["chosen"]
        )
        names[f"prod:{item['country']}"] = name
    check(not charts["chart_price.png"].isNull(), "报告价格图可生成")
    check(all(not image.isNull() for image in charts.values()), "报告插图全部生成")
    html_text = core_report.build_html(alice, production, price_result, chart_names=names)
    pdf_path = core_report.report_path(alice["id"])
    core_report.render_pdf(html_text, pdf_path, charts)
    check(pdf_path.exists() and pdf_path.stat().st_size > 50000, "带图分析报告 PDF 生成")
    store.remove_production(alice["id"], "测试国")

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
    check(store.list_production(bob["id"]) == {}, "bob 看不到 alice 导入的数据")
    check(not store.has_price(bob["id"]), "bob 看不到 alice 的价格数据")
    check(store.get_choice(bob["id"], "美国") is None, "bob 没有 alice 的模型选择")
    check(store.dataset_path(alice["id"], "美国").exists(), "alice 的数据文件仍在")

    # 7) 移除数据
    store.remove_production(alice["id"], "加拿大")
    check(not store.dataset_path(alice["id"], "加拿大").exists(), "移除后文件被删除")
    check("加拿大" not in store.list_production(alice["id"]), "移除后数据库记录被删除")
    check(store.get_choice(alice["id"], "加拿大") is None, "移除后模型选择被清空")
    store.remove_price(alice["id"])
    check(not store.has_price(alice["id"]), "移除后价格数据被清空")

    # 8) 数据库不存明文口令
    db_bytes = Path(config.data_root(), "app.db").read_bytes()
    check(b"secret1" not in db_bytes and b"secret2" not in db_bytes, "数据库不存明文口令")

    # 8b) 修改密码
    try:
        auth.change_password(bob["id"], "wrong-pass", "secret3")
        rejected = False
    except auth.AuthError:
        rejected = True
    check(rejected, "原密码不对时拒绝改密")
    auth.change_password(bob["id"], "secret2", "secret3")
    check(auth.login("bob", "secret3")["username"] == "bob", "改密后新密码可以登录")

    # 9) 清空本账户数据
    store.import_production(alice["id"], SAMPLES / "美国.csv")
    info = store.clear_user_data(alice["id"])
    check(info["datasets"] >= 1, "清空接口返回删掉的数据份数")
    check(store.list_production(alice["id"]) == {}, "清空后没有产量数据")
    check(not store.has_price(alice["id"]), "清空后没有价格数据")
    check(not store.dataset_path(alice["id"], "美国").exists(), "清空后数据文件被删除")
    check(store.get_choice(alice["id"], "美国") is None, "清空后模型选择被删除")

    settings = controller.main.pages["settings"]
    check(settings.clear_btn.isEnabled(), "设置页的清空按钮可用")

    print(f"\nALL PASSED ({PASSED} checks)")
    shutil.rmtree(DATA_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
