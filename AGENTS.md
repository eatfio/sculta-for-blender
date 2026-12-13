# Sculta for Blender

- Use Blender 5.3 as the baseline and Blender 5.2 LTS as the compatibility floor.
- Keep Blender RNA access on the main thread. Engine requests and GLB decoding run in the helper.
- Treat the tagged Rust server source as the wire contract. Verify schema, unit and exporter changes against a real engine.
- Keep model and part identities independent of Blender datablock names. Preserve existing geometry on evaluation or synchronization failure.
- Run `ruff check .`, `python -m pytest` and the installed-ZIP headless suite when changing the engine or synchronization path. See `docs/testing.md`.
