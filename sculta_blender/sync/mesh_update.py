"""Apply a validated set of parts on Blender's main thread."""

import hashlib
import math
from array import array
from itertools import chain
from time import perf_counter
from uuid import uuid4

import bpy

MODEL_ID = "sculta_model_id"
PART_ID = "sculta_part_id"
OBJECT_ID = "sculta_object_id"
HASH = "sculta_geometry_hash"
BU_SCALE = "sculta_meters_per_unit"
BASE_MESH = "sculta_base_mesh"
BASE_SLOTS = "sculta_base_slots"
BASE_NAME = "sculta_base_name"


class SyncError(RuntimeError):
    pass


class Deferred(SyncError):
    pass


def parts_for(root):
    owner = root.get(MODEL_ID)
    return [child for child in root.children_recursive
            if child.get(MODEL_ID) == owner and child.get(PART_ID)]


def topology_matches(mesh, data):
    return (len(mesh.vertices) == len(data["vertices"]) and len(mesh.polygons) == len(data["faces"])
            and all(tuple(face.vertices) == tuple(new) for face, new in zip(mesh.polygons, data["faces"])))


def protected_data(obj, include_modifiers=True):
    mesh = obj.data
    if obj.vertex_groups:
        return "vertex groups"
    if mesh.shape_keys:
        return "shape keys"
    if mesh.uv_layers:
        return "UV layers"
    if mesh.has_custom_normals:
        return "custom normals"
    if any(not item.is_internal and not item.is_required and item.name not in {"material_index", "sharp_face"}
           for item in mesh.attributes):
        return "mesh attributes or sculpt data"
    if any(face.use_smooth for face in mesh.polygons):
        return "face shading edits"
    if include_modifiers and obj.modifiers:
        return "modifiers that may reference vertex indices"
    return ""


def detach(obj):
    for key in (MODEL_ID, PART_ID, HASH, BU_SCALE, BASE_MESH, BASE_SLOTS, BASE_NAME):
        if key in obj:
            del obj[key]


def _remove_if_unused(mesh):
    if mesh and mesh.users == 0:
        bpy.data.meshes.remove(mesh)


def _fill_mesh(mesh, data, scale, materials, existing=None):
    verts = [(x / scale, y / scale, z / scale) for x, y, z in data["vertices"]]
    mesh.from_pydata(verts, [], data["faces"])
    previous = list(existing.data.materials) if existing else []
    descriptions = data["materials"]
    for index in range(max(len(previous), len(descriptions))):
        if index < len(previous):
            material = previous[index]
        else:
            material = materials(data["role"], descriptions[index])
        mesh.materials.append(material)
    mesh.polygons.foreach_set("material_index", array("i", data["slots"]))
    if data["uv"]:
        layer = mesh.uv_layers.new(name="Sculta UV")
        layer.uv.foreach_set("vector", array("f", chain.from_iterable(data["uv"])))
    if mesh.validate(verbose=False, clean_customdata=False):
        raise SyncError("Blender rejected the generated mesh")
    mesh.update()


def _positions(data, scale):
    return array("f", (component / scale for component in chain.from_iterable(data["vertices"])))


def _mesh_digest(mesh):
    coordinates = array("f", [0.0]) * (3 * len(mesh.vertices))
    mesh.vertices.foreach_get("co", coordinates)
    indices = array("i", [0]) * len(mesh.loops)
    mesh.loops.foreach_get("vertex_index", indices)
    materials = array("i", [0]) * len(mesh.polygons)
    mesh.polygons.foreach_get("material_index", materials)
    digest = hashlib.sha256(coordinates)
    digest.update(indices)
    digest.update(materials)
    digest.update(str(tuple(len(face.vertices) for face in mesh.polygons)).encode("ascii"))
    return digest.hexdigest()


def _material_signature(obj):
    return repr([(slot.link, slot.material.name_full if slot.material else None)
                 for slot in obj.material_slots])


def _can_remove(root, obj):
    keys = {MODEL_ID, PART_ID, OBJECT_ID, HASH, BU_SCALE, BASE_MESH, BASE_SLOTS, BASE_NAME}
    return (
        obj.parent == root and tuple(obj.users_collection) == tuple(root.users_collection)
        and obj.name == obj.get(BASE_NAME) and not (set(obj.keys()) - keys)
        and obj.matrix_basis.is_identity and obj.matrix_parent_inverse.is_identity
        and not (obj.hide_viewport or obj.hide_render or obj.hide_get() or obj.children or obj.constraints
                 or obj.animation_data or protected_data(obj))
        and obj.get(BASE_SLOTS) == _material_signature(obj) and obj.get(BASE_MESH) == _mesh_digest(obj.data)
    )


