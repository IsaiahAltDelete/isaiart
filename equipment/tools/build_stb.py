# Builds Spectrum's main cable boxes for /equipment: the Spectrum 101 (HD receiver) and the Spectrum 201
# (HD DVR), Humax 101-H / 201-H and Technicolor 101-T / 201-T.
#
#   Run inside Blender (MCP, with MODEL / OUT globals) or -b -P equipment/tools/build_stb.py -- <101|201> <out.glb>
#
# Shape and sizes from the FCC external photos (O6ZSPECTRUM101-H, O6ZSPECTRUM201-H), measured off the rulers
# laid beside them: the 101 is about 225 x 168 mm and the 201 about 358 x 232 mm, both about 40 mm tall. The
# two share one design; the DVR is wider and deeper. A matte black box with crisp, lightly rounded edges,
# perforated with four-petal "flowers" of lens-shaped holes over the top (a ragged blank margin along the
# front, wider under the logo) and in patches on both ends. The front is a gloss black panel: a power button
# top left, a USB port under it, "Spectrum" printed beside that and a round button low on the right. The top
# carries a glossy "Spectrum>" at the front right and "Spectrum101/201" small at the front left. The back holds
# a recessed port panel: Cable In on a yellow block, analog/digital audio on a blue one, HDMI on yellow, then
# Network, USB and Power, with a row of lens holes along the top of the recess. Four round rubber feet.
# Blender: up is +Z, the front faces -Y (glTF +Z after export, like the other models).

import bpy, bmesh, math, os, random, sys
from mathutils import Matrix

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MODEL = ARGV[0] if ARGV else globals().get("MODEL", "101")
OUT = ARGV[1] if len(ARGV) > 1 else globals().get("OUT") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "models", "stb-%s.glb" % MODEL)

DVR = MODEL == "201"
W, D, H = (0.358, 0.232, 0.038) if DVR else (0.225, 0.168, 0.040)
FEET = 0.004
ZB, ZT = FEET, FEET + H
A = W / 2
RE = 0.0016               # rounding of every edge
RP = 0.0030               # plan corner radius
REC = 0.0045              # depth of the back port recess
P = 0.0155                # perforation pitch (flower to flower)

MATS = {
    "body": ("Black • matte textured shell", (0.012, 0.012, 0.013), 0.62, 0.0),
    "gloss": ("Piano black • front panel", (0.005, 0.005, 0.006), 0.07, 0.0),
    "vent": ("Perforation darkness", (0.0, 0.0, 0.0), 1.0, 0.0),
    "logo": ("Spectrum • gloss black logo", (0.003, 0.003, 0.0035), 0.08, 0.0),
    "print": ("Grey • printed front logo", (0.16, 0.165, 0.17), 0.45, 0.0),
    "panel": ("Charcoal • port panel", (0.018, 0.018, 0.02), 0.55, 0.0),
    "yellow": ("Yellow • printed port blocks", (0.80, 0.62, 0.02), 0.5, 0.0),
    "blue": ("Blue • printed audio block", (0.03, 0.28, 0.68), 0.5, 0.0),
    "legend": ("White • printed legends", (0.78, 0.80, 0.82), 0.5, 0.0),
    "ink": ("Black • print on the blocks", (0.01, 0.01, 0.01), 0.5, 0.0),
    "nickel": ("Nickel • connector metal", (0.55, 0.57, 0.60), 0.28, 0.85),
    "gold": ("Gold • contacts", (0.59, 0.34, 0.06), 0.25, 0.8),
    "white": ("White • RCA insulator", (0.80, 0.80, 0.78), 0.4, 0.0),
    "red": ("Red • RCA insulator", (0.62, 0.04, 0.03), 0.4, 0.0),
    "orange": ("Red-orange • power jack", (0.80, 0.16, 0.05), 0.4, 0.0),
    "sticker": ("White • barcode sticker", (0.82, 0.83, 0.83), 0.6, 0.0),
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

def rr(w, h, r, n=6):
    """Rounded rectangle centred on 0, counter-clockwise from +X, as (u, v)."""
    r = min(r, w / 2 - 1e-6, h / 2 - 1e-6)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts

def circle(r, n=28):
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]

