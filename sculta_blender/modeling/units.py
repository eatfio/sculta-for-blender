"""Convert glTF Y-up metres to Blender Z-up coordinates."""


def gltf_to_blender(point, meters_per_bu=1.0):
    x, y, z = point
    return (x / meters_per_bu, -z / meters_per_bu, y / meters_per_bu)
