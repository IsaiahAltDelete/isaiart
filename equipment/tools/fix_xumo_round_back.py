# Cleans up the back of the rounded Xumo Stream Box (models/xumo-round.glb) around its ports, keeping the model
# as it was everywhere else.
#
#   blender -b --factory-startup -P equipment/tools/fix_xumo_round_back.py -- <in.glb> <out.glb>
#   then: npx -y @gltf-transform/cli@4.1.1 optimize out.glb xumo-round.glb --compress meshopt --texture-compress false --palette false
#
# The old housing was a low-poly shell with the port pockets hacked into its curved back, which shaded as
# lumps and let the Ethernet jack poke through. Here:
#  - the housing is rebuilt as a dense loft of its own measured profile (same shape), with one clean recessed
#    port band and real openings cut by boolean; the outer surface takes smooth normals from the uncut loft,
#  - the openings get dark linings; every other part (jacks, pins, feet, logo) is kept as it was,
#  - the printed legends are wrapped onto the curved back instead of floating flat in front of it,
#  - the stretch of case seam that ran straight through the ports is removed.
# Blender: up +Z, the back is +Y here (glTF -Z).

import bpy, bmesh, math, sys
from mathutils import Vector
from mathutils.bvhtree import BVHTree

A = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = A[0], A[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
obs = {o.name: o for o in bpy.data.objects if o.type == "MESH"}
def find(prefix): return next(o for n, o in obs.items() if n.startswith(prefix))
for o in obs.values():                                   # bake transforms so every mesh is in world space
    o.data.transform(o.matrix_world); o.matrix_world = o.matrix_world.Identity(4)

# ── the shell's profile, measured off the housing: (z, half-size of the straight sides) ──
PROF = [(0.0010, 0.0460), (0.0022, 0.0495), (0.0030, 0.0509), (0.0042, 0.0521), (0.0055, 0.0531), (0.0061, 0.0536),
        (0.0067, 0.0538), (0.0074, 0.0541), (0.0130, 0.0541), (0.0142, 0.0539), (0.0149, 0.0538), (0.0155, 0.0534),
        (0.0161, 0.0532), (0.0168, 0.0528), (0.0180, 0.0520), (0.0184, 0.0516), (0.0187, 0.0510), (0.0191, 0.0504),
        (0.0194, 0.0496), (0.0208, 0.0466)]
def _pchip():
    """A smooth, monotone-preserving curve through the measured points (no flats or ripples between them)."""
    xs = [p[0] for p in PROF]; ys = [p[1] for p in PROF]; n = len(xs)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]; d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0: m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    return xs, ys, h, m
_X, _Y, _H, _M = _pchip()
def ext(z):
    if z <= _X[0]: return _Y[0]
    if z >= _X[-1]: return _Y[-1]
    i = max(k for k in range(len(_X) - 1) if _X[k] <= z)
    t = (z - _X[i]) / _H[i]
    h00, h10, h01, h11 = 2*t**3 - 3*t**2 + 1, t**3 - 2*t**2 + t, -2*t**3 + 3*t**2, t**3 - t**2
    return h00 * _Y[i] + h10 * _H[i] * _M[i] + h01 * _Y[i + 1] + h11 * _H[i] * _M[i + 1]
def radius(e): return 0.0215 - 0.37 * (0.0541 - e)

# a dense loft of that profile (simple: sample each ring as a rounded square by angle)
def rounded_square(e, r, N=256):
    out = []
    for k in range(N):
        th = 2 * math.pi * k / N
        dx, dy = math.cos(th), math.sin(th)
        # ray from the centre to the rounded square's edge
        lo, hi = 0.0, e * 1.5
        for _ in range(40):
            m = (lo + hi) / 2; x, y = abs(dx * m), abs(dy * m)
            qx, qy = max(x - (e - r), 0), max(y - (e - r), 0)
            inside = (x <= e and y <= e) and (qx * qx + qy * qy <= r * r)
            lo, hi = (m, hi) if inside else (lo, m)
        out.append((dx * lo, dy * lo))
    return out
zs = [PROF[0][0] + (PROF[-1][0] - PROF[0][0]) * k / 120 for k in range(121)]
bm = bmesh.new()
rings = [[bm.verts.new((x, y, z)) for x, y in rounded_square(ext(z), radius(ext(z)))] for z in zs]
N = len(rings[0])
for a, b in zip(rings, rings[1:]):
    for i in range(N):
        j = (i + 1) % N
        bm.faces.new([a[i], a[j], b[j], b[i]]).smooth = True
bm.faces.new(rings[-1]); bm.faces.new(list(reversed(rings[0])))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
ref_me = bpy.data.meshes.new("ref"); bm.to_mesh(ref_me); bm.free()
for p in ref_me.polygons: p.use_smooth = True
ref = bpy.data.objects.new("ref", ref_me); bpy.context.scene.collection.objects.link(ref)
bvh = BVHTree.FromObject(ref, bpy.context.evaluated_depsgraph_get())

# ── 1. a new housing: the same shell, dense, with one clean recessed port band and real port openings ──
hous = find("Rounded pillow housing")
mat = hous.data.materials[0]
BAND = dict(x0=-0.0345, x1=0.0352, z0=0.0035, z1=0.0160, r=0.0024, floor=0.0527)   # the band the ports sit in
def outline_rr(cx, cz, w, h, r, n=6):
    pts = []
    for ax, az, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            t = math.radians(a0 + 90 * k / n)
            pts.append((cx + ax + r * math.cos(t), cz + az + r * math.sin(t)))
    return pts
