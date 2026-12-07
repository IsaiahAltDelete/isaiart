# Builds the Spectrum WiFi 5 plug-in pod (Sagemcom MAPV1S) for /equipment.
#
#   blender -b --factory-startup -P equipment/tools/build_pod.py -- <out.glb>
#   then labels/apply_labels.py ("pod") prints the plug-face sticker onto it, and
#   npx -y @gltf-transform/cli@4.1.1 optimize in.glb pod.glb --compress meshopt --texture-compress false --palette false
#
# Shape, from Spectrum's WiFi Pods user guide (product render, front and back line drawings, and its
# "~3 3/4 in wide, ~3 3/8 in tall, ~1 1/2 in deep") and the MAPV1S photo the plug face was laid out from:
#  - a rounded hexagon, points left and right, flat edges top and bottom;
#  - the front is a very shallow six-sided pyramid: a soft crease runs from each corner to the apex,
#    which sits a little above the centre and carries the pinhole status light;
#  - a tight round-over onto a short front cap, a fine parting line, then a housing that tapers
#    strongly toward the wall onto a flat back;
#  - "Spectrum" and its arrowhead moulded low on the front;
#  - on the back a disc with a blue ring of radial vent fins round a printed label, the US blades in
#    its upper half; two Gigabit Ethernet jacks and a row of vent slots on the bottom edge.
# Blender: up +Z, the front faces -Y (glTF +Z after export, like the other models), the wall is +Y.

import bpy, bmesh, math, os, sys
from mathutils import Matrix, Vector

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGV[0] if ARGV else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models", "pod.glb")

H = 0.086            # flat edge to flat edge (3 3/8 in)
R0 = 0.0125          # corner radius of the outline (gives ~95 mm point to point)
ZC = H / 2
YA = -0.0187         # the apex of the front
RISE = 0.0068        # how far the apex stands proud of the face's edge
ZA = ZC + 0.0035     # the apex sits a little above the centre
DF = 0.0016          # the round-over from the face onto the cap
YE = YA + RISE       # the face's edge
YS = YE + DF + 0.0040   # the parting line between the front cap and the housing
TAP = 0.0105         # how much the housing narrows toward the wall, all round
RB = 0.0022          # round-over onto the back
YB = 0.0205          # the flat back (39 mm deep overall, the blades apart)

MATS = {
    "face": ("White • satin front", (0.86, 0.865, 0.87), 0.38, 0.0),
    "shell": ("Off-white molded ABS", (0.83, 0.835, 0.84), 0.45, 0.0),
    "seam": ("Gray • parting line", (0.40, 0.41, 0.43), 0.6, 0.0),
    "back": ("Off-white • back plate", (0.80, 0.805, 0.81), 0.55, 0.0),
    "fins": ("Spectrum blue • base trim", (0.07, 0.27, 0.86), 0.5, 0.0),
    "disc": ("Warm gray • plug face", (0.62, 0.60, 0.56), 0.7, 0.0),
    "logo": ("Pod • subtle molded lettering", (0.33, 0.35, 0.40), 0.45, 0.0),
    "led": ("Blue • status light", (0.70, 0.72, 0.75), 0.25, 0.0),
    "vent": ("Socket & vent darkness", (0.0, 0.0, 0.0), 1.0, 0.0),
    "insert": ("Slate gray molded ABS", (0.18, 0.19, 0.20), 0.55, 0.0),
    "nickel": ("Nickel • connector metal", (0.60, 0.62, 0.65), 0.28, 0.9),
    "gold": ("Gold • contacts", (0.59, 0.34, 0.06), 0.25, 0.8),
}
parts = {}
def add(key, bm):
    parts.setdefault(key, []).append(bm)

