# Sculta for Blender

- Use Blender 5.3 as the baseline and Blender 5.2 LTS as the compatibility floor.
- Keep Blender RNA access on the main thread. Engine requests and GLB decoding run in the helper.
- Treat the tagged Rust server source as the wire contract. Verify schema, unit and exporter changes against a real engine.
- Keep model and part identities independent of Blender datablock names. Preserve existing geometry on evaluation or synchronization failure.
- Run `ruff check .`, `python -m pytest` and the installed-ZIP headless suite when changing the engine or synchronization path. See `docs/testing.md`.

## Cloud tasks

- Read [the roadmap](docs/roadmap.md) before feature work. Prioritize compact Sculta-Pipe generation and per-model parameter bindings.
- Follow [cloud setup](docs/cloud.md). Run `bash scripts/cloud.sh setup` with networking available when the tools cache is missing. Run `bash scripts/cloud.sh check` for full acceptance.
- For UI and timer changes, inspect the GitHub cloud job's window test and screenshots. Report tests run, failures, and interactions requiring desktop review. Keep generated evidence out of Git.
- Distinguish fixture code-token counts from actual AI usage. Report the latter only when measured.
