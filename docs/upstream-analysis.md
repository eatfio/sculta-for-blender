# Sculta upstream analysis

The extension pins release `v0.4.6` at `48d3a9879a6b3662c47b7647edee0e91d1ef3d6c`. The public repository and API returned HTTP 200 on 2026-12-13. At that time the public main branch was `f811fc3a8018944c62c41bfde32839644d5cc5b4`, with the Sculta crate names. The pinned release uses Forma crate names and emits `X-Forma-*` headers. The official Linux x86_64 engine archive passed SHA-256 verification before execution. [Release](https://github.com/wrong-nebula/sculta/releases/tag/v0.4.6) · [Pinned source](https://github.com/wrong-nebula/sculta/tree/48d3a9879a6b3662c47b7647edee0e91d1ef3d6c)

| Area | Evidence and integration decision |
|---|---|
| Rust workspace | Cargo lists core geometry, Pipe language, CLI, MCP, HTTP, WASM, printing and CAD crates. The standalone server is an opt-in Cargo package. |
| HTTP | Health, spec, eval and process exist. Evaluation uses an independent scene, disables filesystem imports and returns binary formats or JSON. HTTP uses `merged_mesh(part)`. A missing part selects the last named part when it exists. |
| Sculta-Pipe | Verified box and cylinder primitives, named independent parts, numeric expressions, selectors, units and material factors. The language reference also describes sphere, cone, torus, extrusion, sweep, revolve, loft, planar profiles, booleans, bevels, shell, mirror and patterns. Advanced operations remain accessible through user-authored Pipe, subject to engine validation. |
| Scenes and materials | JSON exposes part names and invariants. Single-part GLB positions are exported in metres and Y-up. Sculta models in a right-handed Z-up system. Blender receives `(x,-z,y)` from glTF, with its scene scale applied once. GLB supports per-primitive material slots, factors, UVs and embedded images upstream. |
| Native formats | HTTP exports GLB, OBJ, STL, STEP, 3MF, PNG and SVG. STEP AP214 may lift analytic surfaces or emit planar facets. Raw STL/OBJ dimensions use model units. Scene CLI/MCP exports have additional behavior. |
| Blender bridge | The upstream CLI can call an external Blender executable to produce a `.blend`. The extension keeps Blender open and updates its own geometry objects through bpy. |
| MCP and WASM | Native MCP supports stdio JSON-RPC eval, inspect, transaction and export with optional file roots. The published JS/WASM entry points expose session evaluation, format exports and language specs. Their contracts differ from the HTTP client. |
| Tests and benchmarks | Upstream contains Rust invariant/export tests, JS MCP/WASM tests, CSG benchmark fixtures and numeric geometry verification. Extension performance is measured independently. |
| Licensing | Root license and Cargo workspace declare GPL-3.0-or-later. Extension archives contain extension source and license. Binaries are downloaded separately from the official release or built from the pinned source. |

[Pinned Cargo workspace](https://github.com/wrong-nebula/sculta/blob/48d3a9879a6b3662c47b7647edee0e91d1ef3d6c/Cargo.toml) · [Language and formats](https://github.com/wrong-nebula/sculta/blob/48d3a9879a6b3662c47b7647edee0e91d1ef3d6c/docs/reference/language-and-formats.md) · [Tests](https://github.com/wrong-nebula/sculta/tree/48d3a9879a6b3662c47b7647edee0e91d1ef3d6c/tests) · [Benchmarks](https://github.com/wrong-nebula/sculta/tree/48d3a9879a6b3662c47b7647edee0e91d1ef3d6c/bench)

The Cloud proxy returned HTTP 403 for blender.org, docs.blender.org/api/5.3, extensions.blender.org and the release download index. Blender's public build index and CDN were reachable. The official 5.2.5 LTS and 5.3.1 Linux executables provided the version, CLI packaging and API checks. [Blender official builds](https://builder.blender.org/download/daily/)
