# Developer guide

Install Python 3.11 or later, a target Blender executable and the pinned Sculta engine. The runtime package uses Blender's bundled Python and the standard library.

```bash
python -m pip install pytest ruff
python -m ruff check .
SCULTA_ENGINE=/path/to/forma-server python -m pytest -q
python scripts/build_extension.py --blender /path/to/blender
python scripts/run_blender_tests.py --blender /path/to/blender --engine /path/to/forma-server
```

To add a template, declare numeric constraints in `modeling/templates.py`, implement a part builder and use fixed logical part IDs. Preserve the existing schema version until the data representation changes. Reuse the default-generation and validation path for export, parameter import and proposals.

To update the engine, check the tag source, release digest, all HTTP response shapes, the part naming and GLB data, CAD exports and the offline failure path before changing the version. Execute the full matrix with an installed ZIP. The release workflow is manual and prepares an artifact for review.
