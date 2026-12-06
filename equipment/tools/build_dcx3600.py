# Builds the ARRIS DCX3600-M HD DVR ("set-top entertainment hub") for /equipment.
#
#   blender -b --factory-startup -P equipment/tools/build_dcx3600.py -- <out.glb>
#   then: npx -y @gltf-transform/cli@4.1.1 optimize out.glb stb-dcx3600.glb --compress meshopt --texture-compress false --palette false
#
# Shape from photos of a unit in hand (front, back, both ends, top, underside). No maker drawing was found, so
# the size is estimated from the photos: about 320 x 214 x 54 mm, plus feet. Port names and order are the ones in
# ARRIS's DCX3600 user guide (365-095-25659), Table 2.
# A black steel cover over a galvanized steel tray. The front is a gloss black panel set in the cover: a 4-digit
# segment display in the middle, a backlit power bar low on the left, a remote-activity dot under the display,
# ARRIS (with its swoosh) top right and DCX3600-M bottom right. Vent slots run along the back of both ends.
# The back is a blue port panel with coloured blocks: Cable In; component (Y/Pb/Pr) on yellow; audio L/R on brown
# and composite Video on yellow; a fan behind a grey grille; HDMI; Digital Audio (optical) on red; two USB;
# Ethernet; eSATA under the M-Card door; EXT IR IN; Power on green.
# Blender: up is +Z, the front faces -Y (glTF +Z after export, like the other models).

import bpy, bmesh, math, os, random, sys
from mathutils import Matrix

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGV[0] if ARGV else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models", "stb-dcx3600.glb")

W, D, H = 0.320, 0.214, 0.054
FEET = 0.006
ZB, ZT = FEET, FEET + H
A = W / 2
RE = 0.0012
TRAY = 0.0030                 # galvanized tray showing under the cover
REC = 0.0025                  # the port panel sits this far in from the cover's back edge
YP = D / 2 - REC

MATS = {
    "body": ("Black • steel cover", (0.010, 0.010, 0.011), 0.55, 0.15),
    "gloss": ("Piano black • front panel", (0.004, 0.004, 0.005), 0.06, 0.0),
    "smoke": ("Smoked • display window", (0.012, 0.013, 0.016), 0.05, 0.0),
    "seg": ("Grey • unlit display segments", (0.035, 0.036, 0.04), 0.3, 0.0),
    "bar": ("White • power bar", (0.70, 0.72, 0.75), 0.25, 0.0),
    "dot": ("Blue • remote activity", (0.05, 0.20, 0.85), 0.3, 0.0),
    "print": ("Grey • front print", (0.30, 0.31, 0.32), 0.45, 0.0),
    "vent": ("Vent darkness", (0.0, 0.0, 0.0), 1.0, 0.0),
    "tray": ("Galvanized steel • base tray", (0.50, 0.52, 0.54), 0.42, 0.85),
    "panel": ("Blue • rear port panel", (0.06, 0.08, 0.32), 0.5, 0.0),
    "slate": ("Slate blue • cable block", (0.12, 0.20, 0.36), 0.5, 0.0),
    "yellow": ("Mustard • video block", (0.55, 0.36, 0.08), 0.5, 0.0),
    "brown": ("Brown • audio block", (0.30, 0.10, 0.07), 0.5, 0.0),
    "fanplate": ("Grey • fan plate", (0.45, 0.47, 0.48), 0.5, 0.0),
    "grille": ("Grey • fan grille", (0.30, 0.31, 0.32), 0.5, 0.0),
    "rubber": ("Rubber • black", (0.012, 0.012, 0.013), 0.8, 0.0),
    "redblk": ("Red • optical block", (0.40, 0.06, 0.04), 0.5, 0.0),
    "green": ("Green • power block", (0.05, 0.30, 0.12), 0.5, 0.0),
    "door": ("Grey • M-Card door", (0.55, 0.56, 0.57), 0.5, 0.0),
    "legend": ("White • printed legends", (0.82, 0.84, 0.86), 0.5, 0.0),
    "ink": ("Black • print on labels", (0.01, 0.01, 0.01), 0.5, 0.0),
    "sticker": ("White • label stock", (0.86, 0.875, 0.89), 0.6, 0.0),
    "nickel": ("Nickel • connector metal", (0.55, 0.57, 0.60), 0.28, 0.85),
    "gold": ("Gold • F connector", (0.70, 0.55, 0.20), 0.3, 0.9),
    "rcaG": ("Green • Y jack", (0.05, 0.45, 0.30), 0.4, 0.0),
    "rcaB": ("Blue • Pb jack", (0.06, 0.14, 0.60), 0.4, 0.0),
    "rcaR": ("Red • jack", (0.62, 0.04, 0.05), 0.4, 0.0),
    "rcaW": ("White • audio L jack", (0.82, 0.82, 0.80), 0.4, 0.0),
    "rcaY": ("Yellow • video jack", (0.85, 0.68, 0.02), 0.4, 0.0),
    "feet": ("Rubber • feet", (0.006, 0.006, 0.007), 0.8, 0.0),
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

def box(x0, x1, y0, y1, z0, z1, mat):
    add(mat, loft([[(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)] for z in (z0, z1)], True, True, False))

def rr(w, h, r, n=5):
    r = min(r, w / 2 - 1e-6, h / 2 - 1e-6)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts

def circle(r, n=28):
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]