def loft(rings, cap0, cap1, smooth=True):
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in ring] for ring in rings]
    N = len(rings[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(N):
            j = (i + 1) % N
            f = bm.faces.new([a[i], a[j], b[j], b[i]]); f.smooth = smooth
    for ring, want in ((vs[0], cap0), (vs[-1], cap1)):
        if want:
            f = bm.faces.new(ring); f.smooth = False
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def rr(w, h, r, n=4):
    r = min(r, w / 2 - 1e-6, h / 2 - 1e-6)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts

def circle(r, n=28, c=(0.0, 0.0)):
    return [(c[0] + r * math.cos(2 * math.pi * k / n), c[1] + r * math.sin(2 * math.pi * k / n)) for k in range(n)]

# ── the outline seen from the front, inset by d: a rounded hexagon whose points always fall in the same
# places (corner arcs of NC+1 points, NE between), so rings loft cleanly. Corner i points at 60i degrees. ──
NC, NE = 12, 8
def outline(d):
    a = H / 2 - d
    r = max(R0 - d, 0.0012)
    P = []
    for i in range(6):
        th = math.radians(60 * i)
        cd = (a - r) / math.cos(math.radians(30))
        cx, cz = cd * math.cos(th), cd * math.sin(th)
        arc = [(cx + r * math.cos(th + math.radians(-30 + 60 * k / NC)), cz + r * math.sin(th + math.radians(-30 + 60 * k / NC))) for k in range(NC + 1)]
        P += arc
        # straight run to the next corner's arc
        th2 = math.radians(60 * (i + 1))
        nx, nz = cd * math.cos(th2) + r * math.cos(th2 - math.radians(30)), cd * math.sin(th2) + r * math.sin(th2 - math.radians(30))
        ex, ez = arc[-1]
        P += [(ex + (nx - ex) * k / (NE + 1), ez + (nz - ez) * k / (NE + 1)) for k in range(1, NE + 1)]
    return [(x, ZC + z) for x, z in P]

def ring3(d, y):
    return [(x, y, z) for x, z in outline(d)]

# ── the front: a six-sided pyramid. Flat shading keeps each side a plane, so the creases run corner to apex ──
edge = ring3(DF, YE)
A = Vector((0, YA, ZA))
bm = bmesh.new()
apex = bm.verts.new(A)
mid = [bm.verts.new(A.lerp(Vector(p), 0.5)) for p in edge]
out = [bm.verts.new(p) for p in edge]
N = len(edge)
for i in range(N):
    j = (i + 1) % N
    bm.faces.new([apex, mid[i], mid[j]]).smooth = False
    bm.faces.new([mid[i], out[i], out[j], mid[j]]).smooth = False
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
add("face", bm)

# round-over onto the cap, and the short cap down to the parting line
rings = []
for k in range(7):
    t = math.radians(90 * k / 6)
    rings.append(ring3(DF * (1 - math.sin(t)), YE + DF * (1 - math.cos(t))))
rings.append(ring3(0.0, YS))
add("face", loft(rings, False, False, True))
# the parting line: a fine dark groove
add("seam", loft([ring3(0.0, YS), ring3(0.00045, YS), ring3(0.00045, YS + 0.0006), ring3(0.0002, YS + 0.0006)], False, False, True))

# the housing: tapers toward the wall, then rolls onto the flat back
Y0, Y1 = YS + 0.0006, YB - RB
rings = [ring3(0.0002, Y0), ring3(0.0002 + 0.001, Y0 + (Y1 - Y0) * 0.1)]
rings += [ring3(0.0002 + TAP * f, Y0 + (Y1 - Y0) * f) for f in (0.35, 0.65, 1.0)]
for k in range(1, 6):
    t = math.radians(90 * k / 5)
    rings.append(ring3(0.0002 + TAP + RB * math.sin(t), Y1 + RB * (1 - math.cos(t))))
add("shell", loft(rings, False, False, True))
add("back", loft([ring3(0.0002 + TAP + RB, YB)], False, True, False))

d_at = lambda y: 0.0002 + TAP * (y - Y0) / (Y1 - Y0)     # inset of the straight, tapered stretch

def frame(origin, U, V, N):
    O, U, V, N = Vector(origin), Vector(U).normalized(), Vector(V).normalized(), Vector(N).normalized()
    return lambda u, v, o: tuple(O + U * u + V * v + N * o)

def prism(face, pts, o0, o1, mat, cap0=False, smooth=False):
    add(mat, loft([[face(u, v, o0) for u, v in pts], [face(u, v, o1) for u, v in pts]], cap0, True, smooth))

def annulus(face, r0, r1, o, mat, c=(0.0, 0.0), n=64):
    add(mat, loft([[face(u, v, o) for u, v in circle(r1, n, c)], [face(u, v, o) for u, v in circle(r0, n, c)]], False, False, False))

# ── the back: blue vent fins round the printed disc, the blades in its upper half ──
BACK = frame((0, YB, ZC), (1, 0, 0), (0, 0, 1), (0, 1, 0))
RD, RF = 0.0235, 0.0292
annulus(BACK, RD, RF + 0.0006, 0.00005, "vent", n=96)              # the gap the fins stand in
prism(BACK, circle(RD, 96), -0.0004, 0.0009, "disc", smooth=True)     # the label disc stands proud
annulus(BACK, RD, RD + 0.0011, 0.0009, "fins", n=96)                 # inner rim of the fin ring
annulus(BACK, RF - 0.0005, RF + 0.0002, 0.0009, "fins", n=96)        # outer rim
for k in range(120):
    a = 2 * math.pi * k / 120
    c, s = math.cos(a), math.sin(a)
    w = 0.00028
    pts = [(c * r - s * q, s * r + c * q) for r, q in ((RD + 0.0009, -w), (RF - 0.0003, -w), (RF - 0.0003, w), (RD + 0.0009, w))]
    prism(BACK, pts, 0.0, 0.0009, "fins")
# the blades: 12.7 mm apart, 6.4 mm wide, 15.9 mm long, in the disc's upper half  (their tip holes: fix_pod_blade_holes.py)
for x in (-0.00635, 0.00635):
    prism(BACK, [(x + u, 0.0115 + v) for u, v in rr(0.0015, 0.0064, 0.0003, 2)], 0.0005, 0.0168, "nickel")
    prism(BACK, [(x + u, 0.0115 + v) for u, v in circle(0.0011, 12)], 0.0009, 0.0016, "nickel", smooth=True)  # the rivet root

# ── the bottom edge: two Gigabit Ethernet jacks, vent slots in front of them ──
zb = lambda y: ZC - (H / 2 - d_at(y))
ym = (Y0 + Y1) / 2
Vb = Vector((0, Y1 - Y0, zb(Y1) - zb(Y0))).normalized()
BOT = frame((0, ym, zb(ym)), (-1, 0, 0), Vb, (0, Vb.z, -Vb.y))   # u reads left to right seen from below, v toward the wall

def rj45(face, u, v):
    prism(face, [(u + a, v + b) for a, b in rr(0.0152, 0.0136, 0.0008, 2)], -0.0010, 0.00022, "insert")
    prism(face, [(u + a, v + b) for a, b in rr(0.0118, 0.0098, 0.0004, 2)], -0.0080, 0.00028, "vent")
    prism(face, [(u - 0.0025, v + 0.0049), (u + 0.0025, v + 0.0049), (u + 0.0025, v + 0.0066), (u - 0.0025, v + 0.0066)], -0.0010, 0.00028, "vent")
    for k in range(8):
        x = u - 0.0042 + k * 0.0012
        prism(face, [(x - 0.00025, v + 0.0026), (x + 0.00025, v + 0.0026), (x + 0.00025, v + 0.0044), (x - 0.00025, v + 0.0044)], 0.0, 0.00032, "gold")

for u in (-0.0086, 0.0086):
    rj45(BOT, u, 0.0035)
for k in range(13):
    u = -0.0132 + k * 0.0022
    prism(BOT, [(u + a, -0.0092 + b) for a, b in rr(0.0010, 0.0062, 0.0004, 2)], -0.0012, 0.00008, "vent")

# ── the front: logo low on the lower side of the pyramid, the light at the apex ──
FONT = bpy.data.fonts.load("C:/Windows/Fonts/arialbd.ttf", check_existing=True)
def text_mesh(s, font, depth):
    cu = bpy.data.curves.new("t", "FONT"); cu.body = s; cu.font = font
    cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.size = 1.0; cu.extrude = depth; cu.resolution_u = 3
    ob = bpy.data.objects.new("t", cu); bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
    return me

def place(me, M, mat):
    me.transform(M)
    b = bmesh.new(); b.from_mesh(me); bpy.data.meshes.remove(me)
    for f in b.faces: f.smooth = False
    add(mat, b)

def logo(width, at, R_, mat, thick=0.0002):
    """'Spectrum' and its arrowhead, `width` wide, centred on `at`."""
    me = text_mesh("Spectrum", FONT, 1.0)
    xs = [v.co.x for v in me.vertices]; x1 = max(xs); xmin = min(xs)
    m = [v.co.y for v in me.vertices if v.co.x > x1 - 0.55]
    top, bot = max(m), min(m); xh = top - bot
    ymin = min(v.co.y for v in me.vertices); ymax = max(v.co.y for v in me.vertices)
    h = 0.75 * xh; w = 0.8 * h; gap = 0.16 * xh
    xmax = x1 + gap + w
    size = width / (xmax - xmin)
    e = thick / 2 / size
    for v in me.vertices: v.co.z *= e
    M = Matrix.Translation(at) @ R_ @ Matrix.Scale(size, 4) @ Matrix.Translation((-(xmin + xmax) / 2, -(ymin + ymax) / 2, 0))
    place(me, M, mat)
    cx = x1 + gap + w / 2; cz = (top + bot) / 2
    tri = [(cx - w / 2, cz - h / 2), (cx + w / 2, cz), (cx - w / 2, cz + h / 2)]
    b = loft([[(u, v, -e) for u, v in tri], [(u, v, e) for u, v in tri]], True, True, False)
    me2 = bpy.data.meshes.new("tri"); b.to_mesh(me2); b.free()
    place(me2, M, mat)

# the lower side of the pyramid: from the apex down to the middle of the bottom edge
Mb = Vector((0, YE, ZC - (H / 2 - DF)))
Vup = (A - Mb).normalized()
U = Vector((1, 0, 0))
Nf = U.cross(Vup).normalized()
if Nf.y > 0: Nf = -Nf
at = Mb.lerp(A, 0.25) + Nf * 0.0001
logo(0.0265, at, Matrix(((U.x, Vup.x, Nf.x), (U.y, Vup.y, Nf.y), (U.z, Vup.z, Nf.z))).to_4x4(), "logo")

# the pinhole light at the apex
LED = frame(A, (1, 0, 0), (0, 0, 1), (0, -1, 0))
prism(LED, circle(0.0007, 20), -0.0006, 0.00006, "led", smooth=True)

# ── one object per material, named like the other models ──
objs = []
for key in MATS:
    if key not in parts: continue
    bm = bmesh.new()
    for b in parts[key]:
        me = bpy.data.meshes.new("tmp"); b.to_mesh(me); b.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    name, col, rough, metal = MATS[key]
    for pool in (bpy.data.objects, bpy.data.meshes, bpy.data.materials):
        if pool.get(name) is not None: pool[name].name = name + "~old"
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if key in ("shell", "face"): me.set_sharp_from_angle(angle=math.radians(30 if key == "shell" else 1))
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*col, 1); p.inputs["Roughness"].default_value = rough; p.inputs["Metallic"].default_value = metal
    if key == "vent": p.inputs["Specular IOR Level"].default_value = 0.0
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); objs.append(ob)
for ob in bpy.context.scene.objects: ob.select_set(False)
for ob in objs: ob.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                          export_normals=True, export_texcoords=False, export_materials="EXPORT", export_cameras=False, export_lights=False)
print("wrote", OUT, len(objs))
