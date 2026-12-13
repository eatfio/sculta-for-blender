"""A native Geometry Nodes post-processing example for Sculta parts."""

import bpy

GROUP_ID = "sculta.offset.v1"


def offset_group():
    existing = next((group for group in bpy.data.node_groups if group.get("sculta_group") == GROUP_ID), None)
    if existing is not None:
        return existing
    group = bpy.data.node_groups.new("Sculta · Offset Geometry", "GeometryNodeTree")
    group["sculta_group"] = GROUP_ID
    group.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    group.interface.new_socket(name="Offset", in_out="INPUT", socket_type="NodeSocketVector")
    group.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    group_input = group.nodes.new("NodeGroupInput")
    transform = group.nodes.new("GeometryNodeTransform")
    output = group.nodes.new("NodeGroupOutput")
    group_input.location = (-240, 0)
    output.location = (240, 0)
    group.links.new(group_input.outputs["Geometry"], transform.inputs["Geometry"])
    group.links.new(group_input.outputs["Offset"], transform.inputs["Translation"])
    group.links.new(transform.outputs["Geometry"], output.inputs["Geometry"])
    return group


def add_offset(obj):
    group = offset_group()
    previous = next((mod for mod in obj.modifiers if mod.type == "NODES" and mod.node_group == group), None)
    if previous is not None:
        return previous
    modifier = obj.modifiers.new("Sculta · Offset Geometry", "NODES")
    modifier.node_group = group
    return modifier