def on_front(u, v, o): return (u, -D / 2 - o, v)
def on_back(u, v, o):  return (u, YP + o, v)
def on_end(sx): return lambda u, v, o: (sx * (A + o), u, v)
def on_bottom(u, v, o): return (u, v, ZB - o)

def prism(face, pts, o0, o1, mat, cap0=False, smooth=False):
    add(mat, loft([[face(u, v, o0) for u, v in pts], [face(u, v, o1) for u, v in pts]], cap0, True, smooth))

# ── cover: the box, every edge lightly rounded ──
def ring(z):
    t = 0.0
    if z > ZT - RE: t = RE - math.sqrt(max(RE * RE - (z - (ZT - RE)) ** 2, 0))
    return [(u, v - REC / 2, z) for u, v in rr(W - 2 * t, D - REC - 2 * t, 0.0010 - 0.5 * t, 3)]
zs = [ZB + TRAY] + [ZT - RE + RE * math.sin(math.radians(a)) for a in (0, 30, 60, 90)]
add("body", loft([ring(z) for z in zs], True, True))
# the cover's lips round the recessed port panel: over the top and down both ends
PZ1_ = ZB + TRAY + 293 * W / 1707
box(-A + 0.0003, A - 0.0003, YP - 0.0002, D / 2, PZ1_, ZT - 0.0004, "body")
for sx in (-1, 1):
    box(min(sx * (A - 0.009), sx * (A - 0.0003)), max(sx * (A - 0.009), sx * (A - 0.0003)), YP - 0.0002, D / 2, ZB + TRAY, PZ1_, "body")
# the galvanized tray under it, a hair inset
add("tray", loft([[(u, v, z) for u, v in rr(W - 0.0012, D - 0.0012, 0.0008, 2)] for z in (ZB, ZB + TRAY + 0.0002)], True, True, False))

# ── fonts and text ──
FONT = bpy.data.fonts.load("C:/Windows/Fonts/arialbd.ttf")
FONT_R = bpy.data.fonts.load("C:/Windows/Fonts/arial.ttf")
def text_mesh(s, font, depth, align="CENTER"):
    cu = bpy.data.curves.new("t", "FONT"); cu.body = s; cu.font = font
    cu.align_x = align; cu.align_y = "CENTER"; cu.size = 1.0; cu.extrude = depth; cu.resolution_u = 3
    ob = bpy.data.objects.new("t", cu); bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
    return me

