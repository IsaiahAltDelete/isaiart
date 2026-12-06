# Builds the Arris Touchstone TM1602A voice modem for /equipment (models/tm1602.glb).
#
#   blender -b --factory-startup -P equipment/tools/build_tm1602.py -- <out.glb>
#
# From photos of a TM1602A and the front and rear panel drawings in Arris's TM1602 user guide.
# Size from the Arris datasheet: 7.1 x 1.8 x 7.1 in (H x W x D; 18.1 x 4.6 x 18.0 cm). It is built lying
# flat, the way the guide draws its panels, then stood up on its left end, the way it sits on a desk:
# TM1602 at the top of the front, ARRIS reading upward, the wall-mount face on the right.
#  - A dark, slightly textured case, square in plan, its front edge bowed out a little and rounded
#    harder at the front corners than the back. Its edges are rounded over top and bottom.
#  - The top and the bottom are perforated with a square grid of small round holes (one hole cell,
#    repeated, cut out with alpha over a black inner plate), short of a plain border.
#  - Front: five light pipes (Tel 2, Tel 1, Online, US/DS, Power) with angled names and icons,
#    the ARRIS wordmark and arrow, and "TM1602".
#  - Back, from the right seen from behind: Tel 1 and Tel 2 (grey), Reset, Ethernet (yellow, with
#    its link and activity lights), the Cable F connector, a small model sticker and the figure-8 power inlet.
#  - Bottom: four round rubber feet, two keyhole slots for wall mounting, the rating label and the
#    911 notice. Four little posts on the left end are what it stands on.
# Blender: up +Z, the front faces -Y (glTF +Z after export, like the other models).
# Every serial and MAC on its labels is made up (tools/labels/make_labels.py).

import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector, Matrix

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGV[0] if ARGV else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models", "tm1602.glb")
LABELS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "labels")
import tempfile
TMP = os.path.join(tempfile.gettempdir(), "tm1602_build")

W, D = 0.181, 0.180        # width (X) and depth (Y)
ZF, ZT = 0.0025, 0.046     # bottom of the case (over the feet) and its top
RE = 0.0060                # round-over of the top and bottom edges
RF, RR = 0.0100, 0.0050    # plan corner radii, front and back
BOW = 0.0030               # the front edge bows out this much at the middle
ZC = (ZF + ZT) / 2         # middle of the edge faces

MATS = {
    "body": ("Graphite • matte textured case", (0.011, 0.012, 0.013), 0.62, 0.0),
    "perf": ("Graphite • perforated top and bottom", (0.011, 0.012, 0.013), 0.62, 0.0),
    "dark": ("Socket & vent darkness", (0.0, 0.0, 0.0), 1.0, 0.0),
    "rubber": ("Rubber • feet", (0.014, 0.014, 0.015), 0.85, 0.0),
    "grey": ("Grey • phone jacks", (0.30, 0.31, 0.32), 0.45, 0.0),
    "yellow": ("Ethernet • yellow jack", (0.80, 0.52, 0.02), 0.35, 0.0),
    "gold": ("Gold • contacts", (0.59, 0.34, 0.06), 0.25, 0.8),
    "nickel": ("Nickel • connector metal", (0.50, 0.53, 0.57), 0.28, 0.85),
    "insulator": ("Cable • white dielectric", (0.80, 0.80, 0.78), 0.5, 0.0),
    "inlet": ("Gloss black • power inlet", (0.006, 0.006, 0.007), 0.25, 0.0),
    "link": ("Green • Ethernet link light", (0.20, 0.60, 0.18), 0.3, 0.0),
    "act": ("Amber • Ethernet activity light", (0.85, 0.50, 0.05), 0.3, 0.0),
    "sticker": ("White • label stock", (0.86, 0.875, 0.89), 0.6, 0.0),
    "ink": ("Black • label print", (0.01, 0.01, 0.01), 0.5, 0.0),
}
LAMPS = ["Tel 2", "Tel 1", "Online", "US/DS", "Power"]        # left to right, seen from the front
LAMP_X = [0.0265, 0.035, 0.0435, 0.052, 0.0605]
for n in LAMPS:
    MATS["lamp " + n] = (n + " • front lamp", (0.16, 0.42, 0.20), 0.3, 0.0)
