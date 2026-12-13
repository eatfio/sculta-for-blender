# Architecture

```mermaid
flowchart LR
    UI[Blender sidebar and Text Editor] --> State[Model root and parameters]
    State --> Queue[Debounce and revision checks]
    Queue --> Worker[Isolated Python helper]
    Worker --> Engine[Local Sculta Rust server]
    Engine --> Worker
    Worker --> Stage[Validate GLB and prepare meshes]
    Stage --> Apply[Apply parts on Blender main thread]
    Apply --> View[Blender viewport and modifiers]
```

`engine/manager.py` discovers an engine executable and tracks its owned process. `engine/client.py` contains the pinned HTTP contract. The extension runs no HTTP service. Only a managed engine process can be stopped through the sidebar.

Two Python helpers keep geometry and health requests independent. Blender sends one notification byte per job over stdin. Private temporary directories contain JSON input and atomically published results. The geometry helper performs the HTTP calls and GLB parsing. The Blender timer checks ready files and applies mesh changes on the main thread. The helpers do not import Blender or read user Python packages.

Each model root stores a UUID and schema version. Generated part objects store the model UUID, stable Part ID, object UUID and geometry hash. The current model source is a Blender Text datablock. Results carry a revision and a scene identity. File load, undo and redo invalidate pending work. A separate bounded cache reuses verified geometry for identical requests on the same connection.

Synchronization validates the whole incoming part set before mutation. The mesh layer compares existing and generated connectivity. Matching topology receives updated coordinates in place when the mesh is unshared. Changed topology is blocked when it would lose user-authored mesh data. A staged update rolls back newly created objects and changes already applied if a Blender operation fails. Obsolete modified parts are detached and preserved.

The MVP uses explicitly named per-part HTTP exports because the pinned server exports its last part by default. A future endpoint returning a named GLB scene would avoid repeatedly evaluating the same source. [Decision record](decisions/0001-engine-transport.md)