def place(me, M, mat):
    me.transform(M)
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    for f in bm.faces: f.smooth = False
    add(mat, bm)

R_FRONT = Matrix.Rotation(math.radians(90), 4, "X")
R_BACK = Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "X")
def write(s, size, at, R, mat, font=None, thick=0.00025, align="CENTER", spacing=1.0):
    me = text_mesh(s, font or FONT_R, thick / 2 / size, align)
    if spacing != 1.0:
        for v in me.vertices: v.co.x *= spacing
    place(me, Matrix.Translation(at) @ R @ Matrix.Scale(size, 4), mat)

# ── front (measured off the straight-on photo: 1438 px across 320 mm) ──
FPX = W / 1438
fx = lambda px: -A + (px - 40) * FPX
fz = lambda py: ZB + (285 - py) / 255 * H
FY = lambda o: -D / 2 - o
GX0, GX1, GZ0, GZ1 = fx(80), fx(1440), fz(272), fz(40)
prism(on_front, [((GX0 + GX1) / 2 + u, (GZ0 + GZ1) / 2 + v) for u, v in rr(GX1 - GX0, GZ1 - GZ0, 0.0012, 3)], -0.0005, 0.0008, "gloss")
# display window and its four 14-segment digits with a colon
DX0, DX1, DZ0, DZ1 = fx(560), fx(945), fz(200), fz(103)
prism(on_front, [((DX0 + DX1) / 2 + u, (DZ0 + DZ1) / 2 + v) for u, v in rr(DX1 - DX0, DZ1 - DZ0, 0.0006, 2)], 0.0006, 0.00085, "smoke")
SEG_T = 0.00045
def seg(x0, z0, x1, z1):
    """One segment, a thin bar from (x0, z0) to (x1, z1) on the window."""
    dx, dz = x1 - x0, z1 - z0; L = math.hypot(dx, dz); nx, nz = -dz / L * SEG_T / 2, dx / L * SEG_T / 2
    sh = 0.18 * SEG_T / L
    a = (x0 + dx * sh, z0 + dz * sh); b = (x1 - dx * sh, z1 - dz * sh)
    prism(on_front, [(a[0] + nx, a[1] + nz), (a[0] - nx, a[1] - nz), (b[0] - nx, b[1] - nz), (b[0] + nx, b[1] + nz)], 0.0008, 0.00092, "seg")
DW, DH = 40 * FPX, 0.0110
for px in (660, 725, 790, 850):
    cx, cz = fx(px), (DZ0 + DZ1) / 2
    l, r, b, t, m = cx - DW / 2, cx + DW / 2, cz - DH / 2, cz + DH / 2, cz
    sl = 0.0006                                   # italic slant
    P = lambda u, v: (u + sl * (v - cz) / (DH / 2), v)
    for (u0, v0), (u1, v1) in [((l, t), (r, t)), ((l, b), (r, b)), ((l, m), (cx, m)), ((cx, m), (r, m)),
                               ((l, b), (l, m)), ((l, m), (l, t)), ((r, b), (r, m)), ((r, m), (r, t)),
                               ((cx, b), (cx, m)), ((cx, m), (cx, t)),
                               ((l, t), (cx, m)), ((r, t), (cx, m)), ((l, b), (cx, m)), ((r, b), (cx, m))]:
        seg(*P(u0, v0), *P(u1, v1))
for dz in (-0.0022, 0.0022):
    prism(on_front, [(fx(757) + u, (DZ0 + DZ1) / 2 + dz + v) for u, v in circle(0.00045, 10)], 0.0008, 0.00092, "seg")
