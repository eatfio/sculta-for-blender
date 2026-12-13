"""Generate review evidence inside the isolated installed-ZIP test scene."""

import json
import runpy
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).parent


def bounds(obj):
    corners = [obj.matrix_world @ Vector(vertex) for vertex in obj.bound_box]
    return [round(fn(axis) * 1000, 3) for fn in (min, max) for axis in zip(*corners)]


def render(scene, folder, name, direction):
    camera = scene.camera
    target = Vector((0, 0, 0.045))
    camera.location = target + Vector(direction)
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    path = folder / f"{name}.png"
    scene.render.filepath = str(path)
    assert bpy.ops.render.render(write_still=True) == {"FINISHED"}
    image = bpy.data.images.load(str(path))
    try:
        alpha = image.pixels[:][3::4]
        coverage = sum(value > 0.5 for value in alpha) / len(alpha)
        assert 0.01 < coverage < 0.95, (name, coverage)
    finally:
        bpy.data.images.remove(image)


def capture(folder, addon, mesh_update, create, settled):
    scene = bpy.context.scene
    scene.unit_settings.scale_length = 1
    # This runs last, only in the factory-startup test subprocess.
    for obj in list(scene.objects):
        if obj.type not in {"CAMERA", "LIGHT"}:
            bpy.data.objects.remove(obj, do_unlink=True)
    reference = runpy.run_path(str(HERE / "plate.py"))
    bpy.context.view_layer.update()
    expected = {"Plate": [-225, -150, 0, 225, 150, 18], "Pin": [-20, -20, 18, 20, 20, 98]}
    for key, box in expected.items():
        obj = reference[key.lower()]
        assert bounds(obj) == box, (key, bounds(obj))
        bpy.data.objects.remove(obj, do_unlink=True)

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 800
    scene.render.resolution_y = 600
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.camera.data.type = "ORTHO"
    scene.camera.data.ortho_scale = 0.85
    light = next(obj for obj in scene.objects if obj.type == "LIGHT")
    light.location = (0.25, -0.5, 0.85)
    light.data.energy = 95
    light.data.shadow_soft_size = 0.4

    root = create("SCRIPT")
    source = (HERE / "plate.sculta").read_text(encoding="utf-8")
    ids = {}
    snapshots = {}
    for stage, width in (("before", 450), ("after", 600)):
        root.sculta.source.clear()
        root.sculta.source.write(source.replace("w=450", f"w={width}"))
        assert bpy.ops.sculta.model(action="RUN") == {"FINISHED"}
        settled(root)
        bpy.context.view_layer.update()
        parts = {obj[mesh_update.PART_ID]: obj for obj in mesh_update.parts_for(root)}
        actual = {name: bounds(obj) for name, obj in parts.items()}
        expected["Plate"] = [-width / 2, -150, 0, width / 2, 150, 18]
        assert actual == expected, actual
        for name, obj in parts.items():
            assert obj.visible_get() and len(obj.data.polygons) > 0
            assert ids.setdefault(name, obj[mesh_update.OBJECT_ID]) == obj[mesh_update.OBJECT_ID]
            bpy.context.view_layer.objects.active = obj
            preset = "Brass" if name == "Pin" else "Grey Fabric"
            assert bpy.ops.sculta.material(preset=preset) == {"FINISHED"}
        snapshots[stage] = {"bounds_mm": actual, "timing": addon.RUNTIME.last_timing.copy()}
        render(scene, folder, stage, (0.65, -1, 0.74))

    for name, direction in (("front", (0, -1, 0)), ("side", (1, 0, 0)), ("top", (0, 0, 1))):
        render(scene, folder, name, direction)
    scene.render.filepath = "//preview.png"
    blend = folder / "plate.blend"
    assert bpy.ops.wm.save_as_mainfile(filepath=str(blend)) == {"FINISHED"}
    assert bpy.ops.wm.open_mainfile(filepath=str(blend)) == {"FINISHED"}
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH":
            assert bounds(obj) == expected[obj[mesh_update.PART_ID]]
    assert len([obj for obj in bpy.context.scene.objects if obj.type == "MESH"]) == 2
    result = {"blender": bpy.app.version_string, "engine": addon.RUNTIME.version, "geometry": snapshots}
    (folder / "geometry.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