def cutter(pts, y0, y1):
    cb = bmesh.new()
    r0 = [cb.verts.new((x, y0, z)) for x, z in pts]; r1 = [cb.verts.new((x, y1, z)) for x, z in pts]
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        cb.faces.new([r0[i], r0[j], r1[j], r1[i]])
    cb.faces.new(r0); cb.faces.new(list(reversed(r1)))
    bmesh.ops.recalc_face_normals(cb, faces=cb.faces)
    me = bpy.data.meshes.new("cut"); cb.to_mesh(me); cb.free()
    ob = bpy.data.objects.new("cut", me); bpy.context.scene.collection.objects.link(ob)
    return ob
CW = BAND["x1"] - BAND["x0"]; CH = BAND["z1"] - BAND["z0"]
band_pts = outline_rr((BAND["x0"] + BAND["x1"]) / 2, (BAND["z0"] + BAND["z1"]) / 2, CW, CH, BAND["r"])
PORTS = [  # openings through the band floor: (outline, depth to the back wall)
    (outline_rr(0.0260, 0.0105, 0.0110, 0.0096, 0.0003, 2), 0.0467),         # Ethernet, to its socket's back wall
    ([(0.0072, 0.0133), (-0.0072, 0.0133), (-0.0072, 0.0094), (-0.0055, 0.0077), (0.0055, 0.0077), (0.0072, 0.0094)], 0.0470),  # HDMI
    ([(-0.0267 + 0.0033 * math.cos(2 * math.pi * k / 32), 0.0105 + 0.0033 * math.sin(2 * math.pi * k / 32)) for k in range(32)], 0.0450),  # power
]
new_me = ref_me.copy(); new_me.name = "Rounded pillow housing"
new_ob = bpy.data.objects.new("Rounded pillow housing", new_me); bpy.context.scene.collection.objects.link(new_ob)
cuts = [cutter(band_pts, BAND["floor"], 0.060)] + [cutter(pts, d, BAND["floor"] + 0.0005) for pts, d in PORTS]
for k, c in enumerate(cuts):
    m = new_ob.modifiers.new("c%d" % k, "BOOLEAN"); m.operation = "DIFFERENCE"; m.object = c; m.solver = "EXACT"
    with bpy.context.temp_override(object=new_ob, active_object=new_ob):
        bpy.ops.object.modifier_apply(modifier=m.name)
for c in cuts: bpy.data.objects.remove(c)
new_me.set_sharp_from_angle(angle=math.radians(35))
# the outer surface shades from the uncut shell; the band and the openings keep their own crisp normals
vg = new_ob.vertex_groups.new(name="outer")
outer = [v.index for v in new_me.vertices if (lambda r: r[3] is not None and r[3] < 0.00004)(bvh.find_nearest(v.co))
         and not (BAND["x0"] - 0.0002 < v.co.x < BAND["x1"] + 0.0002 and BAND["z0"] - 0.0002 < v.co.z < BAND["z1"] + 0.0002 and v.co.y > 0.04)]
vg.add(outer, 1.0, "REPLACE")
dt = new_ob.modifiers.new("dt", "DATA_TRANSFER")
dt.object = ref; dt.use_loop_data = True; dt.data_types_loops = {"CUSTOM_NORMAL"}
dt.loop_mapping = "POLYINTERP_NEAREST"; dt.vertex_group = vg.name
with bpy.context.temp_override(object=new_ob, active_object=new_ob):
    bpy.ops.object.modifier_apply(modifier=dt.name)
for g in list(new_ob.vertex_groups): new_ob.vertex_groups.remove(g)
new_me.materials.clear(); new_me.materials.append(mat)
bpy.data.objects.remove(hous); bpy.data.objects.remove(ref)
hous = new_ob
print("new housing", len(new_me.vertices), "verts")

# the openings' dark linings: walls and a back, open at the front
dark = find("Case seam").data.materials[0]
lb = bmesh.new()
for pts, d in PORTS:
    r0 = [lb.verts.new((x, d, z)) for x, z in pts]; r1 = [lb.verts.new((x, BAND["floor"] + 0.00002, z)) for x, z in pts]
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        lb.faces.new([r0[i], r0[j], r1[j], r1[i]])
    lb.faces.new(list(reversed(r0)))
lme = bpy.data.meshes.new("Port linings"); lb.to_mesh(lme); lb.free(); lme.materials.append(dark)
for p in lme.polygons: p.use_smooth = False
lob = bpy.data.objects.new("Port linings", lme); bpy.context.scene.collection.objects.link(lob)

# ── 3. legends wrapped onto the back's curve ──
leg = find("Ethernet")
if "contact" in leg.name: leg = next(o for n, o in obs.items() if n.startswith("Ethernet") and "contact" not in n)
for v in leg.data.vertices:
    if v.co.y > 0.045:
        v.co.z += 0.0006
        v.co.y = ext(v.co.z) + 0.00015

# ── 4. no seam line through the port band ──
seam = find("Case seam")
bm = bmesh.new(); bm.from_mesh(seam.data)
drop = [v for v in bm.verts if v.co.y > 0.040 and BAND["x0"] - 0.0015 < v.co.x < BAND["x1"] + 0.0015 and v.co.z < 0.0096 and v.co.z > 0.0084]
bmesh.ops.delete(bm, geom=drop, context="VERTS")
bm.to_mesh(seam.data); bm.free()
print("seam verts dropped", len(drop))

for o in bpy.context.scene.objects: o.select_set(o.type == "MESH")
bpy.context.view_layer.objects.active = hous
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                          export_normals=True, export_texcoords=True, export_materials="EXPORT", export_cameras=False, export_lights=False)
print("wrote", OUT)