# the power bar (backlit button) low left, the remote-activity dot under the display
prism(on_front, [(fx(140) + u, fz(240) + v) for u, v in rr(0.0200, 0.0024, 0.0010, 3)], 0.0004, 0.0011, "bar")
prism(on_front, [(fx(837) + u, fz(232) + v) for u, v in circle(0.0006, 12)], 0.0006, 0.00095, "dot")
# ARRIS with its swoosh top right, the model name bottom right
write("A R R I S", 0.0050, (fx(1357), FY(0.0008), fz(88)), R_FRONT, "print", FONT)
sw = [(fx(1338), fz(70)), (fx(1372), fz(62)), (fx(1405), fz(52)), (fx(1376), fz(64)), (fx(1340), fz(72))]
prism(on_front, sw, 0.0008, 0.00095, "print")
prism(on_front, [(fx(1405), fz(52)), (fx(1388), fz(54)), (fx(1394), fz(62))], 0.0008, 0.00095, "print")
write("DCX3600-M", 0.0034, (fx(1420), FY(0.0008), fz(248)), R_FRONT, "print", FONT_R, align="RIGHT")

# ── ends: a grid of vent slots over the back half, upper part ──
for sx in (-1, 1):
    face = on_end(sx)
    for row in range(6):
        z = ZT - 0.012 - row * 0.0042
        for col in range(14):
            y = D / 2 - 0.022 - col * 0.0062
            prism(face, [(y + u, z + v) for u, v in rr(0.0040, 0.0018, 0.0008, 2)], -0.0006, 0.00005, "vent")

# ── back (measured off the straight-on photo: 1707 px across 320 mm) ──
BPX = W / 1707
bx = lambda px: A - (px - 18) * BPX                  # seen from behind, the photo's left is +x
bz = lambda py: ZB + TRAY + (335 - py) * BPX
PZ0, PZ1 = bz(335), bz(42)
prism(on_back, [(u, (PZ0 + PZ1) / 2 + v) for u, v in rr(2 * (A - 0.009), PZ1 - PZ0, 0.0005, 2)], -0.0003, 0.0001, "panel")
def blockp(x0, x1, y0, y1, mat, o=0.00018):
    prism(on_back, [(bx(x0), bz(y1)), (bx(x1), bz(y1)), (bx(x1), bz(y0)), (bx(x0), bz(y0))], 0.0, o, mat)
blockp(68, 320, 42, 335, "slate")
blockp(320, 430, 42, 330, "yellow")
blockp(430, 520, 42, 225, "brown")
blockp(430, 520, 225, 330, "yellow")
blockp(522, 805, 42, 335, "fanplate")
blockp(868, 940, 242, 326, "redblk")
blockp(1575, 1668, 228, 335, "green")
L = lambda s, px, py, size=0.0019, mat="legend", font=None: write(s, size, (bx(px), YP + 0.0003, bz(py)), R_BACK, mat, font or FONT)

# Cable In: gold F connector with a hex base
xc, zc = bx(140), bz(262)
hexa = [(xc + 0.0058 * math.cos(math.radians(30 + 60 * k)), zc + 0.0058 * math.sin(math.radians(30 + 60 * k))) for k in range(6)]
prism(on_back, hexa, 0.0, 0.0030, "nickel")
prism(on_back, [(xc + u, zc + v) for u, v in circle(0.0047)], 0.0030, 0.0110, "gold", smooth=True)
prism(on_back, [(xc + u, zc + v) for u, v in circle(0.0034)], 0.0106, 0.01105, "vent")
prism(on_back, [(xc + u, zc + v) for u, v in circle(0.0006, 10)], 0.0100, 0.0114, "nickel")
L("CABLE IN", 140, 311)
# two blank serial stickers (no real numbers)
for (x0, x1, y0, y1) in ((105, 290, 55, 95), (105, 290, 165, 205)):
    blockp(x0, x1, y0, y1, "sticker", 0.0003)
    random.seed(x0 + y0)
    u = bx(x0) - 0.002
    while u > bx(x1) + 0.004:
        wb = random.choice((0.00025, 0.0005, 0.00075))
        box(u - wb, u, YP + 0.0003, YP + 0.0004, bz(y0 + 22), bz(y0 + 6), "ink"); u -= wb + random.choice((0.00025, 0.0005))

