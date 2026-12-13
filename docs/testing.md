# Verification

Executed 2026-12-13 on Linux x86_64 in Codex Cloud. The executor reported an AMD EPYC 9V74 CPU and five visible logical CPUs.

| Suite | Result |
|---|---|
| Ruff | Passed |
| pytest unit and real-engine integration | 27 passed against official Sculta / Forma server v0.4.6 |
| Blender 5.3.1, commit `6dba84d904e6` | Extension built and validated. Installed ZIP passed headless acceptance and benchmark. |
| Blender 5.2.5 LTS, commit `5f2fd03c4701` | Manifest and ZIP validated. Installed ZIP passed headless acceptance. |
| Windows, macOS, arm64, interactive GUI and GPU | Verification remains pending. CI definitions are included. |

The engine suite exercises all six templates, health and spec, strict evaluation failure and recovery, GLB and CAD exports, multipart GLB assembly, forbidden host file import, port conflicts and restart. Blender tests exercise the packaged add-on, stable part and mesh identity, correct metre dimensions at two scene unit scales, material/UV/modifier/Geometry Nodes retention, topology safeguards, invalid parameters, count reduction, non-Sculta objects, freeze and restore, export, persistence, offline reopen, reconnect and clean unregistration. The suite manually pumps the same timer callback in headless mode.

## Verified official inputs

| Linux x86_64 archive | SHA-256 |
|---|---|
| Sculta / Forma server 0.4.6 | `44f50cf72e04ef63150faeb989f119b1d04b74bc9764dc081d1601bd00494123` |
| Blender 5.2.5 LTS | `256c7f501bb0c6438cf7e3af8391f0e1f7a546409a7748859b17585e678eabc3` |
| Blender 5.3.1 | `1a79a5e37919a0b64ec9a88697f691405dfb57d12d8c88a1b6c6a88b218e7e11` |

[Sculta release assets](https://github.com/wrong-nebula/sculta/releases/tag/v0.4.6) · [Blender official builds](https://builder.blender.org/download/daily/)

## Performance sample

Each row shows 12 sequential width revisions in Blender 5.3.1 with the default 150 ms debounce. The test also sent 30 consecutive edits for each model and checked that the final source matched the last width. All timings below are medians in milliseconds. HTTP includes execution and transfer. HTTP and GLB columns sum per-part work, some of which runs concurrently. Worker measures elapsed time before result publication and total measures the Blender-facing update, including debounce and polling.

| Model | Parts | Vertices | Triangles | Eval | HTTP sum | GLB parse sum | Worker | Mesh apply | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Box | 1 | 8 | 12 | 0.12 | 1.09 | 0.15 | 1.70 | 0.21 | 171.02 |
| Dining Table | 5 | 40 | 60 | 0.21 | 13.27 | 0.64 | 5.95 | 0.44 | 171.70 |
| Storage Cabinet | 9 | 72 | 108 | 0.38 | 28.91 | 1.06 | 10.32 | 0.63 | 171.97 |
| Wardrobe | 18 | 200 | 328 | 1.00 | 147.57 | 2.79 | 42.02 | 1.13 | 209.14 |

This sample measures geometry synchronization in a single headless environment. Long-duration resource usage and interactive latency require separate measurements.

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 SCULTA_ENGINE=/path/to/forma-server python -m pytest -q
python scripts/build_extension.py --blender /path/to/blender
python scripts/run_blender_tests.py --blender /path/to/blender --engine /path/to/forma-server --benchmark
```
