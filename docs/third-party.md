# Third-party components

| Component | Usage | Licensing and source |
|---|---|---|
| Blender and its bundled Python | Host application and its standalone Python interpreter | Distributed by the Blender project. Consult the license directory in its official archive. |
| Sculta v0.4.6 | Separate Rust server process | GPL-3.0-or-later. Official binary assets and corresponding source are on GitHub. Rust package versions are listed in the pinned Cargo.lock. |
| pytest and Ruff | Optional development tooling | MIT. Installed in the development or CI environment. |

The extension ZIP contains project source, the GPL license, Blender manifest and material factors defined in code. It has no bundled third-party executables, Python wheels, model assets or texture files. Anyone distributing an engine binary should provide its corresponding source and required notices for the chosen build.

[Sculta source and lockfile](https://github.com/wrong-nebula/sculta/tree/48d3a9879a6b3662c47b7647edee0e91d1ef3d6c) · [Blender license](https://www.blender.org/about/license/)