def apply(scene, root, incoming):
    start = perf_counter()
    if scene.objects.get(root.name) != root:
        raise SyncError("Model is no longer in its original scene")
    model_id = root[MODEL_ID]
    current = {}
    for obj in parts_for(root):
        part = obj[PART_ID]
        if part in current or obj.type != "MESH":
            raise SyncError(f"Conflicting Blender objects for part {part}")
        current[part] = obj
    if any(obj.mode != "OBJECT" for obj in current.values()):
        raise Deferred("Exit Edit or Sculpt mode to apply the pending geometry")
    if len(root.users_collection) != 1:
        raise SyncError("The model root must belong to exactly one collection")
    scale = scene.unit_settings.scale_length if scene.unit_settings.system != "NONE" else 1.0
    if not math.isfinite(scale) or scale <= 0:
        raise SyncError("Scene unit scale must be positive")

    # Stage all mesh datablocks and protect topology before touching live parts.
    old_meshes, created_materials, created_meshes, created_objects = [], [], [], []
    replacements, updates, properties, retired = [], [], [], []
    position_backups = []

    def material(role, description):
        from .materials import material_for

        return material_for(role, description, created_materials)

    try:
        for part, data in incoming.items():
            obj = current.get(part)
            if obj:
                if obj.get(HASH) == data["hash"] and obj.get(BU_SCALE) == scale:
                    continue
                same_topology = topology_matches(obj.data, data)
                if obj.data.shape_keys:
                    raise SyncError(f"{part} has shape keys. Freeze or duplicate the part before rebuilding.")
                if same_topology and obj.data.users == 1:
                    updates.append((obj, _positions(data, scale)))
                    properties.append((obj, data["hash"]))
                    continue
                protection = protected_data(obj)
                if not same_topology and protection:
                    raise SyncError(f"Topology change blocked for {part}: {protection}")
                if same_topology:
                    mesh = obj.data.copy()
                    created_meshes.append(mesh)
                    mesh.vertices.foreach_set("co", _positions(data, scale))
                    mesh.update()
                else:
                    mesh = bpy.data.meshes.new(f"Sculta · {part}")
                    created_meshes.append(mesh)
                    _fill_mesh(mesh, data, scale, material, obj)
                replacements.append((obj, mesh))
            else:
                mesh = bpy.data.meshes.new(f"Sculta · {part}")
                created_meshes.append(mesh)
                _fill_mesh(mesh, data, scale, material)
                obj = bpy.data.objects.new(part, mesh)
                created_objects.append(obj)
                obj[MODEL_ID], obj[PART_ID], obj[OBJECT_ID] = model_id, part, uuid4().hex
            properties.append((obj, data["hash"]))
        for part, obj in current.items():
            if part not in incoming:
                retired.append(obj)
    except Exception:
        for obj in created_objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        for mesh in created_meshes:
            _remove_if_unused(mesh)
        for mat in created_materials:
            if mat.users == 0:
                bpy.data.materials.remove(mat)
        raise

    metadata = [(obj, obj.get(HASH), obj.get(BU_SCALE)) for obj, _ in properties]
    try:
        for obj, coords in updates:
            previous = array("f", [0.0]) * len(coords)
            obj.data.vertices.foreach_get("co", previous)
            position_backups.append((obj.data, previous))
            obj.data.vertices.foreach_set("co", coords)
            obj.data.update()
        for obj, mesh in replacements:
            old_meshes.append((obj, obj.data))
            obj.data = mesh
        for obj in created_objects:
            root.users_collection[0].objects.link(obj)
            obj.parent = root
        for obj, digest in properties:
            obj[HASH], obj[BU_SCALE] = digest, scale
    except Exception:
        for mesh, previous in position_backups:
            mesh.vertices.foreach_set("co", previous)
            mesh.update()
        for obj, mesh in old_meshes:
            obj.data = mesh
        for obj, digest, previous_scale in metadata:
            for key, old in ((HASH, digest), (BU_SCALE, previous_scale)):
                if old is not None:
                    obj[key] = old
                elif key in obj:
                    del obj[key]
        for obj in created_objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        for mesh in created_meshes:
            _remove_if_unused(mesh)
        for mat in created_materials:
            if mat.users == 0:
                bpy.data.materials.remove(mat)
        raise

    for obj, _ in properties:
        obj[BASE_MESH] = _mesh_digest(obj.data)
    for obj in created_objects:
        obj[BASE_SLOTS] = _material_signature(obj)
        obj[BASE_NAME] = obj.name

    archived = []
    for obj in retired:
        if _can_remove(root, obj):
            mesh = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            _remove_if_unused(mesh)
        else:
            transform = obj.matrix_world.copy()
            obj.parent = None
            obj.matrix_world = transform
            detach(obj)
            archived.append(obj.name)
    for _, mesh in old_meshes:
        _remove_if_unused(mesh)
    return (perf_counter() - start) * 1000, archived
