# Sculta for Blender

Sculta Studio 将本机 Sculta-Pipe 几何运算接入 Blender 视口。0.1.0 面向 Blender 5.3，最低版本为 Blender 5.2 LTS。

- 内置长方体、餐桌、储物柜、衣柜、书架和床架模板。家具由具名独立部件组成，尺寸以毫米输入。
- 后台计算与合并高频参数修改。同步通过模型 UUID 和部件 ID 找到原有 Blender 对象，尽可能保留材质、变换和修改器。
- 参数和源代码随 `.blend` 文件保存。模型支持冻结、恢复和 Geometry Nodes 后处理。
- 支持整模型 GLB、单部件 STEP、OBJ、STL、3MF、SVG，以及参数和设计参考部件清单。

## 安装和首次建模

1. 在 Blender 中选择 **编辑 → 偏好设置 → 获取扩展 → 从磁盘安装**，选中插件 ZIP。
2. 单独安装锁定的 Sculta `v0.4.6`。官方 Linux 发行包中的可执行文件名为 `forma-server`。在插件设置中指定文件路径。
3. 在三维视口按 **N**，切到 **Sculta 建模**，点击 **启动**。已有本机服务时可设置对应端口，再点击 **重新连接**。
4. 选择 **长方体** 并点击 **创建**。在 **参数** 中修改宽、深或高，视口会自动重建。

本机引擎默认地址为 `127.0.0.1:8080`。Linux x86_64 和 aarch64 可使用仓库提供的 SHA-256 校验安装脚本。Windows 与 macOS 可从锁定源码构建独立引擎。 [安装指南](docs/installation.md)

[开发路线](docs/roadmap.md) · [云端开发与自动验收](docs/cloud.md) · [使用指南](docs/user-guide.md) · [测试结果](docs/testing.md) · [已知限制](docs/known-issues.md) · [英文 README](README.md)
