# Sculta for Blender

Sculta Studio brings local Sculta-Pipe modeling into the Blender viewport. Version 0.1.0 targets Blender 5.3 and Blender 5.2 LTS.

- Create and edit a Box, Dining Table, Storage Cabinet, Wardrobe, Bookshelf or Bed Frame.
- Rebuild dimension changes in the background. Matching parts retain their Blender object, transforms, materials and modifiers.
- Keep parameters and Sculta-Pipe source in the `.blend` file. Freeze geometry for mesh editing or add a Geometry Nodes modifier to the parametric base mesh.
- Export a named multi-part GLB, an individual STEP, OBJ, STL, 3MF or SVG, and a design-reference parts list.

## Install

1. Download the extension ZIP and select **Edit → Preferences → Get Extensions → Install from Disk**.
2. Install Sculta `v0.4.6` separately. The official executable for this release is named `forma-server`.
3. In the extension preferences, select the engine executable or put it on your PATH. Open **3D Viewport → N → Sculta** and click **Start**. For an independently running loopback engine, choose its port and click **Reconnect**.
4. Choose **Box** and click **Create**. Edit its dimensions in **Parameters**. Furniture dimensions are entered in millimetres.

The process listens on `127.0.0.1:8080` by default. Windows and macOS users can build the pinned Rust source or connect to a compatible local binary. Linux x86_64 and aarch64 users can use the checksum-pinned installer. [Installation](docs/installation.md)

[简体中文](README.zh-CN.md) · [Roadmap (中文)](docs/roadmap.md) · [Cloud development & acceptance (中文)](docs/cloud.md) · [User guide](docs/user-guide.md) · [Testing](docs/testing.md) · [Limitations](docs/known-issues.md) · [Architecture](docs/architecture.md)

Licensed under GPL-3.0-or-later. The ZIP includes the extension source and license. [License](LICENSE)
