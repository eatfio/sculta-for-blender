## 2026-12-13 · 本机部署

已从 v0.1.0 bundle 恢复 main（23d3ab2），目标为 Blender 5.3 和本地 Sculta v0.4.6。

Blender 5.3.1 已校验 dist/sculta-for-blender-v0.1.0.zip。按 [安装指南](installation.md) 在 Windows x64 使用 Rust 1.100.1 和锁定提交 48d3a98 构建，将程序放在 local-engine/forma-server.exe。
在项目目录运行 python scripts/run_blender_tests.py --blender "<Blender路径>" --engine local-engine/forma-server.exe，结果 SCULTA HEADLESS PASSED。
已在当前 Blender 启用扩展、保存引擎路径并确认 127.0.0.1 端口 8080 连接到 0.4.6。移动项目后需重新选择引擎路径。

## 2026-12-13 · 简体中文界面

将面板、操作和材质预设改为中文，保留脚本及模型标识。

已将中文 ZIP 安装至 Blender 5.3.1，确认“Sculta 建模”侧栏、六种模板、脚本入口、尺寸字段和“本地引擎已连接”状态。uvx ruff check . 通过，指定 SCULTA_ENGINE 后 uv run --no-project --with pytest python -m pytest -q 共 27 项通过，scripts/run_blender_tests.py 通过。Windows 断线测试覆盖连接失败和请求超时。外部引擎原始诊断、用户脚本和数据标识保留原文。

## 2026-12-13 · 修复中文环境下创建模型卡住

中文节点名称导致按英文名查找着色器失败，定时器退出。改用节点类型并在中文环境下验证。
Ruff、27 项测试、中文 Blender 安装包测试均通过。当前窗口已更新，重建衣柜 18 件、储物柜 9 件，全部可见，队列清空，定时器正常。两个根物体原先都在原点，衣柜向左移 1.55 米以便查看。

## 2026-12-13 · 云端开发与验收

在现有安装包测试基础上增加 Linux 环境初始化、几何验收、可视化样例和代码 Token 对照。

Windows 5.3.1 隔离安装和渲染通过。Ubuntu 24.04 WSL 完整验收通过，27 项 pytest、五视图、场景重开及代码计数均运行。新增 GitHub Linux 窗口测试，检查真实定时器。命令见 [云端开发](cloud.md)。

首轮 GitHub Actions 的 10 个任务完成，人工检查发现窗口截图全黑。改用 X11 虚拟显示器截图，加入侧栏和像素检查。