# frames for flat features: map (u, v, out) on a face to world
def on_top(u, v, o):   return (u, v, ZT + o)
def on_front(u, v, o): return (u, -D / 2 - o, v)
YP = D / 2 - REC           # the back panel's face
def on_back(u, v, o):  return (u, YP + o, v)          # u is world x (seen from behind, +x is on the left)
def on_end(sx):
    return lambda u, v, o: (sx * (A + o), u, v)

def prism(face, pts, o0, o1, mat, cap0=False, smooth=False):
    add(mat, loft([[face(u, v, o0) for u, v in pts], [face(u, v, o1) for u, v in pts]], cap0, True, smooth))

# ── body: plan rings up the height, every edge rounded by RE ──
def ring(z):
    t = 0.0
    if z < ZB + RE: t = RE - math.sqrt(max(RE * RE - (ZB + RE - z) ** 2, 0))
    if z > ZT - RE: t = RE - math.sqrt(max(RE * RE - (z - (ZT - RE)) ** 2, 0))
    return [(u, v, z) for u, v in rr(W - 2 * t, D - 2 * t, RP - 0.5 * t, 6)]
zs = [ZB + RE * (1 - math.cos(math.radians(a))) for a in (0, 30, 60, 90)]
zs += [ZT - RE + RE * math.sin(math.radians(a)) for a in (0, 30, 60, 90)]
BODY = loft([ring(z) for z in zs], True, True)

# ── perforation: four lens holes around each flower centre, petals on the diagonals ──
LL, LW, LC = 0.0084, 0.0033, 0.0052          # lens length, width, centre distance from the flower centre
def lens(cx, cy, ang, n=7):
    pts = []
    for k in range(n + 1):
        u = -LL / 2 + LL * k / n
        pts.append((u, LW / 2 * (1 - (2 * u / LL) ** 2)))
    for k in range(1, n):
        u = LL / 2 - LL * k / n
        pts.append((u, -LW / 2 * (1 - (2 * u / LL) ** 2)))
    c, s = math.cos(ang), math.sin(ang)
    return [(cx + u * c - v * s, cy + u * s + v * c) for u, v in pts]

def petals(cx, cy, keep=lambda k: True):
    out = []
    for k, a in enumerate((45, 135, 225, 315)):
        if keep(k):
            ang = math.radians(a)
            out.append(lens(cx + LC * math.cos(ang), cy + LC * math.sin(ang), ang))
    return out

def hole(face, pts):
    prism(face, pts, -0.0007, 0.00005, "vent", cap0=False)

