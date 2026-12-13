"""Runs inside official Blender's Python after an Install from Disk operation."""

import importlib
import json
import os
import runpy
import socket
import statistics
import time
from pathlib import Path

import bpy

# Exercise localized default material node names in the installed extension.
bpy.context.preferences.view.language = "zh_HANS"
bpy.context.preferences.view.use_translate_new_dataname = True

test_dir = Path(os.environ["SCULTA_TEST_DIR"])
install = bpy.ops.extensions.package_install_files(
    filepath=os.environ["SCULTA_TEST_ZIP"], repo="user_default", enable_on_install=True,
)
assert install == {"FINISHED"}, install
addon = importlib.import_module("bl_ext.user_default.sculta_blender.addon")
mesh_update = importlib.import_module("bl_ext.user_default.sculta_blender.sync.mesh_update")
MODEL_ID = mesh_update.MODEL_ID
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
prefs = addon.preferences()
assert prefs is not None
prefs.port = port
prefs.executable = os.environ["SCULTA_ENGINE"]
context = bpy.context
runtime = addon.RUNTIME
assert bpy.ops.sculta.engine(action="START") == {"FINISHED"}
process = runtime.engine.process


def pump(condition, seconds=12):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        addon._timer()
        if condition():
            return
        time.sleep(0.012)
    raise AssertionError((runtime.connection, runtime.status, list(runtime.entries)[-5:]))


def settled(root):
    identifier = root[MODEL_ID]
    pump(lambda: runtime.status.get(identifier, "").startswith("已就绪"))


def close_to(actual, expected):
    assert len(actual) == len(expected) and all(abs(a - b) < 0.00015 for a, b in zip(actual, expected)), (
        actual, expected,
    )


def create(kind):
    assert bpy.ops.sculta.create(kind=kind) == {"FINISHED"}
    root = addon.active_root(context)
    settled(root)
    return root


def activate(root):
    assert bpy.ops.sculta.select(model=root[MODEL_ID]) == {"FINISHED"}