# RCA jacks: component on the left column, audio L/R and Video on the right
def rca(px, py, col):
    x, z = bx(px), bz(py)
    prism(on_back, [(x + u, z + v) for u, v in circle(0.0046)], 0.0, 0.0012, col, smooth=True)
    prism(on_back, [(x + u, z + v) for u, v in circle(0.0040)], 0.0012, 0.0080, "nickel", smooth=True)
    prism(on_back, [(x + u, z + v) for u, v in circle(0.0030)], 0.0076, 0.0081, col, smooth=True)
    prism(on_back, [(x + u, z + v) for u, v in circle(0.0011, 12)], 0.0078, 0.0082, "vent")
for px, py, col in ((385, 100, "rcaG"), (385, 180, "rcaB"), (385, 262, "rcaR"), (465, 100, "rcaW"), (465, 180, "rcaR"), (465, 262, "rcaY")):
    rca(px, py, col)
L("Y", 385, 140, 0.0020); L("Pb", 385, 222, 0.0020); L("Pr", 385, 311, 0.0020)
L("L", 500, 75, 0.0018); L("AUDIO", 465, 142, 0.0018); L("R", 500, 155, 0.0018); L("VIDEO", 465, 311, 0.0020)

# fan: a round grille of rings and spokes over a dark well, rubber bumps at the plate's corners
fxc, fzc = bx(668), bz(180)
prism(on_back, [(fxc + u, fzc + v) for u, v in circle(0.0245, 48)], 0.00019, 0.00024, "vent")
for r0, r1 in ((0.0228, 0.0245), (0.0170, 0.0182), (0.0112, 0.0124), (0.0058, 0.0070)):
    add("grille", loft([[on_back(fxc + r * math.cos(2 * math.pi * k / 48), fzc + r * math.sin(2 * math.pi * k / 48), 0.0016) for k in range(48)] for r in (r1, r0)], False, False, True))
    add("grille", loft([[on_back(fxc + r * math.cos(2 * math.pi * k / 48), fzc + r * math.sin(2 * math.pi * k / 48), o) for k in range(48)] for o in (0.0002, 0.0016)], False, False, True))
for k in range(10):
    a = 2 * math.pi * k / 10 + 0.3
    c, s = math.cos(a), math.sin(a)
    pts = [(0.006, -0.0008), (0.0235, -0.0011), (0.0235, 0.0011), (0.006, 0.0008)]
    prism(on_back, [(fxc + u * c - v * s, fzc + u * s + v * c) for u, v in pts], 0.0002, 0.0015, "grille")
prism(on_back, [(fxc + u, fzc + v) for u, v in circle(0.0058, 24)], 0.0002, 0.0016, "grille", smooth=True)
for px, py in ((550, 70), (785, 70), (550, 292), (785, 292)):
    prism(on_back, [(bx(px) + u, bz(py) + v) for u, v in circle(0.0036, 18)], 0.0002, 0.0022, "rubber", smooth=True)
# HDMI, vertical
x, z = bx(835), bz(258)
trap = lambda w, h, c: [(x + w / 2, z + h / 2 - c), (x + w / 2, z - h / 2 + c), (x + w / 2 - c * 0, z - h / 2), (x - w / 2, z - h / 2),
                        (x - w / 2, z + h / 2), (x + w / 2 - c * 0, z + h / 2)]
