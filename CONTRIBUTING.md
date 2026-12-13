# Contributing

Python modules under `sculta_blender` ship as source. Install pytest and Ruff for development. Run the tests and validate the ZIP with a target Blender binary before submitting a change.

For a new template, register the parameter schema and part builder in `modeling/templates.py`. Use stable identifiers for parts, give the parts meaningful defaults and extend the real-engine coverage for new Sculta-Pipe operations.

Keep host-side changes in Python and build upstream Rust from the pinned commit for testing. Record proposed upstream API changes in the architecture notes. [Developer guide](docs/developer-guide.md)
