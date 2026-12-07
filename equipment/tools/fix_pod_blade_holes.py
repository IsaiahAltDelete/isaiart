# Punches the hole near the tip of each of the WiFi pod's plug blades, as on a US (NEMA 1-15) plug:
# about 3 mm across, centred about 5 mm from the blade's end.
#
#   blender -b --factory-startup -P equipment/tools/fix_pod_blade_holes.py -- <in.glb> <out.glb>
#   then: npx -y @gltf-transform/cli@4.1.1 optimize out.glb pod.glb --compress meshopt --texture-compress false --palette false
# Blender: up +Z, the front faces -Y, the wall (and the blades) +Y. The blades are flat in the Y-Z plane.

import bpy, bmesh, math, sys

A = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = A[0], A[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
o = bpy.data.objects["Nickel • connector metal"]
o.data.transform(o.matrix_world); o.matrix_world = o.matrix_world.Identity(4)

R, FROM_TIP = 0.0015, 0.0048
tip = max(v.co.y for v in o.data.vertices)
blade = [v.co for v in o.data.vertices if v.co.y > tip - 0.004]          # only the blades reach this far out
zc = (min(c.z for c in blade) + max(c.z for c in blade)) / 2
for side in (-1, 1):
    xs = [c.x for c in blade if c.x * side > 0]
    xc = (min(xs) + max(xs)) / 2
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=R, radius2=R, depth=0.006)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(math.pi / 2, 3, "Y"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(xc, tip - FROM_TIP, zc))
    me = bpy.data.meshes.new("hole"); bm.to_mesh(me); bm.free()
    cut = bpy.data.objects.new("hole", me); bpy.context.scene.collection.objects.link(cut)
    m = o.modifiers.new("hole", "BOOLEAN"); m.operation = "DIFFERENCE"; m.object = cut; m.solver = "EXACT"
    with bpy.context.temp_override(object=o, active_object=o):
        bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cut)
    print("hole at x %.4f y %.4f z %.4f" % (xc, tip - FROM_TIP, zc))
o.data.set_sharp_from_angle(angle=math.radians(30))

bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_yup=True, export_apply=True, export_normals=True,
                          export_texcoords=True, export_materials="EXPORT", export_cameras=False, export_lights=False)
print("wrote", OUT)