random.seed(201 if DVR else 101)
REACH = (LC + LL / 2) * 0.7072 + 0.0006       # a flower's half-extent along x or y
# top: flowers on a square grid; a ragged blank margin along the front, deeper under the logo
nx = int((W - 0.012 - 2 * REACH) // P) + 1
ny = int((D - 0.012 - 2 * REACH) // P) + 1
x0 = -(nx - 1) * P / 2
y0 = -(ny - 1) * P / 2
LOGO_X0 = 0.14 * W                           # the logo's blank patch starts here
sky = []
lvl = 1
for i in range(nx):
    x = x0 + i * P
    if x > LOGO_X0:
        lvl = 3 if random.random() < 0.75 else 4
    else:
        lvl = max(1, min(2 + (1 if x < -0.3 * W else 0), lvl + random.choice((-1, 0, 0, 1))))
    sky.append(lvl)
for i in range(nx):
    for j in range(ny):
        if j < sky[i]:
            continue
        x, y = x0 + i * P, y0 + j * P
        edge = j == sky[i] or (i > 0 and j < sky[i - 1]) or (i + 1 < nx and j < sky[i + 1])
        keep = (lambda k: random.random() < 0.55) if edge else (lambda k: True)
        if not edge and random.random() < 0.015:
            continue
        for pts in petals(x, y, keep):
            hole(on_top, pts)

# ends: two rows of flowers in patches toward the back
for sx in (-1, 1):
    face = on_end(sx)
    nye = int((D - 0.03) // P)
    for j in range(nye):
        y = -D / 2 + 0.03 + REACH + j * P
        if y > D / 2 - REACH - 0.006: break
        for zc in (ZB + 0.30 * H, ZB + 0.30 * H + P):
            if zc + REACH > ZT - 0.0035: continue
            t = (y + D / 2) / D
            if t < 0.06 + 0.10 * random.random(): continue
            if random.random() < 0.12: continue
            keep = (lambda k: random.random() < 0.6) if t < 0.2 else (lambda k: True)
            for pts in petals(y, zc, keep):        # on_end's u is world y
                hole(face, pts)

# ── back recess (cut below) ──
RZ0, RZ1 = ZB + 0.0030, ZT - 0.0030
RX = A - 0.010
cut_back = (rr(2 * RX, RZ1 - RZ0, 0.0015, 3), (RZ0 + RZ1) / 2)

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
def write(s, size, at, R, mat, font=None, thick=0.00025, align="CENTER"):
    me = text_mesh(s, font or FONT_R, thick / 2 / size, align)
    place(me, Matrix.Translation(at) @ R @ Matrix.Scale(size, 4), mat)

def logo(size, at, R, mat, thick, arrow=True):
    """'Spectrum' with its arrowhead, centred on `at` as a whole."""
    me = text_mesh("Spectrum", FONT, thick / 2 / size)
    xs = [v.co.x for v in me.vertices]; x1 = max(xs); xw = x1 - min(xs)
    m = [v.co.y for v in me.vertices if v.co.x > x1 - 0.55]
    top, bot = max(m), min(m); xh = top - bot
    h = 0.75 * xh; w = 0.8 * h; gap = 0.16 * xh
    shift = -(gap + w) / 2 if arrow else 0.0
    M = Matrix.Translation(at) @ R @ Matrix.Scale(size, 4) @ Matrix.Translation((shift, 0, 0))
    place(me, M, mat)
    if arrow:
        cx = x1 + gap + w / 2; cz = (top + bot) / 2
        tri = [(cx - w / 2, cz - h / 2), (cx + w / 2, cz), (cx - w / 2, cz + h / 2)]
        e = thick / 2 / size
        bm = loft([[(u, v, -e) for u, v in tri], [(u, v, e) for u, v in tri]], True, True, False)
        me2 = bpy.data.meshes.new("tri"); bm.to_mesh(me2); bm.free()
        place(me2, M, mat)

# ── top print: gloss logo at the front right, the model name small at the front left ──
lsize = 0.0165 if DVR else 0.0112
logo(lsize, (0.30 * W, -D / 2 + (0.022 if DVR else 0.017), ZT + 0.00008), Matrix(), "logo", 0.00016)
write("Spectrum%s" % MODEL, 0.0034, (-A + 0.014, -D / 2 + 0.010, ZT + 0.00006), Matrix(), "print", align="LEFT")

# ── front: gloss panel, power button, USB, printed logo, round button ──
box(-A + RE, A - RE, -D / 2 - 0.0003, -D / 2 + 0.001, ZB + RE, ZT - RE, "gloss")
FY = lambda o: -D / 2 - 0.0003 - o
XB = -A + 0.016
ZPW, ZLO = ZT - 0.0085, ZB + 0.0125
prism(on_front, [(XB + u, ZPW + v) for u, v in circle(0.0036)], -0.002, 0.0003 + 0.0003, "body", smooth=True)
prism(on_front, [(XB + u, ZPW + v) for u, v in circle(0.0028)], 0.0005, 0.0009, "gloss", smooth=True)
prism(on_front, [(XB + u, ZLO + v) for u, v in rr(0.0130, 0.0062, 0.0006, 2)], -0.001, 0.0005, "nickel")
prism(on_front, [(XB + u, ZLO + v) for u, v in rr(0.0118, 0.0050, 0.0004, 2)], 0.0002, 0.00055, "vent")
box(XB - 0.0050, XB + 0.0050, FY(0.00058), FY(0.0004), ZLO - 0.0004, ZLO + 0.0012, "panel")
logo(0.0085 if DVR else 0.0080, (-A + (0.072 if DVR else 0.058), FY(0.00008), ZLO), R_FRONT, "print", 0.00014)
XR = A - 0.016
prism(on_front, [(XR + u, ZLO + v) for u, v in circle(0.0034)], -0.002, 0.0006, "body", smooth=True)
prism(on_front, [(XR + u, ZLO + v) for u, v in circle(0.0026)], 0.0005, 0.0010, "gloss", smooth=True)

# ── back: printed blocks, ports, legends ──
def bx(frac):   # x from a fraction across the back photo (seen from behind, its left edge is +x)
    return (0.5 - frac) * W
ZH = lambda f: ZB + f * H        # z from a fraction of the height
ZP = ZH(0.50)                    # port centre line
ZL = ZH(0.27)                    # legend line under the ports
ZU = ZH(0.73)                    # legend line over the ports
ZBLK0, ZBLK1 = ZH(0.17), ZH(0.80)
def block(f0, f1, mat, z0=ZBLK0, z1=ZBLK1):
    prism(on_back, [(u, v) for u, v in [(bx(f0), z0), (bx(f1), z0), (bx(f1), z1), (bx(f0), z1)]], -0.0004, 0.00012, mat)
def label(s, f, z, size=0.0022, mat="legend", font=None):
    write(s, size, (bx(f), YP + 0.0002, z), R_BACK, mat, font)

if DVR:
    F = dict(coax=(0.075, 0.13), audio=(0.27, 0.40), rca=(0.293, 0.338), opt=0.375, hdmi=(0.405, 0.462),
             net=0.494, usb=0.548, pwr=0.585, sticker=(0.155, 0.258))
else:
    F = dict(coax=(0.095, 0.175), audio=(0.39, 0.60), rca=(0.425, 0.49), opt=0.555, hdmi=(0.60, 0.69),
             net=0.74, usb=0.815, pwr=0.89, sticker=None)

# Cable In: yellow block, F connector (hex nut, threaded barrel, centre pin)
block(*F["coax"], "yellow")
xc = bx(sum(F["coax"]) / 2)
hexa = [(xc + 0.0058 * math.cos(math.radians(30 + 60 * k)), ZP + 0.0058 * math.sin(math.radians(30 + 60 * k))) for k in range(6)]
prism(on_back, hexa, -0.001, 0.0040, "nickel")
prism(on_back, [(xc + u, ZP + v) for u, v in circle(0.0047)], 0.0040, 0.0105, "nickel", smooth=True)
prism(on_back, [(xc + u, ZP + v) for u, v in circle(0.0036)], 0.0101, 0.01055, "panel")
prism(on_back, [(xc + u, ZP + v) for u, v in circle(0.0006, 10)], 0.0101, 0.0112, "nickel")
label("Cable In", sum(F["coax"]) / 2, ZL - 0.0010, 0.0024, "ink", FONT)

# audio: blue block, white and red RCA, optical
block(*F["audio"], "blue")
for f, col in zip(F["rca"], ("white", "red")):
    x = bx(f)
    prism(on_back, [(x + u, ZP + v) for u, v in circle(0.0043)], -0.001, 0.0035, "nickel", smooth=True)
    prism(on_back, [(x + u, ZP + v) for u, v in circle(0.0031)], 0.0030, 0.0040, col, smooth=True)
    prism(on_back, [(x + u, ZP + v) for u, v in circle(0.0012, 12)], 0.0036, 0.0041, "vent")
x = bx(F["opt"])
prism(on_back, [(x + u, ZP + v) for u, v in rr(0.0085, 0.0080, 0.0008, 2)], -0.001, 0.0022, "panel")
prism(on_back, [(x + u, ZP + v) for u, v in rr(0.0050, 0.0046, 0.0012, 3)], 0.0021, 0.0025, "vent")
label("Analog", sum(F["rca"]) / 2, ZL + 0.0008, 0.0019)
label("Digital", F["opt"], ZL + 0.0008, 0.0019)
label("Audio (optional)", sum(F["audio"]) / 2, ZH(0.10), 0.0026)

# HDMI: yellow block, trapezoid shell
block(*F["hdmi"], "yellow")
x = bx(sum(F["hdmi"]) / 2)
trap = lambda w, h, c: [(x + w / 2, ZP + h / 2), (x - w / 2, ZP + h / 2), (x - w / 2, ZP - h / 2 + c),
                        (x - w / 2 + c, ZP - h / 2), (x + w / 2 - c, ZP - h / 2), (x + w / 2, ZP - h / 2 + c)]
prism(on_back, trap(0.0152, 0.0062, 0.0018), -0.001, 0.0020, "nickel")
prism(on_back, trap(0.0138, 0.0049, 0.0014), 0.0018, 0.0024, "vent")
box(x - 0.0055, x + 0.0055, YP + 0.0022, YP + 0.0025, ZP + 0.0002, ZP + 0.0012, "panel")
label("Video + Audio", sum(F["hdmi"]) / 2, ZU, 0.0018, "ink")
label("HDMI", sum(F["hdmi"]) / 2, ZL, 0.0024, "ink", FONT)
label("To TV", sum(F["hdmi"]) / 2, ZH(0.10), 0.0026)

# Network: shielded RJ45
x = bx(F["net"])
prism(on_back, [(x + u, ZP + 0.0004 + v) for u, v in rr(0.0160, 0.0140, 0.0006, 2)], -0.001, 0.0022, "nickel")
mouth = [(0.0059, -0.0052), (0.0059, 0.0032), (0.0028, 0.0032), (0.0028, 0.0052), (-0.0028, 0.0052),
         (-0.0028, 0.0032), (-0.0059, 0.0032), (-0.0059, -0.0052)]
prism(on_back, [(x + u, ZP + 0.0004 + v) for u, v in mouth], 0.0012, 0.0024, "vent")
for k in range(8):
    u = -0.0045 + k * 0.0013
    box(x + u - 0.0002, x + u + 0.0002, YP + 0.0024, YP + 0.0026, ZP - 0.0048, ZP - 0.0022, "gold")
label("Network", F["net"], ZL - 0.0010, 0.0022, font=FONT)

# USB, upright
x = bx(F["usb"])
prism(on_back, [(x + u, ZP + v) for u, v in rr(0.0066, 0.0138, 0.0005, 2)], -0.001, 0.0018, "nickel")
prism(on_back, [(x + u, ZP + v) for u, v in rr(0.0054, 0.0124, 0.0003, 2)], 0.0016, 0.0020, "vent")
box(x - 0.0024, x - 0.0006, YP + 0.0019, YP + 0.0021, ZP - 0.0055, ZP + 0.0055, "white")
label("USB", F["usb"], ZL - 0.0010, 0.0022, font=FONT)

# Power: red-orange barrel jack
x = bx(F["pwr"])
prism(on_back, [(x + u, ZP + v) for u, v in circle(0.0050)], -0.001, 0.0022, "orange", smooth=True)
prism(on_back, [(x + u, ZP + v) for u, v in circle(0.0030)], 0.0018, 0.0026, "vent")
prism(on_back, [(x + u, ZP + v) for u, v in circle(0.0008, 10)], 0.0012, 0.0024, "nickel")
label("+12V DC In", F["pwr"], ZU, 0.0016)
label("Power", F["pwr"], ZL - 0.0010, 0.0022, font=FONT)

# DVR: the white barcode sticker between Cable In and the audio block
if F["sticker"]:
    f0, f1 = F["sticker"]
    prism(on_back, [(bx(f0), ZH(0.24)), (bx(f1), ZH(0.24)), (bx(f1), ZH(0.80)), (bx(f0), ZH(0.80))], -0.0004, 0.00018, "sticker")
    random.seed(7)
    for zr in (ZH(0.72), ZH(0.56), ZH(0.40)):
        u = bx(f0) - 0.004
        while u > bx(f1) + 0.004:
            wbar = random.choice((0.00025, 0.00025, 0.0005, 0.00075))
            box(u - wbar, u, YP + 0.00016, YP + 0.00026, zr - 0.0022, zr + 0.0022, "ink")
            u -= wbar + random.choice((0.00025, 0.0005))

# a row of lens holes along the top of the recess, and a grille past the ports on the DVR
for k in range(int((2 * RX - 0.02) // (P / 2))):
    x = -RX + 0.01 + k * P / 2
    ang = math.radians(45 if k % 2 else 135)
    hole(on_back, lens(x, RZ1 - 0.0042, ang))
if DVR:
    for i in range(int((bx(0.62) - bx(0.955)) // P) + 1):
        for zc in (ZH(0.36), ZH(0.36) + P * 0.5):
            x = bx(0.955) + REACH + i * P + (P / 2 if zc > ZH(0.4) else 0)
            if x > bx(0.62) - REACH: continue
            for pts in petals(x, zc, lambda k: zc < ZH(0.4) or k < 2):
                hole(on_back, pts)

# ── feet ──
for sx in (-1, 1):
    for sy in (-1, 1):
        cx, cy = sx * (A - 0.020), sy * (D / 2 - 0.018)
        add("feet", loft([[(cx + u, cy + v, z) for u, v in circle(0.0062, 24)] for z in (0.0, ZB + 0.0008)], True, False, True))

# ── cut the back recess, then gather and export ──
me = bpy.data.meshes.new("body"); BODY.to_mesh(me); BODY.free()
body_ob = bpy.data.objects.new("body", me); bpy.context.scene.collection.objects.link(body_ob)
outline, zc = cut_back
cbm = loft([[(u, y, zc + v) for u, v in outline] for y in (YP, D / 2 + 0.02)], True, True, False)
cme = bpy.data.meshes.new("cut"); cbm.to_mesh(cme); cbm.free()
cob = bpy.data.objects.new("cut", cme); bpy.context.scene.collection.objects.link(cob)
mod = body_ob.modifiers.new("cut", "BOOLEAN"); mod.operation = "DIFFERENCE"; mod.object = cob; mod.solver = "EXACT"
with bpy.context.temp_override(object=body_ob, active_object=body_ob):
    bpy.ops.object.modifier_apply(modifier=mod.name)
bpy.data.objects.remove(cob); bpy.data.meshes.remove(cme)
body_ob.data.set_sharp_from_angle(angle=math.radians(35))
bm = bmesh.new(); bm.from_mesh(body_ob.data); bpy.data.objects.remove(body_ob)
add("body", bm)
# the recess floor reads as the darker port panel
prism(on_back, [(u, zc + v) for u, v in outline], -0.0002, 0.00003, "panel")

objs = []
tag = "stb%s" % MODEL
for key in MATS:
    if key not in parts: continue
    bm = bmesh.new()
    for b in parts[key]:
        me = bpy.data.meshes.new("tmp"); b.to_mesh(me); b.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new("%s %s" % (tag, key)); bm.to_mesh(me); bm.free()
    name, col, rough, metal = MATS[key]
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*col, 1); p.inputs["Roughness"].default_value = rough; p.inputs["Metallic"].default_value = metal
    if key == "vent": p.inputs["Specular IOR Level"].default_value = 0.0
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); objs.append(ob)
    ob["stb"] = MODEL
for ob in bpy.context.scene.objects: ob.select_set(False)
for ob in objs: ob.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                          export_normals=True, export_texcoords=False, export_materials="EXPORT", export_cameras=False, export_lights=False)
print("wrote", OUT, len(objs))
