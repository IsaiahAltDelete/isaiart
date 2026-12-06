# Builds the Spectrum WiFi 5 "Wave 2" router (RAC2V1K / RAC2V1S / RAC2V1A) for /equipment.
# Back panel, top, bottom and print re-measured from photos of a RAC2V2S (Sagemcom FAST5280) on 2026-12-06.
# Replaces build_wave2.py (a from-scratch rebuild).
#
# Runs inside Blender (the Blender MCP, or blender -b --factory-startup -P this.py -- <out.glb>).
# Writes a Draco-compressed GLB.
#
# Shape, from Spectrum's product render (manuals.plus) and an eBay seller's photo of the back:
#  - a squircle-section tower, waisted low and flaring hard in its top third, with a crisp, tight
#    round-over onto a flat top;
#  - it stands across a dark groove on a separate base (about a fifth of the height) whose walls
#    flare out toward four corner feet;
#  - a short saturated-blue light in the groove at the front right, "Spectrum" on the base's front;
#  - leaf-shaped vent slots cut through the shell, crossed into an X / four-petal lattice. On each
#    side they run in a wave: a band under the top that is deepest at the front, and a field over
#    the base that climbs highest at the front. There are more on the base's sides and back corners,
#    and in a band across the top of the back.
#  - On the back: barcode and credentials stickers, RESET pinhole, WPS button, a stacked module of
#    four blue Ethernet jacks in a silver shield numbered 4-1 from the top, the yellow Internet jack,
#    and USB over POWER in the base, with printed small print beside them.
# Blender: up +Z, the front faces -Y (glTF +Z after export, like the other models).

import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGV[0] if ARGV else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models", "wifi5.glb")
LABELS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "labels")

H = 0.227          # overall height, feet included
ZP = 0.0455        # top of the base (about a fifth of the height)
ZB = 0.048         # bottom of the tower (the groove is between)
W0, D0 = 0.083, 0.075   # tower width / depth at its waist
W1, D1 = 0.0925, 0.0835  # at the top (about 1.11x the waist)
NSE = 5.0          # squircle exponent of the section
RT = 0.0045        # top round-over
NR = 128           # points round a section

MATS = {
    "body": ("Graphite • fine textured ABS", (0.010, 0.011, 0.0125), 0.58, 0.0),
    "base": ("Graphite • molded base", (0.010, 0.010, 0.010), 0.5, 0.0),
    "vent": ("Socket & vent darkness", (0.0, 0.0, 0.0), 1.0, 0.0),
    "groove": ("Piano black • inset surrounds", (0.001, 0.001, 0.001), 0.6, 0.0),
    "logo": ("Spectrum • black embossed logo", (0.034, 0.034, 0.036), 0.28, 0.0),
    "light": ("Blue • status light", (0.0, 0.03, 1.0), 0.25, 0.0),
    "lan": ("LAN • blue jack", (0.01, 0.12, 0.5), 0.35, 0.0),
    "wan": ("Internet • yellow jack", (0.80, 0.47, 0.01), 0.35, 0.0),
    "gold": ("Gold • contacts", (0.59, 0.34, 0.06), 0.25, 0.8),
    "nickel": ("Nickel • connector metal", (0.45, 0.50, 0.56), 0.30, 0.8),
    "button": ("Gloss black • WPS button", (0.006, 0.006, 0.007), 0.2, 0.0),
    "legend": ("White • printed legends", (0.86, 0.88, 0.90), 0.5, 0.0),
    "rubber": ("Rubber • feet", (0.016, 0.016, 0.017), 0.85, 0.0),
    "led_g": ("Green • link light", (0.25, 0.75, 0.18), 0.3, 0.0),
    "led_y": ("Amber • activity light", (0.95, 0.55, 0.05), 0.3, 0.0),
}
parts = {}
def add(key, bm): parts.setdefault(key, []).append(bm)

# ───────────── shape ─────────────
def flare(z):
    t = min(max((z - ZB) / (H - RT - ZB), 0.0), 1.0)
    u = max(t - 0.62, 0.0) / 0.38      # straight below, the flare held to the top third
    return u * u

def wd(z):
    f = flare(z)
    return W0 + (W1 - W0) * f, D0 + (D1 - D0) * f

