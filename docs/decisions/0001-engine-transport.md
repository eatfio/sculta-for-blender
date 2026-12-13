# 0001 · Pin the published native engine

Pin Sculta `v0.4.6` at `48d3a9879a6b3662c47b7647edee0e91d1ef3d6c`. The release artifacts use Forma naming, and the published server reports version 0.4.6. Sculta's branch renamed its crates after the tag. Keeping the release's wire contract explicit separates that rename from Blender behavior.

Build furniture using independently named Pipe parts. Read part IDs from the JSON observation and issue targeted binary requests. This reliably maps generated meshes back to Blender objects with no upstream modifications. Initial synchronization uses the pinned single-node GLB layout and the extension assembles independent GLBs into a named GLB scene for export.

The extension ZIP contains Python source and the GPL license. The separate engine has its own source distribution and dependency policy. [Pinned server](https://github.com/wrong-nebula/sculta/blob/48d3a9879a6b3662c47b7647edee0e91d1ef3d6c/crates/forma-server/src/main.rs)