prism(on_back, [(x + u, z + v) for u, v in rr(0.0064, 0.0156, 0.0006, 2)], 0.0, 0.0018, "nickel")
prism(on_back, [(x + u, z + v) for u, v in rr(0.0050, 0.0140, 0.0006, 2)], 0.0016, 0.0021, "vent")
box(x - 0.0005, x + 0.0005, YP + 0.0019, YP + 0.0022, z - 0.0055, z + 0.0055, "panel")
write("HDMI", 0.0040, (bx(850), YP + 0.0003, bz(195)), R_BACK, "legend", FONT)
# Digital audio (optical, square, with its dust door)
x, z = bx(905), bz(272)
prism(on_back, [(x + u, z + v) for u, v in rr(0.0080, 0.0075, 0.0006, 2)], 0.0, 0.0024, "rubber")
prism(on_back, [(x + u, z + v) for u, v in rr(0.0050, 0.0046, 0.0010, 2)], 0.0023, 0.0026, "rcaG")
L("DIGITAL", 905, 304, 0.0017); L("AUDIO", 905, 318, 0.0017)
# label stock with a fake barcode block (no real serials)
blockp(820, 995, 125, 165, "sticker", 0.0003)
random.seed(3)
u = bx(830)
while u > bx(985):
    wb = random.choice((0.00025, 0.0005, 0.00075))
    box(u - wb, u, YP + 0.0003, YP + 0.0004, bz(150), bz(132), "ink"); u -= wb + random.choice((0.00025, 0.0005))
# two black clips at the top edge, screws
for x0, x1 in ((850, 905), (970, 1030)):
    blockp(x0, x1, 45, 100, "rubber", 0.0030)
for px, py in ((905, 212), (1120, 152), (430, 140), (430, 215), (1635, 152), (1690, 262)):
    prism(on_back, [(bx(px) + u, bz(py) + v) for u, v in circle(0.0019, 16)], 0.0, 0.0006, "nickel", smooth=True)
# USB x2 stacked
for py in (240, 287):
    x, z = bx(1112), bz(py)
    prism(on_back, [(x + u, z + v) for u, v in rr(0.0140, 0.0062, 0.0004, 2)], 0.0, 0.0016, "nickel")
    prism(on_back, [(x + u, z + v) for u, v in rr(0.0126, 0.0050, 0.0003, 2)], 0.0014, 0.0018, "vent")
    box(x - 0.0055, x + 0.0055, YP + 0.0017, YP + 0.0019, z - 0.0002, z + 0.0016, "legend")
L("USB", 1112, 312, 0.0018)
# Ethernet
x, z = bx(1205), bz(270)
prism(on_back, [(x + u, z + v) for u, v in rr(0.0160, 0.0140, 0.0006, 2)], 0.0, 0.0022, "nickel")
mouth = [(0.0059, -0.0052), (0.0059, 0.0032), (0.0028, 0.0032), (0.0028, 0.0052), (-0.0028, 0.0052),
         (-0.0028, 0.0032), (-0.0059, 0.0032), (-0.0059, -0.0052)]
prism(on_back, [(x + u, z + v) for u, v in mouth], 0.0012, 0.0024, "vent")
for k in range(8):
    u = -0.0045 + k * 0.0013
    box(x + u - 0.0002, x + u + 0.0002, YP + 0.0024, YP + 0.0026, z - 0.0048, z - 0.0022, "gold")
L("ETHERNET", 1205, 312, 0.0016)
# the big label top right (blank lines only) and the grey M-Card door below it
blockp(1255, 1600, 70, 165, "sticker", 0.0003)
random.seed(11)
for py in (85, 100, 118, 133, 150):
    for half in (0, 1):
        x0 = 1265 + half * 175; u = bx(x0)
        end = bx(x0 + 150 - random.randint(0, 50))
        while u > end:
            wb = random.choice((0.00025, 0.0005, 0.00075))
            box(u - wb, u, YP + 0.0003, YP + 0.0004, bz(py + 4), bz(py - 4), "ink"); u -= wb + random.choice((0.00025, 0.0005))
