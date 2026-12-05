# Builds the Spectrum fiber ONU (SONU: SONUV1H Humax / SONUV1S Sagemcom / SONUV1N Hitron) for /equipment,
# replacing build_onu.py.
#
#   Run inside Blender (MCP or -b -P equipment/tools/build_fiber.py -- <out.glb>); writes models/fiber.glb.
#
# Shape from the product render on the cover of Spectrum's "ONU (SONU) Modem" user guide, the guide's rear I/O
# and top LED drawings: a low box whose shell is one band over the top and down both ends. At the front the
# top rolls over in a big hood, and under it a grille of fine vertical slots sits back between the two end
# walls, which run forward to the hood's face and frame it. The blue status light runs down the front edge of
# the right-hand wall, following the hood; the Voice and Battery lights are slits on the right-hand top edge.
# The top is perforated with front-to-back dashes that thicken toward the back, "Spectrum" is moulded into
# the right end, and a gloss black plate sits under the matte shell on two rubber rails. The back holds a
# rounded port panel (Power, Battery, 1G ATA, 10G Internet, Voice 1-2) over a band of slots, with the fiber
# entry cap low on the left and the reset button low on the right.
# Blender: up is +Z, the front faces -Y (glTF +Z after export, like the other models).

import bpy, bmesh, math, os, random, sys
from mathutils import Matrix

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGV[0] if ARGV else globals().get("OUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models", "fiber.glb")

W, D = 0.190, 0.138        # width (front edge) and depth; top view is 290 x 210 in the guide drawing
FEET = 0.005               # rubber rails
ZB, ZT = FEET, 0.042       # body bottom and top
A = W / 2
RF = 0.0190                # the bullnose: the roll of the top over the front, down to about half the height
RS = 0.006                 # rounding of the other top edges
RBOT = 0.0018              # rounding along the floor
RPF, RPB = 0.0030, 0.011   # plan corner radii: tight at the front (the end walls' edges), softer at the back
REC_F, REC_B = 0.0045, 0.007   # how far the slot band sits back between the end walls, and depth of the back recess
T_END = 0.0034             # thickness of the end walls that frame the grille
Z_LIP = ZT - RF + 0.0018   # the bullnose's lower edge, a little over its most forward point
Z_GR0 = ZB + 0.0022        # the slot band's foot (the base plate shows under it)

