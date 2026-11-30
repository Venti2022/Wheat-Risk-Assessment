# 三国小麦产量与价格预测系统（源码）

《误差理论与数据处理》课程设计 · 程序设计部分。
Windows 桌面程序：本地账户登录/注册，每个账户的数据只保存在本机、互不可见；
主界面展示三国产量模型对比、2025/26 预测与核验、出口单价 12 步预测、回测误差与方法对照。

- 运行方式与数据位置见上级目录的 `运行说明.md`；
- 打包产物在 `..\发布\三国小麦预测系统\`；
- 运行数据在 `..\用户数据\`（由 `datadir.txt` 指定）。

当前版本 **v0.2**：账户体系 + 六页界面 + 内置结果展示 + 产量基准复算（15 年趋势 / 五年均值 / 对数趋势）+ CSV 导出。

## 开发运行

```powershell
python run.py
```

## 目录结构

```
源代码/
├─ run.py                 入口（--selftest / --selftest-gui 自检）
├─ datadir.txt            指向 ..\用户数据
├─ app/
│  ├─ config.py           路径与常量（datadir.txt → 用户数据）
│  ├─ core/
│  │  ├─ db.py            SQLite 建表与连接
│  │  └─ auth.py          注册/登录/改密/日志（PBKDF2-HMAC-SHA256）
│  ├─ data/
│  │  └─ model_summary.json   内置建模结果（tools/build_data.py 生成）
│  └─ ui/
│     ├─ theme.py         配色与 QSS
│     ├─ icons.py         代码绘制的图标（无外部图片依赖）
│     ├─ widgets.py       无边框窗口、卡片、表格、折线图
│     ├─ login_window.py  登录/注册（记住账号存 prefs.json，不写注册表）
│     ├─ main_window.py   侧栏 + 页头 + 六个页面
│     ├─ controller.py    登录 ↔ 主窗口生命周期
│     └─ pages/           总览 / 产量 / 价格 / 误差 / 报告 / 设置
├─ tools/
│  ├─ build_data.py       从 xlsx + 面板生成 model_summary.json
│  ├─ shot.py             离屏渲染界面截图（..\截图）
│  ├─ smoke.py            无界面冒烟测试（16 项）
│  └─ make_icon.py        生成 assets/app.ico
└─ build_exe.ps1          一键打包（onedir）
```

## 测试与打包

```powershell
python run.py --selftest
python tools\smoke.py
.\build_exe.ps1
```

## 下一步

1. 产量页接入特征模型：双源 / 四源岭回归，复现采用模型的 0.30% / 0.67%；
2. 价格页接入递推计算与情景参数（基准价可调）；
3. 误差分析：补 F/t 检验、格罗布斯判别、A/B 类不确定度与误差合成；
4. 数据导出扩展：图表 PNG 与误差报告；
5. 账户设置：修改密码、清空本人记录。