door = [(1265, 182), (1595, 182), (1595, 300), (1420, 300), (1405, 282), (1270, 282)]
prism(on_back, [(bx(px), bz(py)) for px, py in door], 0.0, 0.0012, "door")
write("M-Card\u2122 DEVICE ONLY", 0.0024, (bx(1410), YP + 0.0013, bz(240)), R_BACK, "ink", FONT_R)
# eSATA under the door
x, z = bx(1338), bz(293)
prism(on_back, [(x + u, z + v) for u, v in rr(0.0168, 0.0052, 0.0005, 2)], 0.0, 0.0016, "nickel")
prism(on_back, [(x + u, z + v) for u, v in rr(0.0152, 0.0038, 0.0004, 2)], 0.0014, 0.0018, "vent")
L("eSATA", 1338, 318, 0.0018)
# EXT IR IN 3.5 mm jack
x, z = bx(1522), bz(295)
prism(on_back, [(x + u, z + v) for u, v in circle(0.0034)], 0.0, 0.0014, "rubber", smooth=True)
prism(on_back, [(x + u, z + v) for u, v in circle(0.0018, 16)], 0.0012, 0.0016, "vent")
L("EXT IR IN", 1522, 318, 0.0016)
# Power barrel jack on green
x, z = bx(1620), bz(285)
prism(on_back, [(x + u, z + v) for u, v in circle(0.0050)], 0.0, 0.0024, "rubber", smooth=True)
prism(on_back, [(x + u, z + v) for u, v in circle(0.0030)], 0.0020, 0.0027, "vent")
prism(on_back, [(x + u, z + v) for u, v in circle(0.0008, 10)], 0.0012, 0.0025, "nickel")
L("POWER", 1620, 318, 0.0018)

# ── underside: the tray's embossed panels, vent slots front and back, four feet, a label ──
for y0 in (-D / 2 + 0.012, D / 2 - 0.016):
    for k in range(30):
        x = -A + 0.040 + k * 0.0082
        if abs(x) < 0.012: continue
        prism(on_bottom, [(x + u, y0 + v) for u, v in rr(0.0030, 0.0068, 0.0012, 2)], -0.0003, 0.0001, "vent")
for cx, cy, w, h in ((-0.065, -0.010, 0.060, 0.070), (0.050, 0.035, 0.050, 0.040), (0.000, 0.000, 0.180, 0.050)):
    prism(on_bottom, [(cx + u, cy + v) for u, v in rr(w, h, 0.006, 4)], -0.0002, 0.0004, "tray")
# rating label: blank lines and a made-up look, no real numbers
LX, LY, LW_, LH = 0.040, 0.010, 0.056, 0.044
prism(on_bottom, [(LX + u, LY + v) for u, v in rr(LW_, LH, 0.0008, 2)], 0.0003, 0.00055, "sticker")
random.seed(5)
for k in range(11):
    yr = LY + LH / 2 - 0.004 - k * 0.0034
    u = LX - LW_ / 2 + 0.004; end = LX + LW_ / 2 - 0.004 - random.random() * 0.014
    while u < end:
        wd = random.uniform(0.0012, 0.0045)
        prism(on_bottom, [(u, yr - 0.0005), (u + wd, yr - 0.0005), (u + wd, yr + 0.0005), (u, yr + 0.0005)], 0.0005, 0.0006, "ink")
        u += wd + 0.0009
FOOT = [(sx * (A - 0.030), sy * (D / 2 - 0.035)) for sx in (-1, 1) for sy in (-1, 1)]
for cx, cy in FOOT:
    add("feet", loft([[(cx + u, cy + v, z) for u, v in circle(r, 28)] for r, z in ((0.0078, 0.0), (0.0085, 0.0015), (0.0085, ZB + 0.0003))], True, False, True))
    prism(on_bottom, [(cx + u, cy + v) for u, v in circle(0.0105, 28)], -0.0001, 0.0002, "tray", smooth=True)

objs = []
for key in MATS:
    if key not in parts: continue
    bm = bmesh.new()
    for b in parts[key]:
        me = bpy.data.meshes.new("tmp"); b.to_mesh(me); b.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new("dcx %s" % key); bm.to_mesh(me); bm.free()
    name, col, rough, metal = MATS[key]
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