MATS = {
    "light": ("Blue • status light", (0.0, 0.05, 0.8), 0.23, 0.0),
    "body": ("Graphite • matte textured shell", (0.013, 0.013, 0.014), 0.7, 0.0),
    "face": ("Graphite • recessed faces", (0.008, 0.008, 0.009), 0.75, 0.0),
    "vent": ("Socket & vent darkness", (0.0, 0.0, 0.0), 1.0, 0.0),
    "dash": ("Graphite • perforation shadow", (0.002, 0.002, 0.0025), 0.9, 0.0),
    "logo": ("Spectrum • black embossed logo", (0.002, 0.002, 0.002), 0.22, 0.0),
    "lens": ("Smoked lens • unlit lights", (0.004, 0.005, 0.007), 0.3, 0.0),
    "panel": ("Charcoal • port panel", (0.022, 0.023, 0.025), 0.5, 0.0),
    "ata": ("ATA • grey jack", (0.42, 0.44, 0.46), 0.45, 0.0),
    "wan": ("Internet • yellow jack", (0.80, 0.47, 0.01), 0.4, 0.0),
    "voice": ("Voice • light grey jacks", (0.66, 0.68, 0.70), 0.45, 0.0),
    "gold": ("Gold • contacts", (0.59, 0.34, 0.06), 0.25, 0.8),
    "nickel": ("Nickel • connector metal", (0.45, 0.50, 0.56), 0.3, 0.8),
    "green": ("Green • link light", (0.05, 0.45, 0.12), 0.3, 0.0),
    "amber": ("Amber • activity light", (0.75, 0.38, 0.02), 0.3, 0.0),
    "legend": ("Warm white • printed legends", (0.72, 0.76, 0.79), 0.5, 0.0),
    "feet": ("Rubber • feet", (0.006, 0.006, 0.007), 0.75, 0.0),
    "base": ("Piano black • base plate", (0.004, 0.004, 0.005), 0.12, 0.0),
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

def rr(w, h, r, n=8):
    """Rounded rectangle centred on 0, counter-clockwise from +X, as (u, v)."""
    r = min(r, w / 2 - 1e-5, h / 2 - 1e-5)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts

def mouth(w, z0, z1, rtop, rbot, n=10):
    """Outline in (x, z) of an opening: big rounded top corners, small bottom ones, counter-clockwise."""
    pts = []
    for cx, cz, r, a0 in ((w / 2 - rtop, z1 - rtop, rtop, 0), (-w / 2 + rtop, z1 - rtop, rtop, 90),
                          (-w / 2 + rbot, z0 + rbot, rbot, 180), (w / 2 - rbot, z0 + rbot, rbot, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts

def half_at(outline, z):
    best = 0.0
    for (x0, z0), (x1, z1) in zip(outline, outline[1:] + outline[:1]):
        if (z0 - z) * (z1 - z) <= 0 and z0 != z1:
            best = max(best, x0 + (x1 - x0) * (z - z0) / (z1 - z0))
    return best

# ── body: plan rings stacked up the height; the front edge of the top rolls over in a big hood ──
def insets(z):
    f = g = 0.0
    if z > ZT - RF: f = RF - math.sqrt(max(RF * RF - (z - (ZT - RF)) ** 2, 0))
    if z > ZT - RS: g = RS - math.sqrt(max(RS * RS - (z - (ZT - RS)) ** 2, 0))
    if z < ZB + RBOT:
        b = RBOT - math.sqrt(max(RBOT * RBOT - (ZB + RBOT - z) ** 2, 0)); f = max(f, b); g = max(g, b)
    return f, g

NP = 12
def corner_c(z, which):
    f, g = insets(z)
    if which == "fr": r = max(RPF - max(f, g) * 0.3, 0.003); return (A - g - r, -D / 2 + f + r, r)
    if which == "fl": r = max(RPF - max(f, g) * 0.3, 0.003); return (-A + g + r, -D / 2 + f + r, r)
    if which == "bl": r = max(RPB - g, 0.003); return (-A + g + r, D / 2 - g - r, r)
    r = max(RPB - g, 0.003); return (A - g - r, D / 2 - g - r, r)

def plan_ring(z):
    pts = []
    for which, a0 in (("br", 0), ("bl", 90), ("fl", 180), ("fr", 270)):
        cx, cy, r = corner_c(z, which)
        for k in range(NP + 1):
            a = math.radians(a0 + 90 * k / NP)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
    return pts

zs = [ZB + RBOT * (1 - math.cos(math.radians(a))) for a in (0, 30, 60, 90)]
zs += [ZB + RBOT + (ZT - RF - ZB - RBOT) * k / 6 for k in range(1, 7)]
zs += [ZT - RF + RF * math.sin(math.radians(a)) for a in range(6, 91, 6)]
BODY = loft([plan_ring(z) for z in zs], True, True)

MOUTH_B = mouth(W - 0.010, ZB + 0.0010, ZT - 0.0055, 0.011, 0.0015)
cutters = [(MOUTH_B, D / 2 - REC_B, D / 2 + 0.03)]

# the front under the bullnose: a band of fine vertical slots, set back a hair between the end walls (cut below).
# The unit is a solid slab (owner's photo, wall-mounted): the band is shallow, not a mouth.
YG = -D / 2 + REC_F
x = -A + T_END + 0.0030
while x < A - T_END - 0.0025:
    box(x - 0.00040, x + 0.00040, YG - 0.0003, YG + 0.0012, Z_GR0 + 0.0016, Z_LIP - 0.0016, "vent")
    x += 0.0019

# glossy base plate under the shell, a hair proud of the walls
def base_ring(z, grow):
    pts = []
    for (cx, cy, r), a0 in (((A - RPB, D / 2 - RPB, RPB), 0), ((-A + RPB, D / 2 - RPB, RPB), 90),
                            ((-A + RPF, -D / 2 + RPF, RPF), 180), ((A - RPF, -D / 2 + RPF, RPF), 270)):
        for k in range(NP + 1):
            a = math.radians(a0 + 90 * k / NP)
            pts.append((cx + (r + grow) * math.cos(a), cy + (r + grow) * math.sin(a), z))
    return pts
add("base", loft([base_ring(ZB - 0.0003, 0.0001), base_ring(ZB + 0.0006, 0.0005), base_ring(ZB + 0.0014, 0.0005), base_ring(ZB + 0.0018, -0.0002)], True, True))

# ── top: a perforated plate inside a fine groove; dashes run front to back and thin out toward the hood ──
TX, TY0, TY1 = A - RS - 0.003, -D / 2 + RF + 0.001, D / 2 - RS - 0.003

random.seed(11)
ux, uy = 0.0030, 0.0021
row = 0
y = TY0 + 0.002
taken = []
while y < TY1 - 0.004:
    t = (y - TY0) / (TY1 - TY0)
    x = -TX + 0.004                  # fixed columns, as in the guide drawing
    while x < TX - 0.004:
        edge = 0.20 + 0.09 * math.sin(x * 40 + 1.3) + 0.05 * math.sin(x * 113 + 0.4)   # a ragged skyline
        p = 0.0 if t < edge else min(0.74, 0.16 + (t - edge) * 1.5)
        if random.random() < p:
            L = random.choice((0.0014, 0.0022, 0.0030, 0.0042, 0.0055, 0.0068))
            if random.random() < 0.35: L = 0.0011       # a round dot among the slots
            if all(abs(x - tx) > 0.001 or y - L / 2 > ty1 + 0.0016 for tx, ty1 in taken):
                yy = min(y + L / 2, TY1 - 0.004)
                if L < 0.0012:
                    ring = lambda z: [(x + 0.00058 * math.cos(math.radians(a)), y + 0.00058 * math.sin(math.radians(a)), z) for a in range(0, 360, 30)]
                    add("dash", loft([ring(ZT - 0.0006), ring(ZT + 0.00004)], True, True, False))
                else:
                    box(x - 0.00055, x + 0.00055, y - L / 2, yy, ZT - 0.0006, ZT + 0.00004, "dash")
                taken.append((x, yy))
        x += ux
    taken = [(tx, ty1) for tx, ty1 in taken if ty1 > y - 0.002]
    y += uy; row += 1

# ── lights: Voice and Battery are short slits on the right-hand top edge; the status light is laid on
# the right wall's front edge once the body exists (below) ──
def edge_slit(y0, y1, mat):
    cx, cz = A - RS, ZT - RS
    ring = lambda y: [(cx + (RS + o) * math.cos(math.radians(a)), y, cz + (RS + o) * math.sin(math.radians(a)))
                      for a, o in ((40, -0.0004), (52, -0.0004), (52, 0.0002), (40, 0.0002))]
    add(mat, loft([ring(y0), ring(y1)], True, True, False))
edge_slit(-D / 2 + RF + 0.004, -D / 2 + RF + 0.0085, "lens")
edge_slit(-D / 2 + RF + 0.011, -D / 2 + RF + 0.0155, "lens")

# ── text ──
FONT = bpy.data.fonts.load("C:/Windows/Fonts/arialbd.ttf")
FONT_R = bpy.data.fonts.load("C:/Windows/Fonts/arial.ttf")
def text_mesh(s, size, font, depth):
    cu = bpy.data.curves.new("t", "FONT"); cu.body = s; cu.font = font
    cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.size = 1.0; cu.extrude = depth / size; cu.resolution_u = 3
    ob = bpy.data.objects.new("t", cu); bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
    return me

def place(me, M, mat):
    me.transform(M)
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    for f in bm.faces: f.smooth = False
    add(mat, bm)

def back_text(s, x, z, size, mat="legend", font=None):
    me = text_mesh(s, size, font or FONT_R, 0.0003)
    place(me, Matrix.Translation((x, D / 2 - REC_B + 0.0009, z)) @ Matrix.Rotation(math.pi, 4, "Z")
          @ Matrix.Rotation(math.radians(90), 4, "X") @ Matrix.Scale(size, 4), mat)

# "Spectrum" with its arrow, moulded into the right end, reading front to back
def side_logo(yc, zc, size):
    me = text_mesh("Spectrum", size, FONT, 0.00012)
    xs = [v.co.x for v in me.vertices]; x1 = max(xs)
    m = [v.co.y for v in me.vertices if v.co.x > x1 - 0.55]
    top, bot = max(m), min(m); xh = top - bot
    M = (Matrix.Translation((A + 0.00002, yc, zc)) @ Matrix.Rotation(math.radians(90), 4, "Z")
         @ Matrix.Rotation(math.radians(90), 4, "X") @ Matrix.Scale(size, 4))
    place(me, M, "logo")
    h = 0.75 * xh; w = 0.8 * h
    cx = x1 + 0.16 * xh + w / 2; cz = (top + bot) / 2
    tri = [(cx - w / 2, cz - h / 2), (cx + w / 2, cz), (cx - w / 2, cz + h / 2)]
    # glyphs lie in the font's XY plane and extrude along Z, so the arrow must too
    bm = loft([[(u, v, -0.00012 / size) for u, v in tri], [(u, v, 0.00012 / size) for u, v in tri]], True, True, False)
    me2 = bpy.data.meshes.new("tri"); bm.to_mesh(me2); bm.free()
    place(me2, M, "logo")
# a round button on the left end near the front (wall-mount render): a ring standing out of the wall, the
# button sunk in it
def end_button(yc, zc):
    def ring(r, x):
        return [(x, yc + r * math.cos(2 * math.pi * k / 40), zc + r * math.sin(2 * math.pi * k / 40)) for k in range(40)]
    add("panel", loft([ring(0.0060, -A + 0.0004), ring(0.0060, -A - 0.0006), ring(0.0054, -A - 0.0008)], False, True, True))
    add("vent", loft([ring(0.0047, -A - 0.0009), ring(0.0047, -A + 0.0003)], True, False, False))
    add("panel", loft([ring(0.0042, -A - 0.0003), ring(0.0042, -A + 0.0003)], True, False, True))
    # its mark: a small open ring
    arc = [(-A - 0.00035, yc + 0.0016 * math.cos(math.radians(a)), zc + 0.0016 * math.sin(math.radians(a))) for a in range(50, 330, 20)]
    for p0, p1 in zip(arc, arc[1:]):
        add("legend", loft([[(p0[0], p0[1] + dy, p0[2] + dz) for dy, dz in ((0.0002, 0.0002), (-0.0002, 0.0002), (-0.0002, -0.0002), (0.0002, -0.0002))],
                            [(p1[0] - 0.00005, p1[1] + dy, p1[2] + dz) for dy, dz in ((0.0002, 0.0002), (-0.0002, 0.0002), (-0.0002, -0.0002), (0.0002, -0.0002))]], True, True, False))
end_button(-D / 2 + 0.024, ZB + 0.5 * (ZT - ZB))
side_logo(-D / 2 + 0.052, ZB + 0.45 * (ZT - ZB), 0.0118)

# ── back: port panel over a slot band, fiber entry cap and reset button low down ──
yb = D / 2 - REC_B
def px(u):   # x from the guide's rear drawing (shell spans 60..740 px)
    return -(u - 400) / 680 * W      # seen from behind, the drawing's left is +X
def pz(v):   # z from the drawing (shell top 215 px, shell bottom 358 px)
    return ZT - (v - 215) / 143 * (ZT - ZB)

PZ0, PZ1 = pz(318), ZT - 0.0078
pw = 2 * (half_at(MOUTH_B, (PZ0 + PZ1) / 2) - 0.0028)     # the panel's ends follow the recess walls
add("panel", loft([[(x, yb, z) for x, z in [(u, (PZ0 + PZ1) / 2 + v) for u, v in rr(abs(pw), PZ1 - PZ0, 0.0085)]],
                   [(x, yb + 0.0008, z) for x, z in [(u, (PZ0 + PZ1) / 2 + v) for u, v in rr(abs(pw), PZ1 - PZ0, 0.0085)]]], False, True, False))
yp = yb + 0.0008          # panel face
ZP = pz(264)               # port centre line
ZL = pz(302)               # label line

def disc(x, z, r, y0, y1, mat, n=24):
    ring = [(x + r * math.cos(2 * math.pi * k / n), z + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    add(mat, loft([[(u, y0, v) for u, v in ring], [(u, y1, v) for u, v in ring]], False, True, False))

# 1 Power: barrel socket
disc(px(180), ZP, 0.0042, yp - 0.001, yp + 0.0004, "nickel")
disc(px(180), ZP, 0.0030, yp - 0.0005, yp + 0.00045, "vent")
disc(px(180), ZP, 0.0008, yp - 0.0005, yp + 0.0005, "nickel")
# 2 Battery: round serial jack
disc(px(253), ZP, 0.0030, yp - 0.001, yp + 0.0003, "panel")
disc(px(253), ZP, 0.0019, yp - 0.0005, yp + 0.00035, "vent")

# RJ45 / RJ11 jacks: a coloured housing standing proud of the panel, a dark mouth with the latch notch
# on top, gold contacts along the bottom
def jack(xc, w, h, notch_w, mat, pins, leds=None):
    z0 = ZP
    add(mat, loft([[(xc + u, yp - 0.001, z0 + v) for u, v in rr(w + 0.0024, h + 0.0024, 0.0006, 2)],
                   [(xc + u, yp + 0.0006, z0 + v) for u, v in rr(w + 0.0024, h + 0.0024, 0.0006, 2)]], False, True, False))
    mouth = [(w / 2, -h / 2), (w / 2, h / 2 - 0.0022), (notch_w / 2, h / 2 - 0.0022), (notch_w / 2, h / 2),
             (-notch_w / 2, h / 2), (-notch_w / 2, h / 2 - 0.0022), (-w / 2, h / 2 - 0.0022), (-w / 2, -h / 2)]
    add("vent", loft([[(xc + u, yp - 0.0005, z0 + v) for u, v in mouth], [(xc + u, yp + 0.00065, z0 + v) for u, v in mouth]], False, True, False))
    pitch = (w - 0.0022) / (pins - 1)
    for k in range(pins):
        u = -w / 2 + 0.0011 + k * pitch
        box(xc + u - 0.00022, xc + u + 0.00022, yp + 0.0006, yp + 0.0007, z0 - h / 2 + 0.0006, z0 - h / 2 + 0.0034, "gold")
    if leds:
        for side, m in zip((-1, 1), leds):
            uu = side * (w / 2 - 0.0009)
            box(xc + uu - 0.0011, xc + uu + 0.0011, yp + 0.0006, yp + 0.0007, z0 + h / 2 - 0.0002, z0 + h / 2 + 0.0008, m)

RJW, RJH = 0.0118, 0.0100
# seen from behind, +X is the viewer's left, so the drawing's left LED (green) sits at +u
jack(px(347), RJW, RJH, 0.0060, "ata", 8, leds=("amber", "green"))
jack(px(420), RJW, RJH, 0.0060, "wan", 8)
# 5 Voice: two RJ11 in one light grey block
xv = px(553)
add("voice", loft([[(xv + u, yp - 0.001, ZP + v) for u, v in rr(0.0230, 0.0118, 0.0006, 2)],
                   [(xv + u, yp + 0.0006, ZP + v) for u, v in rr(0.0230, 0.0118, 0.0006, 2)]], False, True, False))
for dx in (-0.0056, 0.0056):
    mouth = [(0.0041, -0.0042), (0.0041, 0.0028), (0.0016, 0.0028), (0.0016, 0.0042), (-0.0016, 0.0042),
             (-0.0016, 0.0028), (-0.0041, 0.0028), (-0.0041, -0.0042)]
    add("vent", loft([[(xv + dx + u, yp - 0.0005, ZP + v) for u, v in mouth], [(xv + dx + u, yp + 0.00065, ZP + v) for u, v in mouth]], False, True, False))
    for k in range(4):
        u = -0.0021 + k * 0.0014
        box(xv + dx + u - 0.0002, xv + dx + u + 0.0002, yp + 0.0006, yp + 0.0007, ZP - 0.0036, ZP - 0.0012, "gold")

for s, u in (("Power", 180), ("Battery", 253), ("ATA", 347), ("Internet", 420), ("Voice", 553)):
    back_text(s, px(u), ZL, 0.0024)
back_text("1G", px(306), ZP - 0.0010, 0.0021)
back_text("10G", px(466), ZP - 0.0010, 0.0021)

# slot band below the panel
zs0, zs1 = ZB + 0.0032, PZ0 - 0.0022
xfib, rfib = px(271), 0.0095
xrst = px(636)
x = -A
while x < A:
    lim = min(half_at(MOUTH_B, zs0), half_at(MOUTH_B, zs1)) - 0.0035
    clear = abs(x - xfib) > rfib + 0.0016 and abs(x - xrst) > 0.0050
    if abs(x) + 0.0006 < lim and clear:
        box(x - 0.0007, x + 0.0007, yb - 0.0004, yb + 0.0005, zs0, zs1, "vent")
    x += 0.0026
# fiber entry: a round cap low on the left with a grip bar, cut off by the floor of the recess
zc = pz(349)
ring = [(xfib + rfib * math.cos(2 * math.pi * k / 40), max(zc + rfib * math.sin(2 * math.pi * k / 40), ZB + 0.0013)) for k in range(40)]
add("panel", loft([[(u, yb - 0.001, v) for u, v in ring], [(u, yb + 0.0014, v) for u, v in ring]], False, True, False))
box(xfib - 0.0040, xfib + 0.0040, yb + 0.0014, yb + 0.0022, zc - 0.0001, zc + 0.0017, "panel")
# reset: a small square button
zr = pz(340)
box(xrst - 0.0026, xrst + 0.0026, yb - 0.0005, yb + 0.0007, zr - 0.0026, zr + 0.0026, "panel")
box(xrst - 0.0012, xrst + 0.0012, yb + 0.0007, yb + 0.0011, zr - 0.0012, zr + 0.0012, "vent")

# ── rubber rails under each end ──
for sx in (-1, 1):
    x0, x1 = (px(230), px(145)) if sx > 0 else (px(655), px(570))
    pts = [(u, v) for u, v in rr(abs(x1 - x0), D - 0.024, 0.004, 4)]
    xc = (x0 + x1) / 2
    add("feet", loft([[(xc + u, v, 0.0) for u, v in pts], [(xc + u, v, ZB + 0.0012) for u, v in pts]], True, False, False))

# ── cut the back recess out of the body ──
me = bpy.data.meshes.new("body"); BODY.to_mesh(me); BODY.free()
body_ob = bpy.data.objects.new("body", me); bpy.context.scene.collection.objects.link(body_ob)
for outline, y0, y1 in cutters:
    cbm = loft([[(x, y0, z) for x, z in outline], [(x, y1, z) for x, z in outline]], True, True, False)
    cme = bpy.data.meshes.new("cut"); cbm.to_mesh(cme); cbm.free()
    cob = bpy.data.objects.new("cut", cme); bpy.context.scene.collection.objects.link(cob)
    mod = body_ob.modifiers.new("cut", "BOOLEAN"); mod.operation = "DIFFERENCE"; mod.object = cob; mod.solver = "EXACT"
    with bpy.context.temp_override(object=body_ob, active_object=body_ob):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cob); bpy.data.meshes.remove(cme)
# the grille recess: a section in (y, z) run between the end walls, its top corner rounded into the hood
def recess_outline(n=8):
    # the band's top meets the bullnose's edge on a small round
    r = 0.0012
    pts = [(-D / 2 - 0.02, Z_GR0), (YG, Z_GR0)]
    for k in range(n + 1):
        a = math.radians(90 * k / n)
        pts.append((YG - r + r * math.cos(a), Z_LIP - r + r * math.sin(a)))
    pts.append((-D / 2 - 0.02, Z_LIP))
    return pts
sec = recess_outline()
cbm = loft([[(xx, y, z) for y, z in sec] for xx in (-A + T_END, A - T_END)], True, True, False)
cme = bpy.data.meshes.new("cut"); cbm.to_mesh(cme); cbm.free()
cob = bpy.data.objects.new("cut", cme); bpy.context.scene.collection.objects.link(cob)
mod = body_ob.modifiers.new("cut", "BOOLEAN"); mod.operation = "DIFFERENCE"; mod.object = cob; mod.solver = "EXACT"
with bpy.context.temp_override(object=body_ob, active_object=body_ob):
    bpy.ops.object.modifier_apply(modifier=mod.name)
bpy.data.objects.remove(cob); bpy.data.meshes.remove(cme)
body_ob.data.set_sharp_from_angle(angle=math.radians(35))
bm = bmesh.new(); bm.from_mesh(body_ob.data); bpy.data.objects.remove(body_ob)

# the status light: a strip laid on the right wall's front edge, from the top down the hood, found by casting
# onto the finished shell from in front
from mathutils import Vector
from mathutils.bvhtree import BVHTree
tree = BVHTree.FromBMesh(bm)
XL, HW = A - T_END / 2, 0.0008
rows_ = []
for k in range(0, 31):
    ph = math.radians(6 + 86 * k / 30)                     # from the bullnose's lower edge to just onto the top
    d = Vector((0, -math.cos(ph), math.sin(ph)))          # outward normal of the hood at this angle
    o = Vector((0, -D / 2 + RF, ZT - RF)) + d * (RF + 0.01)
    row_ = []
    for u, lift in ((-HW, -0.0003), (HW, -0.0003), (HW, 0.00022), (-HW, 0.00022)):
        hit = tree.ray_cast(Vector((XL + u, o.y, o.z)), -d, 0.05)
        p = hit[0] if hit[0] is not None else Vector((XL + u, o.y, o.z)) - d * 0.01
        row_.append(p + d * lift)
    rows_.append(row_)
lb = bmesh.new()
vr = [[lb.verts.new(p) for p in r] for r in rows_]
for ra, rb in zip(vr, vr[1:]):
    for i in range(4):
        j = (i + 1) % 4
        lb.faces.new([ra[i], ra[j], rb[j], rb[i]])
lb.faces.new(vr[0]); lb.faces.new(vr[-1][::-1])
bmesh.ops.recalc_face_normals(lb, faces=lb.faces)
add("light", lb)
add("body", bm)

# ── export ──
objs = []
for key in MATS:
    if key not in parts: continue
    bm = bmesh.new()
    for b in parts[key]:
        me = bpy.data.meshes.new("tmp"); b.to_mesh(me); b.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new("onu " + key); bm.to_mesh(me); bm.free()
    name, col, rough, metal = MATS[key]
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*col, 1); p.inputs["Roughness"].default_value = rough; p.inputs["Metallic"].default_value = metal
    if key == "vent": p.inputs["Specular IOR Level"].default_value = 0.0   # holes: no sheen at grazing angles
    if key == "dash": p.inputs["Specular IOR Level"].default_value = 0.2
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); objs.append(ob)
for ob in bpy.context.scene.objects: ob.select_set(False)
for ob in objs: ob.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                          export_normals=True, export_texcoords=False, export_materials="EXPORT", export_cameras=False, export_lights=False)
print("wrote", OUT)
