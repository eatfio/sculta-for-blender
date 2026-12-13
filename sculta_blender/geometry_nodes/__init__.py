"""A native Geometry Nodes post-processing example for Sculta parts."""

import bpy

GROUP_ID = "sculta.offset.v1"


def offset_group():
    existing = next((group for group in bpy.data.node_groups if group.get("sculta_group") == GROUP_ID), None)
    if existing is not None:
        return existing
    group = bpy.data.node_groups.new("Sculta · 几何偏移", "GeometryNodeTree")
    group["sculta_group"] = GROUP_ID
    group.interface.new_socket(name="几何体", in_out="INPUT", socket_type="NodeSocketGeometry")
    group.interface.new_socket(name="偏移量", in_out="INPUT", socket_type="NodeSocketVector")
    group.interface.new_socket(name="几何体", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    group_input = group.nodes.new("NodeGroupInput")
    transform = group.nodes.new("GeometryNodeTransform")
    output = group.nodes.new("NodeGroupOutput")
    group_input.location = (-240, 0)
    output.location = (240, 0)
    group.links.new(group_input.outputs["几何体"], transform.inputs["Geometry"])
    group.links.new(group_input.outputs["偏移量"], transform.inputs["Translation"])
    group.links.new(transform.outputs["Geometry"], output.inputs["几何体"])
    return group


def add_offset(obj):
    group = offset_group()
    previous = next((mod for mod in obj.modifiers if mod.type == "NODES" and mod.node_group == group), None)
    if previous is not None:
        return previous
    modifier = obj.modifiers.new("Sculta · 几何偏移", "NODES")
    modifier.node_group = group
    return modifier