def base_ab(z):
    """Half-axes of the base: the tower's waist at its top, flaring out toward the feet."""
    t = min(max(z / ZP, 0.0), 1.0)
    k = 0.975 + 0.075 * (1 - t) ** 2.2
    return W0 / 2 * k, D0 / 2 * k

def sq(a, b, n=NSE, N=NR):
    pts = []
    for k in range(N):
        t = 2 * math.pi * k / N
        c, s = math.cos(t), math.sin(t)
        pts.append((a * math.copysign(abs(c) ** (2 / n), c), b * math.copysign(abs(s) ** (2 / n), s)))
    return pts

def loft(rings, cap0, cap1, smooth=True, capmat=(0, 0)):
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    N = len(rings[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(N):
            j = (i + 1) % N
            f = bm.faces.new([a[i], a[j], b[j], b[i]]); f.smooth = smooth
    for ring, want, mi in ((vs[0], cap0, capmat[0]), (vs[-1], cap1, capmat[1])):
        if want:
            c = Vector((0, 0, 0))
            for v in ring: c += v.co
            cv = bm.verts.new(c / len(ring))
            for i in range(N):
                f = bm.faces.new([ring[i], ring[(i + 1) % N], cv]); f.smooth = smooth; f.material_index = mi
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

# tower: the bottom cap (hidden in the groove) is dark
rings = []
w, d = wd(ZB)
rings.append([(x, y, ZB) for x, y in sq(w / 2 - 0.0015, d / 2 - 0.0015)])
for a in (30, 60, 90):
    ph = math.radians(a); ins = 0.0015 * (1 - math.sin(ph))
    z = ZB + 0.0015 * (1 - math.cos(ph))
    w, d = wd(z); rings.append([(x, y, z) for x, y in sq(w / 2 - ins, d / 2 - ins)])
for k in range(1, 37):
    z = ZB + 0.0015 + (H - RT - ZB - 0.0015) * k / 36
    w, d = wd(z); rings.append([(x, y, z) for x, y in sq(w / 2, d / 2)])
w, d = wd(H)
for a in (18, 36, 54, 72, 88):
    ph = math.radians(a); ins = RT * (1 - math.cos(ph))
    z = H - RT + RT * math.sin(ph)
    rings.append([(x, y, z) for x, y in sq(w / 2 - ins, d / 2 - ins)])
TOWER = loft(rings, True, True, capmat=(1, 0))

# base: its top annulus is dark too, so the groove reads as one shadow line
rings = []
for a in (0, 30, 60, 90):
    ph = math.radians(a); ins = 0.0015 * (1 - math.sin(ph))
    z = 0.0015 * (1 - math.cos(ph))
    a_, b_ = base_ab(z); rings.append([(x, y, z) for x, y in sq(a_ - ins, b_ - ins)])
for z in (0.006, 0.012, 0.019, 0.027, 0.036, ZP - 0.0012):
    a_, b_ = base_ab(z); rings.append([(x, y, z) for x, y in sq(a_, b_)])
for a in (30, 60, 90):
    ph = math.radians(a); ins = 0.0012 * (1 - math.cos(ph))
    z = ZP - 0.0012 + 0.0012 * math.sin(ph)
    a_, b_ = base_ab(ZP); rings.append([(x, y, z) for x, y in sq(a_ - ins, b_ - ins)])
BASE = loft(rings, True, True, capmat=(0, 1))

a_, b_ = base_ab(ZP)
add("groove", loft([[(x, y, ZP - 0.001) for x, y in sq(a_ - 0.003, b_ - 0.003)],
                    [(x, y, ZB + 0.001) for x, y in sq(a_ - 0.003, b_ - 0.003)]], True, True))

# ───────────── surface frames ─────────────
def _x_on(ab, sx, y, z):
    a, b = ab(z)
    u = min(abs(y) / b, 0.999)
    return sx * a * (1 - u ** NSE) ** (1 / NSE)

def _y_on(ab, sy, x, z):
    a, b = ab(z)
    u = min(abs(x) / a, 0.999)
    return sy * b * (1 - u ** NSE) ** (1 / NSE)

TOW = lambda z: (wd(z)[0] / 2, wd(z)[1] / 2)

def side_point(sx, y, z, ab=TOW):
    eps = 1e-4
    P = Vector((_x_on(ab, sx, y, z), y, z))
    dy = Vector((_x_on(ab, sx, y + eps, z) - _x_on(ab, sx, y - eps, z), 2 * eps, 0))
    dz = Vector((_x_on(ab, sx, y, z + eps) - _x_on(ab, sx, y, z - eps), 0, 2 * eps))
    n = dy.cross(dz).normalized()
    if n.x * sx < 0: n = -n
    return P, n

def face_point(sy, x, z, ab=TOW):
    """sy = 1: the back (+Y); sy = -1: the front."""
    eps = 1e-4
    P = Vector((x, _y_on(ab, sy, x, z), z))
    dx = Vector((2 * eps, _y_on(ab, sy, x + eps, z) - _y_on(ab, sy, x - eps, z), 0))
    dz = Vector((0, _y_on(ab, sy, x, z + eps) - _y_on(ab, sy, x, z - eps), 2 * eps))
    n = dz.cross(dx).normalized()
    if n.y * sy < 0: n = -n
    return P, n

def frame(P, n):
    t1 = Vector((0, 0, 1)).cross(n).normalized()
    t2 = n.cross(t1).normalized()
    return t1, t2

def prism_at(P, n, poly, out, inn, t1=None, t2=None):
    if t1 is None: t1, t2 = frame(P, n)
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

# the vent slot: a pointed leaf, laid at +-45 degrees so neighbours cross into X's
LEAF_L, LEAF_W = 0.0074, 0.0034
def leaf(ang):
    pts = []
    for k in range(9):
        t = -1 + 2 * k / 8
        pts.append((LEAF_L / 2 * t, LEAF_W / 2 * (1 - t * t)))
    for k in range(1, 8):
        t = 1 - 2 * k / 8
        pts.append((LEAF_L / 2 * t, -LEAF_W / 2 * (1 - t * t)))
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    return [(u * c - v * s, u * s + v * c) for u, v in pts]
LEAVES = (leaf(45), leaf(-45))
PITCH = 0.0062          # leaf centres, across and up (each leaf spans one diagonal of a cell)

def merge(bms):
    out = bmesh.new()
    me = bpy.data.meshes.new("tmp")
    for b in bms:
        b.to_mesh(me); out.from_mesh(me); b.free()
    bpy.data.meshes.remove(me)
    return out

# ───────────── cutters ─────────────
tower_cut, base_cut = [], []
TOP_Z = H - RT - 0.0045           # vents stop short of the top round-over

# sides: the wave. s runs -1 at the front edge to +1 at the back; vents keep off the vertical rounds
for sx in (-1, 1):
    i = 0
    z = ZB + 0.005
    while z < TOP_Z:
        b = wd(z)[1] / 2
        j = 0
        y = -0.70 * b
        while y <= 0.70 * b + 1e-9:
            s = y / b
            f = (1 - s) / 2          # 1 at the front, 0 at the back
            top_band = z > H - 0.036 - 0.004 * f
            low_field = z < ZB + 0.018 + 0.030 * f
            if top_band or low_field:
                P, n = side_point(sx, y, z)
                tower_cut.append(prism_at(P, n, LEAVES[(i + j) % 2], 0.0015, 0.0022))
            y += PITCH; j += 1
        z += PITCH; i += 1

# back band under the top
i = 0
z = H - 0.0165
while z < TOP_Z:
    a = wd(z)[0] / 2
    j = 0
    x = -0.66 * a
    while x <= 0.66 * a + 1e-9:
        P, n = face_point(1, x, z)
        tower_cut.append(prism_at(P, n, LEAVES[(i + j) % 2], 0.0015, 0.0022))
        x += PITCH; j += 1
    z += PITCH; i += 1

# base: sides, and the back corners
i = 0
z = 0.0105
while z < ZP - 0.0065:
    a_, b_ = base_ab(z)
    j = 0
    y = -0.40 * b_
    while y <= 0.70 * b_ + 1e-9:
        for sx in (-1, 1):
            P, n = side_point(sx, y, z, base_ab)
            base_cut.append(prism_at(P, n, LEAVES[(i + j) % 2], 0.0015, 0.0022))
        y += PITCH; j += 1
    for k in range(3):
        x = 0.64 * a_ + k * PITCH
        if x > 0.70 * a_: break
        for sxx in (-1, 1):
            P, n = face_point(1, sxx * x, z, base_ab)
            base_cut.append(prism_at(P, n, LEAVES[(i + k) % 2], 0.0015, 0.0022))
    z += PITCH; i += 1

# feet: two crossing slots under the base leave a foot at each corner
def box(c, s):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((c[0] + v.co.x * s[0], c[1] + v.co.y * s[1], c[2] + v.co.z * s[2]))
    return bm
FX, FY, FS = 0.0265, 0.0235, 0.0145          # foot centres and size
a0, b0 = base_ab(0.0)
X1, Y1 = Vector((1, 0, 0)), Vector((0, 1, 0))
i = 0
y = -b0 + 0.006
while y < b0 - 0.008:
    j = 0
    x = -a0 + 0.006
    while x < a0 - 0.006:
        in_foot = abs(abs(x) - FX) < FS / 2 + 0.003 and abs(abs(y) - FY) < FS / 2 + 0.003
        inside = (abs(x) / (a0 - 0.007)) ** NSE + (abs(y) / (b0 - 0.007)) ** NSE < 1
        by_text = y < -b0 + 0.0115 and abs(x) < 0.0135
        if inside and not in_foot and not by_text:
            base_cut.append(prism_at(Vector((x, y, 0.0)), Vector((0, 0, -1)), LEAVES[(i + j) % 2], 0.0015, 0.0022, X1, Y1))
        x += PITCH; j += 1
    y += PITCH; i += 1

# back panel, after the RAC2V2S photos: the jacks stand on end (latch to the left and contacts to the
# right seen from behind) in one blue housing for the four LAN jacks and a yellow one for Internet,
# each with a green light above an amber one down its left side. Seen from behind, the port column
# sits a little left of the RESET / WPS column (+X), and USB / POWER on the base further left still.
PX = 0.0055
CW, CP = 0.0110, 0.0160            # LAN housing width, jack pitch
OW, OH, OU = 0.0072, 0.0122, 0.0011  # jack opening (on end) and its offset to the right of the housing centre
LAN_Z = [0.130, 0.114, 0.098, 0.082]  # jacks 4, 3, 2, 1
WAN_Z, WW, WH, WU = 0.0598, 0.0138, 0.0168, 0.0014
WOW, WOH = 0.0086, 0.0126
BX = 0.0085                        # USB / POWER column on the base
def rrpoly(w, h, r, n=4, du=0.0, dv=0.0):
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((du + cx + r * math.cos(a), dv + cy + r * math.sin(a)))
    return pts
def circ(r, n=24):
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]

jacks = []
for z in LAN_Z:
    P, n = face_point(1, PX, z)
    tower_cut.append(prism_at(P, n, rrpoly(OW, OH, 0.0005, du=OU), 0.002, 0.011))
    jacks.append((P, n, "lan", OW, OH, OU))
P, n = face_point(1, PX, WAN_Z)
tower_cut.append(prism_at(P, n, rrpoly(WOW, WOH, 0.0005, du=WU + 0.0012), 0.002, 0.011))
jacks.append((P, n, "wan", WOW, WOH, WU + 0.0012))
P, n = face_point(1, 0.0, 0.1650); tower_cut.append(prism_at(P, n, circ(0.0007, 12), 0.002, 0.004)); reset_P = (P, n)
P, n = face_point(1, 0.0, 0.1524); tower_cut.append(prism_at(P, n, circ(0.0050), 0.002, 0.0025)); wps_P = (P, n)
P, n = face_point(1, BX, 0.0345, base_ab); base_cut.append(prism_at(P, n, rrpoly(0.0128, 0.0052, 0.0006), 0.002, 0.009)); usb_P = (P, n)
P, n = face_point(1, BX, 0.0160, base_ab); base_cut.append(prism_at(P, n, circ(0.0043), 0.002, 0.010)); pwr_P = (P, n)

# ───────────── objects and booleans ─────────────
_mat = {}
def material(key):
    if key in _mat: return _mat[key]
    name, col_, rough, metal = MATS[key]
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = next(nd for nd in m.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*col_, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Emission Strength"].default_value = 0.0
    if key == "vent":
        p.inputs["Specular IOR Level"].default_value = 0.0
    if key == "light":
        p.inputs["Emission Color"].default_value = (0.0, 0.10, 1.0, 1)
        p.inputs["Emission Strength"].default_value = 1.2
    m.diffuse_color = (*col_, 1)
    _mat[key] = m
    return m

col = bpy.data.collections.get("wifi5 build") or bpy.data.collections.new("wifi5 build")
if col.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(col)
for o in list(col.objects): bpy.data.objects.remove(o)

def obj(name, bm, mats):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for k in mats: me.materials.append(material(k))
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob

def cut(target, cutters):
    c = obj("cutter", merge(cutters), ["vent"])
    mod = target.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"; mod.solver = "EXACT"; mod.object = c
    mod.material_mode = "TRANSFER"; mod.use_self = True
    bpy.context.view_layer.objects.active = target
    for o in col.objects: o.select_set(o == target)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(c)

tower = obj(MATS["body"][0], TOWER, ["body", "groove"])
cut(tower, tower_cut)
base = obj(MATS["base"][0], BASE, ["base", "groove"])
cut(base, base_cut)
for o in (tower, base):
    for p in o.data.polygons: p.use_smooth = True
    o.data.set_sharp_from_angle(angle=math.radians(40))

# ───────────── details ─────────────
def jack_inside(P, n, mat, ow, oh, ou):
    t1, t2 = frame(P, n)
    th = 0.0010
    for cu, cv, su, sv in ((ou, oh / 2 - th / 2 - 0.0001, ow - 0.0002, th), (ou, -oh / 2 + th / 2 + 0.0001, ow - 0.0002, th),
                           (ou + ow / 2 - th / 2 - 0.0001, 0, th, oh - 0.0002), (ou - ow / 2 + th / 2 + 0.0001, 0, th, oh - 0.0002)):
        add(mat, prism_at(P - n * 0.0006, n, rect(cu, cv, su, sv), 0.0, 0.0085, t1, t2))
    # the latch step on the left wall, the eight contacts down the right
    add(mat, prism_at(P - n * 0.0025, n, rect(ou - ow / 2 + 0.0013, 0, 0.0026, oh * 0.42), 0.0, 0.006, t1, t2))
    for k in range(8):
        add("gold", prism_at(P - n * 0.0035, n, rect(ou + ow / 2 - 0.0019, (k - 3.5) * 0.00098, 0.0011, 0.00052), 0.0, 0.003, t1, t2))

def housing(zs, w, pitch, mat, ow, oh, ou, du=0.0):
    """The coloured housing round a stack of jacks, a hair proud of the back: a strip down the left
    carrying the lights, a sliver down the right, and bars between the openings."""
    top, bot = max(zs) + pitch / 2, min(zs) - pitch / 2
    zc = (top + bot) / 2
    P, n = face_point(1, PX, zc); t1, t2 = frame(P, n)
    L, R = du - w / 2, du + w / 2
    oL, oR = ou - ow / 2, ou + ow / 2
    hgt = top - bot
    add(mat, prism_at(P, n, rect((L + oL) / 2, 0, oL - L, hgt), 0.0005, 0.001, t1, t2))
    add(mat, prism_at(P, n, rect((oR + R) / 2, 0, R - oR, hgt), 0.0005, 0.001, t1, t2))
    edges = [top] + [e for z in sorted(zs, reverse=True) for e in (z + oh / 2, z - oh / 2)] + [bot]
    for a, b in zip(edges[0::2], edges[1::2]):
        add(mat, prism_at(P, n, rect(ou, (a + b) / 2 - zc, ow, a - b), 0.0005, 0.001, t1, t2))
    for z in zs:
        for dz, led in ((oh / 2 - 0.0012, "led_g"), (-oh / 2 + 0.0012, "led_y")):
            add(led, prism_at(P, n, rect(L + 0.0014, z - zc + dz, 0.0013, 0.0017), 0.0008, 0.0, t1, t2))
for P, n, mat, ow, oh, ou in jacks:
    jack_inside(P, n, mat, ow, oh, ou)
housing(LAN_Z, CW, CP, "lan", OW, OH, OU)
housing([WAN_Z], WW, WH, "wan", WOW, WOH, WU + 0.0012, du=WU)

P, n = wps_P
add("button", prism_at(P - n * 0.0024, n, circ(0.0044), 0.0028, 0.0))
P, n = usb_P; t1, t2 = frame(P, n)
for poly in (rect(0, 0.00245, 0.0128, 0.0003), rect(0, -0.00245, 0.0128, 0.0003), rect(-0.0062, 0, 0.0004, 0.0052), rect(0.0062, 0, 0.0004, 0.0052)):
    add("nickel", prism_at(P - n * 0.0004, n, poly, 0.0, 0.007, t1, t2))
add("lan", prism_at(P - n * 0.002, n, rect(0, 0.0005, 0.0096, 0.0014), 0.0, 0.004, t1, t2))
P, n = pwr_P; t1, t2 = frame(P, n)
ro, ri = circ(0.0034), circ(0.0028)
for k in range(len(ro)):
    j = (k + 1) % len(ro)
    add("nickel", prism_at(P - n * 0.0012, n, [ri[k], ro[k], ro[j], ri[j]], 0.0, 0.006, t1, t2))
add("nickel", prism_at(P - n * 0.004, n, circ(0.0009, 12), 0.0, 0.004, t1, t2))

# the status light: a saturated blue bar in the groove at the front right
a_, b_ = base_ab(ZP)
ring = []
L0, L1 = 0.004, 0.0335
for k in range(15):
    x = L0 + (L1 - L0) * k / 14
    u = min(abs(x) / a_, 0.999)
    ring.append((x, -b_ * (1 - u ** NSE) ** (1 / NSE) + 0.0006))
outer = [(x, y, ZP + 0.0003) for x, y in ring] + [(x, y, ZB - 0.0003) for x, y in reversed(ring)]
inner = [(x, y + 0.002, z) for x, y, z in outer]
add("light", loft([outer, inner], True, True, smooth=False))

FONT = {k: bpy.data.fonts.load("C:/Windows/Fonts/" + f, check_existing=True) for k, f in (("bold", "arialbd.ttf"), ("reg", "arial.ttf"))}
def text(s, P, n, cap, mat, font="bold", depth=0.00035, align="CENTER", rot=0.0, t12=None):
    cu = bpy.data.curves.new("t", "FONT"); cu.body = s; cu.font = FONT[font]
    cu.align_x = align; cu.align_y = "CENTER"
    cu.size = cap / 0.716; cu.extrude = depth / 2; cu.resolution_u = 3; cu.fill_mode = "BOTH"
    ob = bpy.data.objects.new("t", cu); bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
    t1, t2 = t12 if t12 else frame(P, n)
    M = Matrix(((t1.x, t2.x, n.x, 0), (t1.y, t2.y, n.y, 0), (t1.z, t2.z, n.z, 0), (0, 0, 0, 1)))
    me.transform(Matrix.Translation(P + n * (depth / 2 - 0.0001)) @ M @ Matrix.Rotation(math.radians(rot), 4, "Z"))
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    for f in bm.faces: f.smooth = False
    ext = max(t1.dot(v.co - P) for v in bm.verts)
    add(mat, bm)
    return ext

# Spectrum on the base's front, left of centre, with its arrow
P, n = face_point(-1, -0.0028, 0.0180, base_ab)    # centred on the wordmark so it lies flat on the face
ext = text("Spectrum", P, n, 0.0081, "logo", depth=0.0006)
t1, t2 = frame(P, n)
tri = [(-0.0011, 0.0021), (0.0021, 0.0), (-0.0011, -0.0021)]
add("logo", prism_at(P + t1 * (ext + 0.0020) + t2 * 0.0017, n, tri, 0.0006, 0.0003))

def back_text(s, x, z, cap, ab=TOW, font="bold"):
    P, n = face_point(1, x, z, ab)
    text(s, P, n, cap, "legend", font=font, depth=0.00025)
back_text("RESET", 0.0, 0.1700, 0.0034)
back_text("WPS", 0.0, 0.1592, 0.0034)
back_text("ETHERNET", 0.001, 0.1408, 0.0027)
for k, z in enumerate(LAN_Z):
    back_text(str(4 - k), PX - CW / 2 - 0.0050, z, 0.0027)
back_text("INTERNET", 0.003, 0.0716, 0.0027)
back_text("USB", BX, 0.0398, 0.0028, base_ab)
back_text("POWER", BX, 0.0250, 0.0028, base_ab)

# the top: a diagonal grid of small round dimples over the flat, short of the round-over
ta, tb = W1 / 2 - RT - 0.0035, D1 / 2 - RT - 0.0035
PT = 0.0039
for iy in range(-12, 13):
    for ix in range(-14, 15):
        if (ix + iy) % 2: continue
        x, y = ix * PT, iy * PT
        if (abs(x) / ta) ** NSE + (abs(y) / tb) ** NSE >= 1: continue
        add("vent", prism_at(Vector((x, y, H)), Vector((0, 0, 1)), circ(0.00105, 12), 0.00012, 0.0002, X1, Y1))

# square rubber feet under the base, and "Charter Spectrum" moulded between the front pair
for sx in (-1, 1):
    for sy in (-1, 1):
        add("rubber", prism_at(Vector((sx * FX, sy * FY, 0.0)), Vector((0, 0, -1)), rrpoly(FS, FS, 0.0012), 0.0012, 0.0004, X1, Y1))

# ───────────── assemble ─────────────
text("Charter Spectrum \u00ae", Vector((0.0, -b0 + 0.0075, 0.0)), Vector((0, 0, -1)), 0.0016, "logo", font="reg",
     depth=0.0003, t12=(Vector((-1, 0, 0)), Vector((0, 1, 0))))
for key, bms in parts.items():
    obj(MATS[key][0], merge(bms), [key])

# the printed stickers from tools/labels, draped on the back; kept to the flat of the back face
# so they never ride the shoulders, where they would catch the light as a white edge in side view
try:
    if LABELS not in sys.path: sys.path.insert(0, LABELS)
    if "decal" in sys.modules: del sys.modules["decal"]
    import decal as D, json
    man = json.load(open(os.path.join(LABELS, "png", "labels.json"), encoding="utf-8"))
    for name, cx, cz, w, ab, tgt in (("wifi5-cred", -0.0115, 0.1900, 0.041, TOW, tower), ("wifi5-barcodes", 0.0205, 0.1760, 0.0186, TOW, tower),
                                     ("wifi5-print", 0.0210, 0.0950, 0.0082, TOW, tower),
                                     ("wifi5-base-l", 0.0215, 0.0225, 0.0086, base_ab, base), ("wifi5-base-r", -0.0055, 0.0230, 0.0094, base_ab, base)):
        m = man[name]
        P, n = face_point(1, cx, cz, ab)
        D.decal(col, name, os.path.join(LABELS, "png", name + ".png"), tuple(P), tuple(n), (0, 0, 1), w, w * m["h"] / m["w"],
                radius=0.0, nx=40 if w > 0.02 else 8, ny=28 if w > 0.02 else 60, lift=0.0001, reach=0.03,
                rough=0.6 if name == "wifi5-cred" else 0.5, alpha=True, tol=0.004, spec=0.5, targets=[tgt])
    print("labels ok")
except Exception as e:
    print("labels failed:", repr(e))

# ───────────── export ─────────────
objs = [o for o in col.objects if o.type == "MESH"]
for o in bpy.context.scene.objects: o.select_set(False)
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.export_scene.gltf(filepath=os.path.abspath(OUT), export_format="GLB", use_selection=True, export_yup=True,
                          export_apply=True, export_normals=True, export_texcoords=True, export_materials="EXPORT",
                          export_cameras=False, export_lights=False,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=10,
                          export_draco_position_quantization=14, export_draco_normal_quantization=9,
                          export_draco_texcoord_quantization=12)
print("wrote", os.path.abspath(OUT), os.path.getsize(os.path.abspath(OUT)), len(objs), "objects")
