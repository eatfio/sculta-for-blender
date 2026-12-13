import bpy

bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.009))
plate = bpy.context.object
plate.dimensions = (0.45, 0.30, 0.018)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
bpy.ops.mesh.primitive_cylinder_add(radius=0.02, depth=0.08, location=(0, 0, 0.058))
pin = bpy.context.object