parts = {}
def add(key, bm): parts.setdefault(key, []).append(bm)

# ───────────── plan outline ─────────────
SEG = dict(corner=12, rear=24, side=36, front=48)
def outline(d):
    """The plan outline inset by d, counter-clockwise from the back right; the same point count at any d."""
    hx, hy = W / 2 - d, D / 2 - d
    rf, rr = max(RF - d, 0.0008), max(RR - d, 0.0008)
    pts = []
    def arc(cx, cy, r, a0):
        for k in range(SEG["corner"]):
            a = math.radians(a0 + 90 * k / SEG["corner"])
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    def edge(p, q, n):
        for k in range(n):
            t = k / n
            pts.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    arc(hx - rr, hy - rr, rr, 0)                         # back right
    edge((hx - rr, hy), (-hx + rr, hy), SEG["rear"])
    arc(-hx + rr, hy - rr, rr, 90)                       # back left
    edge((-hx, hy - rr), (-hx, -hy + rf), SEG["side"])
    arc(-hx + rf, -hy + rf, rf, 180)                     # front left
    edge((-hx + rf, -hy), (hx - rf, -hy), SEG["front"])
    arc(hx - rf, -hy + rf, rf, 270)                      # front right
    edge((hx, -hy + rf), (hx, hy - rr), SEG["side"])
    out = []
    for x, y in pts:
        w = min(max((-y - (hy - 2 * rf)) / (2 * rf), 0.0), 1.0)
        out.append((x, y - BOW * (1 - (x / hx) ** 2) * w))
    return out

def front_y(x):
    hx = W / 2
    return -D / 2 - BOW * (1 - (x / hx) ** 2)
def front_n(x):
    hx = W / 2
    return Vector((-2 * BOW * x / hx ** 2, -1, 0)).normalized()

