# The WiFi 6E router's raised marks beside its back ports (the dashes by the jacks and the line by Reset) are
# molded into the case, so they take the glossy piano black of the port surround instead of rendering white.
#
#   blender -b --factory-startup -P equipment/tools/fix_wifi6e_back_marks.py -- <in.glb> <out.glb>
#   then: npx -y @gltf-transform/cli@4.1.1 optimize out.glb wifi6e.glb --compress meshopt --texture-compress false --palette false
# Blender: up +Z, the back is +Y here (glTF -Z).

import bpy, bmesh, sys

A = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = A[0], A[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
obs = {o.name: o for o in bpy.data.objects if o.type == "MESH"}
black = obs["Rear • curved recessed bezel"].data.materials[0]          # "Piano black • inset surrounds"

# the tactile dashes: the whole part
marks = obs["Raised tactile port marker"]
marks.data.materials.clear(); marks.data.materials.append(black)

# the line beside Reset was printed with the legends: move its faces onto the piano black
leg = obs["Ethernet"]
if black.name not in [m.name for m in leg.data.materials if m]: leg.data.materials.append(black)
slot = [m.name if m else None for m in leg.data.materials].index(black.name)
mw = leg.matrix_world
n = 0
for p in leg.data.polygons:
    xs = [(mw @ leg.data.vertices[v].co).x for v in p.vertices]
    zs = [(mw @ leg.data.vertices[v].co).z for v in p.vertices]
    if min(xs) > 0.0262 and 0.0730 < min(zs) and max(zs) < 0.0850:
        p.material_index = slot; n += 1
print("line faces recoloured", n)

bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_yup=True, export_apply=True, export_normals=True,
                          export_texcoords=True, export_materials="EXPORT", export_cameras=False, export_lights=False)
print("wrote", OUT)
