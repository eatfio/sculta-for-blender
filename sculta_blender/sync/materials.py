"""Reusable Blender materials for common furniture finishes."""

import hashlib
import json

import bpy

MATERIAL_NAMES = {
    "Oak": "橡木", "Walnut": "胡桃木", "Ash": "白蜡木",
    "White Lacquer": "白色烤漆", "Black Lacquer": "黑色烤漆", "Black Metal": "黑色金属",
    "Stainless Steel": "不锈钢", "Brass": "黄铜", "Glass": "玻璃", "Marble": "大理石",
    "Concrete": "混凝土", "Leather": "皮革", "Grey Fabric": "灰色织物",
}

PRESETS = {
    "Oak": ((0.43, 0.26, 0.115, 1), 0, 0.47),
    "Walnut": ((0.19, 0.085, 0.04, 1), 0, 0.42),
    "Ash": ((0.72, 0.59, 0.39, 1), 0, 0.46),
    "White Lacquer": ((0.92, 0.92, 0.92, 1), 0, 0.22),
    "Black Lacquer": ((0.012, 0.012, 0.012, 1), 0, 0.22),
    "Black Metal": ((0.028, 0.03, 0.033, 1), 0.78, 0.39),
    "Stainless Steel": ((0.63, 0.66, 0.69, 1), 0.9, 0.27),
    "Brass": ((0.77, 0.48, 0.12, 1), 0.88, 0.31),
    "Glass": ((0.94, 0.98, 1, 1), 0, 0.13),
    "Marble": ((0.83, 0.79, 0.74, 1), 0, 0.28),
    "Concrete": ((0.37, 0.36, 0.34, 1), 0, 0.83),
    "Leather": ((0.24, 0.09, 0.045, 1), 0, 0.57),
    "Grey Fabric": ((0.29, 0.31, 0.35, 1), 0, 0.85),
}


def material_for(role=None, description=None, created=None):
    if description:
        name = str(description.get("name", "脚本材质"))[:60]
        key = "pipe:" + hashlib.sha256(json.dumps(description, sort_keys=True).encode()).hexdigest()
        pbr = description.get("pbrMetallicRoughness", {})
        color = pbr.get("baseColorFactor", (1, 1, 1, 1))
        metallic = pbr.get("metallicFactor", 1)
        roughness = pbr.get("roughnessFactor", 1)
        transmission = description.get("extensions", {}).get(
            "KHR_materials_transmission", {}
        ).get("transmissionFactor", 0)
    elif role in PRESETS:
        name, key = MATERIAL_NAMES[role], f"preset:{role}"
        color, metallic, roughness = PRESETS[role]
        transmission = 1 if role == "Glass" else 0
    else:
        return None
    existing = next((item for item in bpy.data.materials if item.get("sculta_material_id") == key), None)
    if existing is not None:
        return existing
    material = bpy.data.materials.new(f"Sculta · {name}")
    if created is not None:
        created.append(material)
    material["sculta_material_id"] = key
    material.diffuse_color = color
    material.metallic = metallic
    material.roughness = roughness
    if not material.node_tree:
        material.use_nodes = True
    # Blender translates node names when using a localized interface.
    shader = next((node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
    if shader is None:
        if created is None:
            bpy.data.materials.remove(material)
        raise RuntimeError("材质缺少原理化 BSDF 节点，请检查材质设置")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Transmission Weight"].default_value = transmission
    shader.inputs["Alpha"].default_value = color[3]
    return material