# ───────────── the case: one closed mesh, perforated top and bottom ─────────────
def case_mesh():
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    rings = []
    for a in (0, 15, 30, 45, 60, 75, 90):                # bottom round-over, then up the wall, then the top one
        ph = math.radians(a)
        rings.append((RE * (1 - math.sin(ph)), ZF + RE * (1 - math.cos(ph))))
    for a in (90, 75, 60, 45, 30, 15, 0):
        ph = math.radians(a)
        rings.append((RE * (1 - math.sin(ph)), ZT - RE * (1 - math.cos(ph))))
    vs = [[bm.verts.new((x, y, z)) for x, y in outline(d)] for d, z in rings]
    N = len(vs[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(N):
            j = (i + 1) % N
            f = bm.faces.new([a[i], a[j], b[j], b[i]]); f.smooth = True; f.material_index = 0
    def cap(ring, z, flip):
        """A plain border, then the perforated field: a whole number of hole cells, its UVs counting cells."""
        inner = []
        for v in ring:
            px, py = v.co.x - FX0, v.co.y - FY0
            t = min(FHX / max(abs(px), 1e-9), FHY / max(abs(py), 1e-9))
            inner.append(bm.verts.new((FX0 + px * t, FY0 + py * t, z)))
        for i in range(N):
            j = (i + 1) % N
            q = [ring[i], ring[j], inner[j], inner[i]]
            f = bm.faces.new(q if not flip else q[::-1]); f.material_index = 0; f.smooth = False
        f = bm.faces.new(inner if not flip else inner[::-1]); f.material_index = 1; f.smooth = False
        for L in f.loops:
            L[uv].uv = ((L.vert.co.x - (FX0 - FHX)) / PITCH, (L.vert.co.y - (FY0 - FHY)) / PITCH)
    cap(vs[0], ZF, True)
    cap(vs[-1], ZT, False)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

# the hole grid: one hole cell, repeated. The field is 49 x 48 cells, short of a plain border.
PITCH, HOLE = 0.0033, 0.00095
FHX, FHY = 49 * PITCH / 2, 48 * PITCH / 2
FX0, FY0 = 0.0, 0.0030
def hole_tile(size=64):
    s = (np.arange(size) + 0.5) / size - 0.5
    X, Y = np.meshgrid(s, s)
    r = np.sqrt(X ** 2 + Y ** 2) * PITCH
    a = np.clip((r - HOLE) / (PITCH / size) + 0.5, 0.0, 1.0)
    img = bpy.data.images.new("tm1602 hole cell", size, size, alpha=True)
    srgb = [c ** (1 / 2.2) for c in MATS["body"][1]]
    px = np.empty((size, size, 4), dtype=np.float32)
    px[..., 0], px[..., 1], px[..., 2] = srgb
    px[..., 3] = a
    img.pixels.foreach_set(px.ravel())
    os.makedirs(TMP, exist_ok=True)
    img.filepath_raw = os.path.join(TMP, "hole_cell.png"); img.file_format = "PNG"; img.save()
    return img

FEET = [(-0.0805, 0.073), (0.0825, 0.073), (-0.0805, -0.077), (0.0825, -0.077)]
KEYS = [(-0.0545, -0.002), (0.0525, -0.002)]
img_cell = hole_tile()

# ───────────── helpers ─────────────
def frame(n):
    t1 = Vector((0, 0, 1)).cross(n)
    if t1.length < 1e-6: t1 = Vector((1, 0, 0))
    t1.normalize()
    return t1, n.cross(t1).normalized()

def prism_at(P, n, poly, out, inn, t1=None, t2=None):
    if t1 is None: t1, t2 = frame(n)
    bm = bmesh.new()
    top = [bm.verts.new(P + t1 * u + t2 * v + n * out) for u, v in poly]
    bot = [bm.verts.new(P + t1 * u + t2 * v - n * inn) for u, v in poly]
    N = len(poly)
    bm.faces.new(top); bm.faces.new(list(reversed(bot)))
    for i in range(N):
        j = (i + 1) % N
        bm.faces.new([top[i], bot[i], bot[j], top[j]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def rect(cu, cv, su, sv):
    return [(cu - su / 2, cv - sv / 2), (cu + su / 2, cv - sv / 2), (cu + su / 2, cv + sv / 2), (cu - su / 2, cv + sv / 2)]
def rrpoly(w, h, r, n=4, du=0.0, dv=0.0):
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((du + cx + r * math.cos(a), dv + cy + r * math.sin(a)))
    return pts
def circ(r, n=24, du=0.0, dv=0.0):
    return [(du + r * math.cos(2 * math.pi * k / n), dv + r * math.sin(2 * math.pi * k / n)) for k in range(n)]

def lathe(P, n, profile, seg=40, cap=None):
    """Revolve (r, h) points round the axis through P along n (h outward)."""
    t1, t2 = frame(n)
    bm = bmesh.new()
    rings = [[bm.verts.new(P + n * h + (t1 * math.cos(2 * math.pi * k / seg) + t2 * math.sin(2 * math.pi * k / seg)) * r)
              for k in range(seg)] for r, h in profile]
    for a, b in zip(rings, rings[1:]):
        for k in range(seg):
            j = (k + 1) % seg
            f = bm.faces.new([a[k], a[j], b[j], b[k]]); f.smooth = True
    if cap is not None:
        c = bm.verts.new(P + n * cap)
        for k in range(seg):
            bm.faces.new([rings[-1][k], rings[-1][(k + 1) % seg], c]).smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def merge(bms):
    out = bmesh.new()
    me = bpy.data.meshes.new("tmp")
    for b in bms:
        b.to_mesh(me); out.from_mesh(me); b.free()
    bpy.data.meshes.remove(me)
    return out

# ───────────── materials and objects ─────────────
_mat = {}
def material(key):
    if key in _mat: return _mat[key]
    name, col_, rough, metal = MATS[key]
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*col_, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if key == "dark":
        p.inputs["Specular IOR Level"].default_value = 0.0
    if key == "perf":
        tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img_cell; tex.extension = "REPEAT"
        nt.links.new(tex.outputs["Color"], p.inputs["Base Color"])
        rnd = nt.nodes.new("ShaderNodeMath"); rnd.operation = "ROUND"
        nt.links.new(tex.outputs["Alpha"], rnd.inputs[0]); nt.links.new(rnd.outputs[0], p.inputs["Alpha"])
        if hasattr(m, "surface_render_method"): m.surface_render_method = "DITHERED"
    m.diffuse_color = (*col_, 1)
    _mat[key] = m
    return m

col = bpy.data.collections.get("tm1602 build") or bpy.data.collections.new("tm1602 build")
if col.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(col)
for o in list(col.objects): bpy.data.objects.remove(o)

def obj(name, bm, mats):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for k in mats: me.materials.append(material(k))
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob

case = obj(MATS["body"][0], case_mesh(), ["body", "perf"])
case.data.set_sharp_from_angle(angle=math.radians(35))

# the black plates the holes look onto
def plate(z):
    bm = bmesh.new()
    ring = [bm.verts.new((x, y, z)) for x, y in outline(RE + 0.0012)]
    bm.faces.new(ring)
    return bm
add("dark", plate(ZT - 0.0018)); add("dark", plate(ZF + 0.0018))

# ───────────── front ─────────────
for name, x in zip(LAMPS, LAMP_X):
    P = Vector((x, front_y(x), 0.03475)); n = front_n(x)
    add("lamp " + name, prism_at(P, n, rect(0, 0, 0.0013, 0.0065), 0.00025, 0.001))

# ───────────── back (+Y), seen from behind the right end is +X ─────────────
YB = D / 2
NB = Vector((0, 1, 0))
ZJ = 0.0242
def back(x, z=ZJ): return Vector((x, YB, z))
T1, T2 = frame(NB)     # t1 = (-1, 0, 0): the viewer's right from behind; t2 = up

def jack(x, mat, hw, hh, ow, oh, notch, proud, lights=False):
    """A jack's coloured face a little proud of the back, its opening, the dark socket and gold contacts."""
    P = back(x)
    oL, oR, oB, oT = -ow / 2, ow / 2, -oh / 2, oh / 2
    for poly in (rect(0, (oT + hh / 2) / 2, hw, hh / 2 - oT), rect(0, (oB - hh / 2) / 2, hw, hh / 2 + oB),
                 rect((oL - hw / 2) / 2, 0, hw / 2 + oL, oh), rect((oR + hw / 2) / 2, 0, hw / 2 - oR, oh)):
        add(mat, prism_at(P, NB, poly, proud, 0.001, T1, T2))
    nw, nh = notch
    # the socket: a dark box behind the opening, with the latch notch at the bottom
    add("dark", prism_at(P + NB * (proud - 0.0045), NB, rect(0, 0, ow + 0.0002, oh + 0.0002), 0.0, 0.002, T1, T2))
    for poly in (rect(-ow / 2 + 0.0004, 0, 0.0008, oh), rect(ow / 2 - 0.0004, 0, 0.0008, oh), rect(0, oh / 2 - 0.0004, ow, 0.0008)):
        add(mat, prism_at(P + NB * proud, NB, poly, 0.0, 0.0045, T1, T2))
    for poly in (rect(-(ow + nw) / 4, -oh / 2 + 0.0008, (ow - nw) / 2, 0.0016), rect((ow + nw) / 4, -oh / 2 + 0.0008, (ow - nw) / 2, 0.0016)):
        add(mat, prism_at(P + NB * proud, NB, poly, 0.0, 0.0045, T1, T2))
    k8 = 8 if ow > 0.010 else 4
    for k in range(k8):
        add("gold", prism_at(P + NB * (proud - 0.003), NB, rect((k - (k8 - 1) / 2) * 0.00102, oh / 2 - 0.0013, 0.00052, 0.0014), 0.0, 0.0015, T1, T2))
    if lights:
        add("link", prism_at(P, NB, rect(-hw / 2 + 0.0019, hh / 2 - 0.0015, 0.0022, 0.0014), proud + 0.0002, 0.0, T1, T2))
        add("act", prism_at(P, NB, rect(hw / 2 - 0.0019, hh / 2 - 0.0015, 0.0022, 0.0014), proud + 0.0002, 0.0, T1, T2))

jack(0.0735, "grey", 0.0118, 0.0108, 0.0096, 0.0068, (0.0036, 0.0012), 0.0010)       # Tel 1
jack(0.0625, "grey", 0.0118, 0.0108, 0.0096, 0.0068, (0.0036, 0.0012), 0.0010)       # Tel 2
jack(0.0385, "yellow", 0.0160, 0.0140, 0.0118, 0.0085, (0.0062, 0.0018), 0.0012, lights=True)   # Ethernet

# reset: a pinhole in a small dark ring
P = back(0.051)
add("dark", prism_at(P, NB, circ(0.0016, 24), 0.00015, 0.0005, T1, T2))
add("nickel", prism_at(P - NB * 0.0015, NB, circ(0.0006, 12), 0.0017, 0.0, T1, T2))

# Cable: an F connector, hex nut and threaded barrel, white dielectric and the centre pin
P = back(-0.014)
hexr = 0.0055 / math.cos(math.radians(30))
add("nickel", prism_at(P, NB, [(hexr * math.cos(math.radians(30 + 60 * k)), hexr * math.sin(math.radians(30 + 60 * k))) for k in range(6)], 0.0032, 0.0005, T1, T2))
prof = [(0.0040, 0.0030)]
h = 0.0032
while h < 0.0118:
    prof += [(0.0047, h + 0.0001), (0.0047, h + 0.0004), (0.0043, h + 0.0007), (0.0043, h + 0.0008)]
    h += 0.0008
prof += [(0.0047, 0.0122), (0.0046, 0.0126), (0.0040, 0.0127), (0.0032, 0.0127), (0.0032, 0.0112)]
add("nickel", lathe(P, NB, prof, 40))
add("insulator", lathe(P, NB, [(0.0032, 0.0112), (0.0032, 0.0114), (0.0009, 0.0114), (0.0009, 0.0100)], 32, cap=0.0100))
add("nickel", lathe(P, NB, [(0.00042, 0.0100), (0.00042, 0.0140), (0.0002, 0.0143)], 12, cap=0.0143))

# Power: a figure-8 (C8) inlet in a shallow frame
P = back(-0.0505)
add("inlet", prism_at(P, NB, rrpoly(0.0172, 0.0118, 0.0014), 0.0008, 0.001, T1, T2))
fig8 = []
for cx, a0 in ((0.0027, -90), (-0.0027, 90)):
    for k in range(17):
        a = math.radians(a0 + 180 * k / 16)
        fig8.append((cx + 0.0032 * math.cos(a), 0.0032 * math.sin(a)))
add("dark", prism_at(P, NB, fig8, 0.00085, 0.0, T1, T2))
for cx in (0.0027, -0.0027):
    add("nickel", prism_at(P + NB * 0.0009, NB, circ(0.0008, 16, du=cx), 0.0, -0.0001, T1, T2))
    add("nickel", lathe(P + T1 * cx - NB * 0.004, NB, [(0.0008, 0.0), (0.0008, 0.0046), (0.0005, 0.0050)], 16, cap=0.0050))

# the model sticker between Cable and Power (datasheet rear photo): plain stock, barcode bars, no real numbers
P = back(-0.0322, ZC)
add("sticker", prism_at(P, NB, rect(0, 0, 0.0115, 0.0250), 0.00022, 0.0001, T1, T2))
import random as _r
_r.seed(1602)
for v0 in (0.0062, -0.0018):
    u = -0.0045
    while u < 0.0045:
        wb = _r.choice((0.00022, 0.00022, 0.00044, 0.00066))
        add("ink", prism_at(P, NB, rect(v0 * 0 + u + wb / 2, v0, wb, 0.0040), 0.00027, 0.0, T1, T2)); u += wb + _r.choice((0.00022, 0.00044))
for v in (-0.0078, -0.0095):
    add("ink", prism_at(P, NB, rect(0.0, v, 0.0085, 0.0007), 0.00027, 0.0, T1, T2))

# ───────────── bottom ─────────────
ZDN = Vector((0, 0, -1))
X1, Y1 = Vector((1, 0, 0)), Vector((0, 1, 0))
for x, y in FEET:
    add("rubber", lathe(Vector((x, y, ZF + 0.0003)), ZDN, [(0.0060, 0.0), (0.0060, ZF + 0.0003 - 0.0006), (0.0054, ZF + 0.0003)], 40, cap=ZF + 0.0003))
for x, y in KEYS:
    P = Vector((x, y, ZF))
    add("body", prism_at(P, ZDN, rrpoly(0.0200, 0.0190, 0.004, du=-0.001), 0.0006, 0.0003, X1, Y1))
    key = circ(0.0042, 28, du=0.0015)
    add("dark", prism_at(P, ZDN, key, 0.00065, 0.0, X1, Y1))
    add("dark", prism_at(P, ZDN, rect(-0.0035, 0.0, 0.0075, 0.0042), 0.00065, 0.0, X1, Y1))
    add("dark", prism_at(P, ZDN, circ(0.0013, 16, du=-0.0072), 0.00065, 0.0, X1, Y1))
# four posts on the left end: it stands on them, upright
POST = 0.0022
for y in (0.061, -0.067):
    for z in (0.0105, ZF + ZT - 0.0105):
        add("rubber", lathe(Vector((-W / 2 + 0.0004, y, z)), Vector((-1, 0, 0)), [(0.0035, 0.0), (0.0035, 0.0016), (0.0029, POST)], 32, cap=POST))

for key, bms in parts.items():
    obj(MATS[key][0], merge(bms), [key])

# ───────────── labels ─────────────
try:
    if LABELS not in sys.path: sys.path.insert(0, LABELS)
    if "decal" in sys.modules: del sys.modules["decal"]
    import decal as Dc, json
    man = json.load(open(os.path.join(LABELS, "png", "labels.json"), encoding="utf-8"))
    for name, C, N, U, w, nx, ny, alpha in (
            ("tm1602-front", (0.0, -D / 2 - BOW, ZC), (0, -1, 0), (0, 0, 1), 0.151, 120, 12, True),
            ("tm1602-seam", (0.0, -D / 2 - BOW, ZC), (0, -1, 0), (0, 0, 1), 0.151, 120, 12, True),
            ("tm1602-rear", (0.0, YB, 0.0115), (0, 1, 0), (0, 0, 1), 0.170, 80, 3, True),
            ("tm1602-label", (0.0015, 0.047, ZF), (0, 0, -1), (0, -1, 0), 0.089, 10, 6, False),
            ("tm1602-911", (-0.041, -0.0495, ZF), (0, 0, -1), (0, -1, 0), 0.041, 6, 8, False)):
        m = man[name]
        Dc.decal(col, name, os.path.join(LABELS, "png", name + ".png"), C, N, U, w, w * m["h"] / m["w"],
                 radius=0.0, nx=nx, ny=ny, lift=0.00008 if alpha else 0.0001, reach=0.03, rough=0.55, alpha=alpha,
                 tol=0.004, spec=0.5, targets=[case])
    print("labels ok")
except Exception as e:
    import traceback; traceback.print_exc()
    print("labels failed:", repr(e))

# ───────────── stand it up ─────────────
# Built lying down, the way the guide draws its panels; it really stands on its left end, so the front's
# right end (TM1602) goes to the top and the wall-mount face (feet, keyholes, labels) becomes the right side.
objs = [o for o in col.objects if o.type == "MESH"]
UP = Matrix.Translation((0, 0, W / 2 + POST - 0.0004)) @ Matrix.Rotation(math.radians(-90), 4, "Y")
for o in objs:
    o.data.transform(UP @ o.matrix_world); o.matrix_world = Matrix.Identity(4)

# ───────────── export ─────────────
for o in bpy.context.scene.objects: o.select_set(False)
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.export_scene.gltf(filepath=os.path.abspath(OUT), export_format="GLB", use_selection=True, export_yup=True,
                          export_apply=True, export_normals=True, export_texcoords=True, export_materials="EXPORT",
                          export_cameras=False, export_lights=False, export_image_format="AUTO",
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=10,
                          export_draco_position_quantization=14, export_draco_normal_quantization=9,
                          export_draco_texcoord_quantization=12)
print("wrote", os.path.abspath(OUT), os.path.getsize(os.path.abspath(OUT)), len(objs), "objects")
