# Known issues and support limits

- Modeling parameters currently cover numeric dimensions and part counts. Generic typed references, expression-driven dependencies and an asset browser are planned.
- Blender's native transforms, numeric sidebar editing and modifier workflow are available. Custom viewport gizmos, dimension overlays and custom snapping are planned. Interactive undo and redo behavior still needs GUI validation. The asynchronous queue invalidates old results before undo, redo or file load.
- The GLB viewport reader imports position, indices, UV0 and basic material factors from the pinned exporter. Embedded textures, authored normals and animation are outside the live reader's scope. Use Blender's native glTF importer to inspect full GLB assets.
- Same-topology coordinate updates preserve existing materials, UVs and modifiers. Shape keys prevent geometry replacement. Topology changes with vertex groups, custom normals, modifiers, UV layers or protected attributes are blocked. Restore uses the same safeguards as any rebuild.
- Independent models use a single root collection. Use the Sculta Duplicate action for an independent UUID. Blender's ordinary duplication of a tagged root can cause a UUID conflict that Sculta reports before applying geometry.
- Whole-model GLB is assembled from named parts. For other multipart formats, export the required part or use the official Sculta CLI's scene export. Engine exports use original geometry and omit Blender's modifiers, transforms and material overrides.
- AI provider networking, credential storage, MCP runtime, expanded CAD controls, cut lists, validated fabrication and cost estimation are planned. The design parts JSON provides template dimensions and material categories.
- Linux x86_64 was verified locally. Windows, macOS and Linux aarch64 jobs are configured where the official engine or Blender build is available. The project creates a platform-neutral extension and uses a separate native engine.