def benchmark():
    results = {}
    for kind in ("BOX", "TABLE", "CABINET", "WARDROBE"):
        root = create(kind)
        initial = root.sculta.width
        samples = []
        for sample in range(12):
            root.sculta.width = initial + 2 * (sample + 1)
            settled(root)
            samples.append(runtime.last_timing.copy())
        parts = mesh_update.parts_for(root)
        metrics = {name: round(statistics.median(row[name] for row in samples), 2)
                   for name in samples[0]}
        for width in range(30):
            root.sculta.width = initial + 100 + width
        settled(root)
        assert root.sculta.width == initial + 129 and root.sculta.last_code == addon.model_source(root)[0]
        results[kind] = {
            **metrics, "objects": len(parts), "vertices": sum(len(obj.data.vertices) for obj in parts),
            "faces": sum(len(obj.data.polygons) for obj in parts),
        }
        bpy.ops.sculta.model(action="DELETE")
    if evidence_dir:
        (Path(evidence_dir) / "benchmark.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("SCULTA_BENCHMARK " + json.dumps(results, sort_keys=True), flush=True)


pump(lambda: runtime.connected)
assert runtime.version == "0.4.6"
assert runtime.engine.owned
other = bpy.data.objects["Cube"]
other_mesh = other.data
root = create("BOX")
root_id = root[MODEL_ID]
part = mesh_update.parts_for(root)[0]
part_id = part[mesh_update.OBJECT_ID]
assert part[mesh_update.PART_ID] == "Body"
assert part.name == "主体"
assert root.name == "Sculta · 长方体"
context.view_layer.update()
close_to(tuple(part.dimensions), (1, 0.5, 0.75))
material = bpy.data.materials.new("Headless user override")
part.data.materials[0] = material
modifier = part.modifiers.new("Preserved Bevel", "BEVEL")
modifier.width = 0.005
part.select_set(True)
context.view_layer.objects.active = part
assert bpy.ops.sculta.add_offset_nodes() == {"FINISHED"}
nodes_modifier = part.modifiers[-1]
assert nodes_modifier.type == "NODES" and len(nodes_modifier.node_group.links) == 3
part.location.x = 0.1
marker = bpy.data.objects.new("Unrelated child", None)
context.scene.collection.objects.link(marker)
marker.parent = root
uv = part.data.uv_layers.new(name="User UV")
uv.uv[0].vector = (0.25, 0.75)
mesh = part.data
part_name = part.name
selected_names = {obj.name for obj in context.selected_objects}
for width in (1250, 1300, 1400):
    root.sculta.width = width
settled(root)
context.view_layer.update()
assert part == bpy.data.objects[part_name] and part[mesh_update.OBJECT_ID] == part_id
assert part.data == mesh and part.data.materials[0] == material and part.modifiers[0] == modifier
assert part.modifiers[-1] == nodes_modifier and nodes_modifier.node_group is not None
close_to(tuple(part.data.uv_layers["User UV"].uv[0].vector), (0.25, 0.75))
close_to(tuple(part.dimensions), (1.4, 0.5, 0.75))
assert abs(part.location.x - 0.1) < 1e-6 and other.data == other_mesh
assert {obj.name for obj in context.selected_objects} == selected_names

# A topology-changing script must leave the edited mesh and its modifier in place.
original_source = root.sculta.source.as_string()
root.sculta.source.clear()
root.sculta.source.write("Body = sphere(220)")
assert bpy.ops.sculta.model(action="RUN") == {"FINISHED"}
pump(lambda: runtime.status.get(root_id, "").startswith("已阻止拓扑更改"))
assert part.data == mesh and part.modifiers[0] == modifier
root.sculta.source.clear()
root.sculta.source.write("Body = missing_shape(1)")
assert bpy.ops.sculta.model(action="RUN") == {"FINISHED"}
pump(lambda: "HTTP 422" in runtime.status.get(root_id, ""))
assert part.data == mesh
root.sculta.kind = "BOX"
root.sculta.source.clear()
root.sculta.source.write(original_source)
assert bpy.ops.sculta.model(action="REBUILD") == {"FINISHED"}
settled(root)

assert bpy.ops.sculta.model(action="FREEZE") == {"FINISHED"}
root.sculta.width = 1700
assert root_id not in runtime.scheduler.pending
context.view_layer.update()
close_to(tuple(part.dimensions), (1.4, 0.5, 0.75))
assert bpy.ops.sculta.model(action="RESTORE") == {"FINISHED"}
settled(root)
context.view_layer.update()
close_to(tuple(part.dimensions), (1.7, 0.5, 0.75))

duplicate = None
assert bpy.ops.sculta.model(action="DUPLICATE") == {"FINISHED"}
duplicate = addon.active_root(context)
assert duplicate[MODEL_ID] != root_id and duplicate.sculta.source != root.sculta.source
assert mesh_update.parts_for(duplicate)[0].data != part.data
assert bpy.ops.sculta.model(action="DELETE") == {"FINISHED"}
assert other.data == other_mesh and marker.parent == root

cabinet = create("CABINET")
cabinet_id = cabinet[MODEL_ID]
assert len(mesh_update.parts_for(cabinet)) == 9
count_meshes = len(bpy.data.meshes)
cabinet.sculta.count = 1
settled(cabinet)
assert len(mesh_update.parts_for(cabinet)) == 8
assert len(bpy.data.meshes) < count_meshes, runtime.status[cabinet_id]
cabinet.sculta.height = 60
cabinet.sculta.count = 20
assert "不足" in runtime.status[cabinet_id]
assert len(mesh_update.parts_for(cabinet)) == 8
activate(root)
for ext in ("step", "json", "sculta"):
    filename = test_dir / f"box.{ext}"
    assert bpy.ops.sculta.export_file(format=ext, filepath=str(filename)) == {"FINISHED"}
    pump(filename.exists)
assert (test_dir / "box.step").read_bytes().startswith(b"ISO-10303-21")
assert json.loads((test_dir / "box.json").read_text())["parameters"]["width"] == 1700

blend = test_dir / "persistence.blend"
# Invalidating queued requests is required before an undo, redo or file load.
root.sculta.width = 1800
assert root_id in runtime.scheduler.pending
addon._invalidate()
assert root_id not in runtime.scheduler.pending
root.sculta.width = 1700
settled(root)
assert bpy.ops.wm.save_as_mainfile(filepath=str(blend)) == {"FINISHED"}
assert bpy.ops.sculta.engine(action="STOP") == {"FINISHED"}
assert process.poll() is not None
assert bpy.ops.wm.open_mainfile(filepath=str(blend)) == {"FINISHED"}
root = next(obj for obj in bpy.context.scene.objects if obj.type == "EMPTY" and obj.get(MODEL_ID) == root_id)
assert root.sculta.width == 1700 and root.sculta.source.as_string()
part = mesh_update.parts_for(root)[0]
assert part[mesh_update.OBJECT_ID] == part_id and part.modifiers[0].name == "Preserved Bevel"
assert part.data.materials[0].name == "Headless user override"
context.view_layer.update()
close_to(tuple(part.dimensions), (1.7, 0.5, 0.75))
assert len([obj for obj in context.scene.objects if obj.type == "EMPTY" and obj.get(MODEL_ID)]) == 2

assert bpy.ops.sculta.engine(action="START") == {"FINISHED"}
process = runtime.engine.process
pump(lambda: runtime.connected)
activate(root)
context.scene.unit_settings.system = "METRIC"
context.scene.unit_settings.scale_length = 0.1
assert bpy.ops.sculta.model(action="REBUILD") == {"FINISHED"}
settled(root)
context.view_layer.update()
close_to(tuple(part.dimensions), (17, 5, 7.5))
assert bpy.ops.sculta.model(action="DELETE") == {"FINISHED"}
assert bpy.data.objects.get("Unrelated child") is not None
assert bpy.data.objects["Unrelated child"].parent is None

evidence_dir = os.environ.get("SCULTA_EVIDENCE")
if os.environ.get("SCULTA_BENCHMARK") == "1":
    benchmark()
if evidence_dir:
    capture = runpy.run_path(str(Path(__file__).with_name("evidence.py")))["capture"]
    capture(Path(evidence_dir), addon, mesh_update, create, settled)
job_directory = runtime.engine.logs.name
module = addon.PACKAGE
assert bpy.ops.preferences.addon_disable(module=module) == {"FINISHED"}
assert addon.RUNTIME is None and not bpy.app.timers.is_registered(addon._timer)
assert process.poll() is not None
assert not Path(job_directory).exists()
print("SCULTA HEADLESS PASSED", flush=True)
