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


PART_NAMES = {
    "Body": "主体", "Top": "桌面", "Leg_FL": "左前桌腿", "Leg_FR": "右前桌腿",
    "Leg_BL": "左后桌腿", "Leg_BR": "右后桌腿", "LeftPanel": "左侧板", "RightPanel": "右侧板",
    "BackPanel": "背板", "TopPanel": "顶板", "BottomPanel": "底板", "Partition": "隔板",
    "Plinth": "底座", "DrawerBase": "抽屉底板", "DrawerLeft": "抽屉左侧板", "DrawerRight": "抽屉右侧板",
    "DrawerFront": "抽屉前板", "DrawerBack": "抽屉后板", "Rail": "挂衣杆", "LeftRail": "左床边板",
    "RightRail": "右床边板", "Head": "床头板", "Foot": "床尾板",
}


def part_name(part):
    prefix, _, number = part.partition("_")
    labels = {"Door": "柜门", "Shelf": "层板", "Slat": "床板条"}
    if prefix in labels and number.isdigit():
        return f"{labels[prefix]} {number}"
    return PART_NAMES.get(part, part)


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
        return "顶点组"
    if mesh.shape_keys:
        return "形态键"
    if mesh.uv_layers:
        return "UV 层"
    if mesh.has_custom_normals:
        return "自定义法线"
    if any(not item.is_internal and not item.is_required and item.name not in {"material_index", "sharp_face"}
           for item in mesh.attributes):
        return "网格属性或雕刻数据"
    if any(face.use_smooth for face in mesh.polygons):
        return "已修改的面着色"
    if include_modifiers and obj.modifiers:
        return "可能引用顶点索引的修改器"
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
        raise SyncError("Blender 无法接受生成的网格")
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
        raise SyncError("模型已离开原场景")
    model_id = root[MODEL_ID]
    current = {}
    for obj in parts_for(root):
        part = obj[PART_ID]
        if part in current or obj.type != "MESH":
            raise SyncError(f"零件 {part} 对应的物体存在冲突")
        current[part] = obj
    if any(obj.mode != "OBJECT" for obj in current.values()):
        raise Deferred("请退出编辑或雕刻模式以更新几何体")
    if len(root.users_collection) != 1:
        raise SyncError("模型根物体必须且只能属于一个集合")
    scale = scene.unit_settings.scale_length if scene.unit_settings.system != "NONE" else 1.0
    if not math.isfinite(scale) or scale <= 0:
        raise SyncError("场景单位比例必须大于零")

    # Stage all mesh datablocks and protect topology before touching live parts.
    old_meshes, created_materials, created_meshes, created_objects = [], [], [], []
    replacements, updates, properties, retired = [], [], [], []
    position_backups = []

    def material(role, description):
        from .materials import material_for

        return material_for(role, description, created_materials)

    try:
        for part, data in incoming.items():
            label = part_name(part) if root.sculta.kind != "SCRIPT" else part
            obj = current.get(part)
            if obj:
                if obj.get(HASH) == data["hash"] and obj.get(BU_SCALE) == scale:
                    continue
                same_topology = topology_matches(obj.data, data)
                if obj.data.shape_keys:
                    raise SyncError(f"{part} 含有形态键，请先冻结或复制零件再重建")
                if same_topology and obj.data.users == 1:
                    updates.append((obj, _positions(data, scale)))
                    properties.append((obj, data["hash"]))
                    continue
                protection = protected_data(obj)
                if not same_topology and protection:
                    raise SyncError(f"已阻止拓扑更改，零件 {part} 含有{protection}")
                if same_topology:
                    mesh = obj.data.copy()
                    created_meshes.append(mesh)
                    mesh.vertices.foreach_set("co", _positions(data, scale))
                    mesh.update()
                else:
                    mesh = bpy.data.meshes.new(f"Sculta · {label}")
                    created_meshes.append(mesh)
                    _fill_mesh(mesh, data, scale, material, obj)
                replacements.append((obj, mesh))
            else:
                mesh = bpy.data.meshes.new(f"Sculta · {label}")
                created_meshes.append(mesh)
                _fill_mesh(mesh, data, scale, material)
                obj = bpy.data.objects.new(label, mesh)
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
