# Bakes the DOCSIS 3.1 modem's leaf-vent side panels into textures (models/modem.glb).
#
#   blender -b --factory-startup -P equipment/tools/bake_modem_vents.py -- <in.glb> <out.glb> [size]
#   then: npx -y @gltf-transform/cli@4.1.1 optimize out.glb modem.glb --compress meshopt --texture-compress webp --palette false
#
# The side panels were ~141k triangles: two flat skins cut with thousands of four-petal leaf pockets, each pocket
# its own little walls, over a second skin. That is 79% of the modem's triangles for a pattern that is flat.
# Here each side's outer skin is replaced by one flat panel (a few dozen triangles) carrying:
#   - a normal map baked from the cut skin and pocket walls (the pocket edges catch the light as before),
#   - a colour map: the materials the camera saw (graphite skin, black chassis down the pockets) times ambient
#     occlusion baked from the full detail, so the pockets read deep and dark.
# The pocket walls and the inner skin go; every other part of the shell object is kept as it was.
# Blender frame: up +Z, the panels lie in the planes x = +-0.030.

import bpy, bmesh, math, os, sys
from mathutils import Vector

ARGV = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = ARGV[0], ARGV[1]
SIZE = int(ARGV[2]) if len(ARGV) > 2 else 1024
TMP = os.path.join(os.path.dirname(os.path.abspath(OUT)), "bake_tmp")
os.makedirs(TMP, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
shell = next(o for o in bpy.data.objects if o.name.startswith("Left • perforated four-petal vent shell"))
chassis = next(o for o in bpy.data.objects if o.name.startswith("Recessed inner chassis"))
graphite = shell.data.materials[0]

# ── sort the shell's faces into islands (the mesh is a soup of separate pieces) ──
bm = bmesh.new(); bm.from_mesh(shell.data); bm.transform(shell.matrix_world)
bm.faces.ensure_lookup_table()
seen, islands = set(), []
for f in bm.faces:
    if f.index in seen: continue
    st, isl = [f], []; seen.add(f.index)
    while st:
        g = st.pop(); isl.append(g)
        for e in g.edges:
            for h in e.link_faces:
                if h.index not in seen: seen.add(h.index); st.append(h)
    cs = [v.co for g in isl for v in g.verts]
    lo = Vector([min(c[i] for c in cs) for i in range(3)]); hi = Vector([max(c[i] for c in cs) for i in range(3)])
    islands.append((isl, lo, hi))
big = [i for i in islands if len(i[0]) > 1000]
assert len(big) == 4, [len(i[0]) for i in big]
outer = {s: max((i for i in big if (i[1].x + i[2].x) * s > 0), key=lambda i: abs(i[1].x)) for s in (1, -1)}
PY0, PY1 = min(i[1].y for i in big), max(i[2].y for i in big)
PZ0, PZ1 = min(i[1].z for i in big), max(i[2].z for i in big)
def pocket(i):
    isl, lo, hi = i
    if len(isl) > 1000: return False
    c = (lo + hi) / 2
    return 0.0255 < abs(c.x) < 0.0306 and (hi - lo).length < 0.012 and PY0 - 0.001 < c.y < PY1 + 0.001 and PZ0 - 0.001 < c.z < PZ1 + 0.001
drop = set()
for i in islands:
    if len(i[0]) > 1000 or pocket(i):
        drop.update(g.index for g in i[0])
print("islands", len(islands), "dropped faces", len(drop), "of", len(bm.faces))

# ── the flat panels: each outer skin with its pockets filled, dissolved to a handful of faces ──
def panel(isl, side):
    nb = bmesh.new(); vm = {}
    for g in isl:
        vs = []
        for v in g.verts:
            k = (round(v.co.x, 6), round(v.co.y, 6), round(v.co.z, 6))
            if k not in vm: vm[k] = nb.verts.new(v.co)
            vs.append(vm[k])
        try: nb.faces.new(vs)
        except ValueError: pass
    bmesh.ops.remove_doubles(nb, verts=nb.verts, dist=1e-6)
    # every boundary loop but the outline is a pocket: fill them
    loops, used = [], set()
    for e in nb.edges:
        if e.is_boundary and e not in used:
            loop, stack = [], [e]
            while stack:
                x = stack.pop()
                if x in used: continue
                used.add(x); loop.append(x)
                for v in x.verts:
                    for y in v.link_edges:
                        if y.is_boundary and y not in used: stack.append(y)
            loops.append(loop)
    outline = max(loops, key=lambda l: sum(x.calc_length() for x in l))
    for l in loops:
        if l is not outline: bmesh.ops.holes_fill(nb, edges=l, sides=0)
    bmesh.ops.dissolve_limit(nb, angle_limit=math.radians(1.0), verts=nb.verts, edges=nb.edges)
    bmesh.ops.triangulate(nb, faces=nb.faces)
    for f in nb.faces:
        if f.normal.x * side < 0: f.normal_flip()
    for v in nb.verts: v.co.x = side * 0.0302          # a hair proud of the old skin, for a clean bake
    # UVs: the panel's (y, z) mapped into its half of the atlas, seen from outside (never mirrored)
    uv = nb.loops.layers.uv.new("UVMap")
    for f in nb.faces:
        for L in f.loops:
            u = (L.vert.co.y - PY0) / (PY1 - PY0); w = (L.vert.co.z - PZ0) / (PZ1 - PZ0)
            if side < 0: u = 1 - u
            L[uv].uv = ((u * 0.96 + 0.02) * 0.5 + (0.5 if side > 0 else 0.0), w * 0.96 + 0.02)
    me = bpy.data.meshes.new("panel"); nb.to_mesh(me); nb.free()
    return me

low_me = bpy.data.meshes.new("Vent panels • baked")
lb = bmesh.new()
for s in (1, -1):
    m = panel(outer[s][0], s); lb.from_mesh(m); bpy.data.meshes.remove(m)
lb.to_mesh(low_me); lb.free()
low = bpy.data.objects.new("Vent panels • baked", low_me); bpy.context.scene.collection.objects.link(low)
print("panel triangles", len(low_me.polygons))

# ── bake: colour as seen, normals, AO, from the full-detail shell and the chassis behind it ──
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 64
# baked at twice the size and scaled down: baking takes one ray per texel, so this is the antialiasing
img = {k: bpy.data.images.new("vent_" + k, SIZE * 4, SIZE * 2, alpha=False) for k in ("color", "normal", "ao")}
img["normal"].colorspace_settings.name = "Non-Color"; img["ao"].colorspace_settings.name = "Non-Color"
bake_mat = bpy.data.materials.new("bake"); bake_mat.use_nodes = True
tex = bake_mat.node_tree.nodes.new("ShaderNodeTexImage")
low_me.materials.append(bake_mat)
bpy.ops.object.select_all(action="DESELECT")
for o in (shell, chassis): o.select_set(True)
low.select_set(True); bpy.context.view_layer.objects.active = low
bk = sc.render.bake
bk.use_selected_to_active = True; bk.cage_extrusion = 0.004; bk.max_ray_distance = 0.012; bk.margin = 8
for k, typ in (("color", "DIFFUSE"), ("normal", "NORMAL"), ("ao", "AO")):
    tex.image = img[k]; bake_mat.node_tree.nodes.active = tex
    if typ == "DIFFUSE":
        bk.use_pass_direct = False; bk.use_pass_indirect = False; bk.use_pass_color = True
    bpy.ops.object.bake(type=typ)
    img[k].scale(SIZE * 2, SIZE)
    img[k].filepath_raw = os.path.join(TMP, k + ".png"); img[k].file_format = "PNG"; img[k].save()
    print("baked", k)

# colour x AO, in Blender so no extra tools are needed
c = list(img["color"].pixels); a = list(img["ao"].pixels)
for i in range(0, len(c), 4):
    k = 0.55 + 0.45 * a[i]
    c[i] *= k; c[i + 1] *= k; c[i + 2] *= k
final = bpy.data.images.new("Vent panels • color", SIZE * 2, SIZE, alpha=False)
final.pixels = c; final.filepath_raw = os.path.join(TMP, "color_ao.png"); final.file_format = "PNG"; final.save()
nrm = bpy.data.images.load(os.path.join(TMP, "normal.png")); nrm.name = "Vent panels • normal"; nrm.colorspace_settings.name = "Non-Color"

# ── the panels' material ──
low_me.materials.clear()
m = graphite.copy(); m.name = "Graphite • vent panels (baked)"      # the shell's own finish, with the maps added
nt = m.node_tree; p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
for L in list(nt.links):
    if L.to_socket in (p.inputs["Base Color"], p.inputs["Normal"]): nt.links.remove(L)
t1 = nt.nodes.new("ShaderNodeTexImage"); t1.image = final; nt.links.new(t1.outputs["Color"], p.inputs["Base Color"])
t2 = nt.nodes.new("ShaderNodeTexImage"); t2.image = nrm
nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(t2.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], p.inputs["Normal"])
low_me.materials.append(m)

# ── the shell keeps everything but the skins and the pocket walls ──
keep = bmesh.new(); keep.from_mesh(shell.data)
keep.faces.ensure_lookup_table()
bmesh.ops.delete(keep, geom=[keep.faces[i] for i in drop], context="FACES")
keep.to_mesh(shell.data); keep.free()
print("shell faces left", len(shell.data.polygons))

bpy.ops.object.select_all(action="DESELECT")
for o in bpy.context.scene.objects:
    if o.type == "MESH": o.select_set(True)
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_cameras=False, export_lights=False,
                          export_apply=True, export_tangents=True, export_image_format="AUTO")
print("wrote", OUT)
