# Codex 云端开发与验收

## 首次准备

在 Codex 的云端环境中连接 GitHub，选择 `eatfio/sculta-for-blender`，以 `main` 为起点。将以下命令放入环境的安装脚本，在仓库根目录执行。

```bash
bash scripts/cloud.sh setup
```

默认使用 Ubuntu 24.04 x86_64、Python 3.12（含 venv）、Git 和 apt。安装阶段需要访问 PyPI、openaipublic.blob.core.windows.net（分词表）、GitHub 发行文件、builder.blender.org 与 cdn.builder.blender.org。缺少 libSM 时还需访问 Ubuntu 软件源。首次安装会下载 Blender 5.3 稳定版及 Sculta 0.4.6 并校验 SHA-256。请预留数 GB 空间。

工具缓存在 `~/.cache/sculta-for-blender`，可用绝对路径 `SCULTA_TOOLS` 指定持久化目录。安装和验收应共用缓存路径及用户。也可在两个阶段都设置 `BLENDER_BIN` 和 `SCULTA_ENGINE` 指向预装的兼容程序。缓存缺失时重跑安装命令。开发时只需访问本地回环地址，无需 AI 密钥。

## 每次改动后

```bash
bash scripts/cloud.sh check
```

脚本运行 Ruff、单元与真实引擎测试、插件打包及校验、隔离配置安装、中文环境建模、导出、保存重开、计时及 CPU 渲染。测试使用空闲端口。跳过测试或缺少 Blender 完成标志会导致失败。每次输出到独立的 `artifacts/acceptance-*` 子目录。

有图形环境依赖时可运行 `SCULTA_WINDOW=1 bash scripts/cloud.sh check`。此模式需要 xvfb-run、xauth、ImageMagick 的 import 和支持 Blender 的 Mesa 软件渲染驱动。窗口测试通过 Blender 操作符创建物体，让应用自身调度定时器，核对宽度变化和 Sculta 侧栏，截取虚拟显示器并检查画面亮度分布。后台套件则主动轮询定时器。

## 查看 GitHub 结果

向分支推送或创建 PR 后，打开 [Test 工作流](https://github.com/eatfio/sculta-for-blender/actions/workflows/ci.yml)，选择本次提交。也可手动运行。Linux 5.3 的 cloud 任务执行窗口测试。其余 Blender 任务覆盖 Linux 5.2 和 Windows、macOS 的 5.2 与 5.3。另有跨平台 Python 测试。

在运行页面下载 `sculta-acceptance`，解压后查看以下文件。保留期为 14 天。失败时先看失败步骤和已有的 run.log。

| 文件 | 用途 |
| --- | --- |
| report.md、pytest.xml、run.log | 摘要、逐项结果和运行日志 |
| sculta-for-blender-v*.zip、SHA256SUMS | 安装包及文件校验和，安装时选择内层 ZIP |
| plate.blend、before.png、after.png | 示例场景及同机位改宽前后对照 |
| front.png、side.png、top.png、window.png | 三视图和 Blender 窗口截图 |
| geometry.json、benchmark.json | 毫米包围盒、各阶段耗时和连续编辑中位数 |
| tokens.json | 两份固定源码的 o200k_base 计数 |

[Sculta-Pipe](../tests/blender/plate.sculta) 和 [Blender Python](../tests/blender/plate.py) 分别创建底板与定位销，验收核对初始包围盒。随后修改脚本变量，将底板从 450 加宽到 600 毫米，检查定位销、零件标识与重开结果。图片检查使用前景覆盖率，具体外观仍需看图。Token 对照仅统计这两份源码，API 用量为 null。实际 AI 成本还需记录提示、图片、工具调用和重试。

## 给 Codex 的示例任务

> 阅读 AGENTS.md 和 docs/roadmap.md。为脚本变量增加一个可编辑的宽度控件，保留已有模型兼容性。补充回归测试，执行 bash scripts/cloud.sh check，并在 PR 中报告实际尺寸、测试结果及仍需人工验证的交互。

合并前在目标电脑安装产物，检查中文面板布局、鼠标拖动、撤销重做和真实场景流畅度。
