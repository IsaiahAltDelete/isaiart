# Builds Spectrum's two wall-mounted MDU units for /equipment: the D3.1 MDU modem (EA2251SCS and kin) and the
# WiFi 6E MDU router (Askey MAX2V1K).
#
#   Run inside Blender (MCP, with MODEL / OUT globals) or -b -P equipment/tools/build_wall.py -- <modem|router> <out.glb>
#   MODEL "modem" -> wall-modem.glb, "router" -> wifi6e-wall.glb. Labels go on afterwards with labels/apply_labels.py.
#
# Sizes are the user guides' drawings: the modem 226 x 185 x 57 mm, the router 292 x 158 x 59 mm. One design
# language: a softly domed off-white face, ringed by a thin grey groove, set in a white front cover whose rim
# rolls back to the widest point; behind it a slightly narrower housing, its walls cut with front-to-back vent
# slots, that tapers to a flat wall plate with blue rubber pads.
#   Modem: three blue lights (Voice 1, Status, Voice 2) in the ring at the top, the logo under them. Underneath,
#   a pocket holds Voice 1-2, the lock screw, Coax and Power (red ring); on top, the label and Reset. On the wall
#   side, a bay at the upper left (seen from the front) holds the PoE Out 2.5G Internet port over a vent grille,
#   with a cable channel down to the bottom edge.
#   Router: one light in the ring at the bottom, the logo over it. Underneath, Lock, Reset and a blue 2.5G
#   Ethernet jack and a small label; on the wall side, a bay open through the left end holds Ethernet (blue),
#   PoE-in Internet (yellow) and Power; blue rubber bumpers curve round the four corners.
# Blender: up is +Z, the face looks along -Y (glTF +Z after export), the wall side is +Y.

import bpy, bmesh, math, os, sys
from mathutils import Matrix, Vector

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MODEL = ARGV[0] if ARGV else globals().get("MODEL", "modem")
ROUTER = MODEL == "router"
OUT = ARGV[1] if len(ARGV) > 1 else globals().get("OUT") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "models", "wifi6e-wall.glb" if ROUTER else "wall-modem.glb")

if ROUTER:
    W, H, D = 0.292, 0.158, 0.059
    R = 0.050            # plan corner radius of the outline seen from the front
    DF = 0.0080          # face inset from the outline
    DOME = 0.0035        # how far the face bulges past its edge
    LC = 0.026           # depth of the white front cover
    DB = 0.010           # how much narrower the housing is at the wall
    RIM = [(0.60, 0.0004), (0.30, 0.0025), (0.10, 0.0060), (0.0, 0.0120)]
else:
    W, H, D = 0.226, 0.185, 0.057
    R = 0.060
    DF = 0.0095
    DOME = 0.0030
    LC = 0.016
    DB = 0.007
    RIM = [(0.60, 0.0004), (0.30, 0.0020), (0.10, 0.0045), (0.0, 0.0085)]
ZC = H / 2
YF, YW = -D / 2, D / 2   # face apex plane and wall plate

MATS = {
    "shell": ("White • molded front cover", (0.80, 0.81, 0.82), 0.42, 0.0),
    "face": ("Off-white • matte face", (0.76, 0.77, 0.78), 0.55, 0.0),
    "ring": ("Gray • face ring", (0.20, 0.21, 0.23), 0.5, 0.0),
    "body": ("Light gray • vented housing", (0.66, 0.68, 0.70), 0.6, 0.0),
    "panel": ("Gray • port bay", (0.42, 0.44, 0.46), 0.6, 0.0),
    "vent": ("Socket & vent darkness", (0.0, 0.0, 0.0), 1.0, 0.0),
    "led": ("Blue • status light", (0.05, 0.25, 0.90), 0.3, 0.0),
    "logo": ("Gray • printed logo", (0.30, 0.31, 0.33), 0.5, 0.0),
    "legend": ("Gray • printed legends", (0.22, 0.23, 0.25), 0.5, 0.0),
    "pads": ("Blue • rubber pads", (0.10, 0.33, 0.85), 0.7, 0.0),
    "lan": ("Blue • LAN jack", (0.08, 0.36, 0.85), 0.45, 0.0),
    "wan": ("Yellow • Internet jack", (0.85, 0.60, 0.05), 0.45, 0.0),
    "red": ("Red • power ring", (0.70, 0.05, 0.04), 0.45, 0.0),
    "insert": ("Off-white • jack insert", (0.78, 0.78, 0.76), 0.5, 0.0),
    "nickel": ("Nickel • connector metal", (0.55, 0.57, 0.60), 0.28, 0.85),
    "gold": ("Gold • contacts", (0.59, 0.34, 0.06), 0.25, 0.8),
    "sticker": ("White • label stock", (0.86, 0.875, 0.89), 0.6, 0.0),
    "ink": ("Black • label print", (0.01, 0.01, 0.01), 0.5, 0.0),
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

def rr(w, h, r, n=6):
    """Rounded rectangle centred on 0, counter-clockwise from +X, as (u, v)."""
    r = min(r, w / 2 - 1e-6, h / 2 - 1e-6)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts

def circle(r, n=28, c=(0.0, 0.0)):
    return [(c[0] + r * math.cos(2 * math.pi * k / n), c[1] + r * math.sin(2 * math.pi * k / n)) for k in range(n)]

# ── the outline seen from the front, inset by d: a rounded rectangle whose points always fall in the same
# places (centre of the bottom first, then counter-clockwise seen from the front), so rings loft cleanly ──
NC, NSX, NSZ = 12, 16, 10
def outline(d):
    w, h = W - 2 * d, H - 2 * d
    r = max(min(R - d, w / 2 - 1e-5, h / 2 - 1e-5), 0.0015)
    hx, hz = w / 2 - r, h / 2 - r
    P = []
    arc = lambda cx, cz, a0: [(cx + r * math.cos(math.radians(a0 + 90 * k / NC)), cz + r * math.sin(math.radians(a0 + 90 * k / NC))) for k in range(NC)]
    P += [(hx * k / (NSX // 2), -h / 2) for k in range(NSX // 2)]
    P += arc(hx, -hz, -90)
    P += [(w / 2, -hz + 2 * hz * k / NSZ) for k in range(NSZ)]
    P += arc(hx, hz, 0)
    P += [(hx - 2 * hx * k / NSX, h / 2) for k in range(NSX)]
    P += arc(-hx, hz, 90)
    P += [(-w / 2, hz - 2 * hz * k / NSZ) for k in range(NSZ)]
    P += arc(-hx, -hz, 180)
    P += [(-hx + hx * k / (NSX // 2), -h / 2) for k in range(NSX // 2)]
    return [(x, ZC + z) for x, z in P]

def ring3(d, y):
    return [(x, y, z) for x, z in outline(d)]

# ── the face: a soft dome inside the grey ring ──
MAXIN = min(W, H) / 2 - 0.0025
def dome_y(inset):
    t = min(max((inset - DF) / (MAXIN - DF), 0.0), 1.0)
    return YF + DOME * (1 - t) ** 2
face_rings = []
for k in range(10, -1, -1):
    t = (k / 10) ** 1.4
    ins = DF + (MAXIN - DF) * t
    face_rings.append(ring3(ins, dome_y(ins)))
add("face", loft(face_rings, True, False))

# ── the cover: the groove ring, then the rim rolling out to the widest point and back to the seam ──
edge = (DF, YF + DOME)
band = [edge, (DF - 0.0006, YF + DOME + 0.0009), (DF - 0.0022, YF + DOME + 0.0009), (DF - 0.0028, YF + DOME + 0.0001)]
add("ring", loft([ring3(d, y) for d, y in band], False, False))
rim = [band[-1], (DF - 0.0034, YF + DOME - 0.0003)] + [(DF * f, YF + DOME + dy) for f, dy in RIM]
rim += [(0.0003, YF + LC - 0.003), (0.0016, YF + LC), (0.0030, YF + LC)]
add("shell", loft([ring3(d, y) for d, y in rim], False, False))

# ── the housing: from just inside the cover to the wall plate, tapering by DB ──
HOUSING = [(0.0032, YF + LC - 0.0012), (0.0032, YF + LC + 0.0004), (DB, YW - 0.004), (DB + 0.0016, YW - 0.0012), (DB + 0.0042, YW)]
def d_at(y):
    for (d0, y0), (d1, y1) in zip(HOUSING, HOUSING[1:]):
        if y0 <= y <= y1:
            return d0 + (d1 - d0) * (y - y0) / max(y1 - y0, 1e-9)
    return HOUSING[-1][0] if y > YW else HOUSING[0][0]
BODY = loft([ring3(d, y) for d, y in HOUSING], True, True)
Y1, Y2 = HOUSING[1][1], HOUSING[2][1]          # the straight, tapered stretch of the housing walls

def frame(origin, U, V, N):
    O, U, V, N = Vector(origin), Vector(U).normalized(), Vector(V).normalized(), Vector(N).normalized()
    return lambda u, v, o: tuple(O + U * u + V * v + N * o)

def side_frame(side, x0=0.0):
    """A frame on the flat top or bottom of the housing (side +1 top, -1 bottom): u is world x, v runs toward
    the wall along the taper, o is outward. Origin at x0, half way along the straight stretch."""
    ym = (Y1 + Y2) / 2
    z = lambda y: ZC + side * (H / 2 - d_at(y))
    V = Vector((0, Y2 - Y1, z(Y2) - z(Y1))).normalized()
    N = Vector((0, -V.z, V.y)) * side
    if N.z * side < 0: N = -N
    return frame((x0, ym, z(ym)), (1, 0, 0), V, N)

BACK = frame((0, YW, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0))          # u world x, v world z, o toward the wall

def prism(face, pts, o0, o1, mat, cap0=False, smooth=False):
    add(mat, loft([[face(u, v, o0) for u, v in pts], [face(u, v, o1) for u, v in pts]], cap0, True, smooth))

def annulus(face, r0, r1, o, mat, c=(0.0, 0.0), n=32):
    add(mat, loft([[face(u, v, o) for u, v in circle(r1, n, c)], [face(u, v, o) for u, v in circle(r0, n, c)]], False, False, False))

# ── text ──
FONT = bpy.data.fonts.load("C:/Windows/Fonts/arialbd.ttf", check_existing=True)
FONT_R = bpy.data.fonts.load("C:/Windows/Fonts/arial.ttf", check_existing=True)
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

def basis(face, rot=0.0):
    """Rotation taking text's XY plane (normal +Z) onto a frame's (u, v) plane, turned by rot degrees."""
    o = Vector(face(0, 0, 0))
    U, V, N = Vector(face(1, 0, 0)) - o, Vector(face(0, 1, 0)) - o, Vector(face(0, 0, 1)) - o
    if U.cross(V).dot(N) < 0: U = -U          # read the right way round from outside, never mirrored
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    U, V = U * c + V * s, V * c - U * s
    return Matrix(((U.x, V.x, N.x), (U.y, V.y, N.y), (U.z, V.z, N.z))).to_4x4()

def write(face, s, size, u, v, mat="legend", rot=0.0, font=None, o=0.00012, align="CENTER"):
    me = text_mesh(s, font or FONT_R, 0.00012 / size, align)
    place(me, Matrix.Translation(face(u, v, o)) @ basis(face, rot) @ Matrix.Scale(size, 4), mat)

def logo(width, at, R_, mat, thick=0.00016):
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
    bm = loft([[(u, v, -e) for u, v in tri], [(u, v, e) for u, v in tri]], True, True, False)
    me2 = bpy.data.meshes.new("tri"); bm.to_mesh(me2); bm.free()
    place(me2, M, mat)

# ── connectors, built facing out of a frame ──
def rj45(face, u, v, mat, rot=0.0):
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    T = lambda pts: [(u + a * c - b * s, v + a * s + b * c) for a, b in pts]
    prism(face, T(rr(0.0158, 0.0142, 0.0009, 2)), -0.0010, 0.00025, mat)
    prism(face, T(rr(0.0120, 0.0100, 0.0004, 2)), -0.0080, 0.00030, "vent")
    prism(face, T([(-0.0025, 0.0050), (0.0025, 0.0050), (0.0025, 0.0068), (-0.0025, 0.0068)]), -0.0010, 0.00030, "vent")
    for k in range(8):
        x = -0.0042 + k * 0.0012
        prism(face, T([(x - 0.00025, 0.0026), (x + 0.00025, 0.0026), (x + 0.00025, 0.0046), (x - 0.00025, 0.0046)]), 0.0, 0.00034, "gold")

def rj11(face, u, v):
    prism(face, [(u + a, v + b) for a, b in rr(0.0118, 0.0104, 0.0006, 2)], -0.0010, 0.00025, "insert")
    prism(face, [(u + a, v + b) for a, b in rr(0.0090, 0.0074, 0.0003, 2)], -0.0070, 0.00030, "vent")
    for k in range(4):
        x = u - 0.0018 + k * 0.0012
        prism(face, [(x - 0.00022, v + 0.0016), (x + 0.00022, v + 0.0016), (x + 0.00022, v + 0.0032), (x - 0.00022, v + 0.0032)], 0.0, 0.00034, "gold")

def coax(face, u, v):
    prism(face, circle(0.0052, 6, (u, v)), -0.001, 0.0030, "nickel")
    prism(face, circle(0.0047, 28, (u, v)), 0.0030, 0.0095, "nickel", smooth=True)
    prism(face, circle(0.0033, 24, (u, v)), 0.0090, 0.0096, "insert", smooth=True)
    prism(face, circle(0.0006, 10, (u, v)), 0.0090, 0.0112, "nickel", smooth=True)

def barrel(face, u, v, ring=None):
    if ring:
        annulus(face, 0.0058, 0.0068, 0.00012, ring, (u, v))
    prism(face, circle(0.0054, 32, (u, v)), -0.0010, 0.0003, "insert", smooth=True)
    prism(face, circle(0.0040, 28, (u, v)), -0.0080, 0.00035, "vent", smooth=True)
    prism(face, circle(0.0011, 12, (u, v)), -0.0060, 0.0001, "nickel", smooth=True)

def reset_button(face, u, v, r=0.0058):
    annulus(face, r, r + 0.0007, 0.00008, "vent", (u, v))
    prism(face, circle(r - 0.0002, 36, (u, v)), -0.001, 0.0004, "shell", smooth=True)
    # the circled-arrow icon
    pts_o = [(u + 0.0032 * math.cos(math.radians(a)), v + 0.0032 * math.sin(math.radians(a))) for a in range(110, 411, 15)]
    pts_i = [(u + 0.0025 * math.cos(math.radians(a)), v + 0.0025 * math.sin(math.radians(a))) for a in range(110, 411, 15)]
    add("legend", loft([[face(a, b, 0.00052) for a, b in pts_o], [face(a, b, 0.00052) for a, b in pts_i]], False, False, False))
    a1 = math.radians(110)
    tip = (u + 0.00285 * math.cos(a1), v + 0.00285 * math.sin(a1))
    tri = [(tip[0] + 0.0013, tip[1] + 0.0004), (tip[0] - 0.0004, tip[1] + 0.0012), (tip[0] - 0.0004, tip[1] - 0.0011)]
    prism(face, tri, 0.0004, 0.00053, "legend")

def lock_screw(face, u, v):
    annulus(face, 0.0032, 0.0045, 0.00005, "vent", (u, v))                       # the dark well round the head
    prism(face, circle(0.0031, 24, (u, v)), -0.0010, 0.0004, "nickel", smooth=True)
    prism(face, [(u - 0.0021, v - 0.0003), (u + 0.0021, v - 0.0003), (u + 0.0021, v + 0.0003), (u - 0.0021, v + 0.0003)], 0.0002, 0.00045, "vent")
    prism(face, [(u - 0.0003, v - 0.0021), (u + 0.0003, v - 0.0021), (u + 0.0003, v + 0.0021), (u - 0.0003, v + 0.0021)], 0.0002, 0.00045, "vent")

# ── vent slots round the housing walls, front to back ──
def ring_xy(d):
    P = outline(d)
    L = [0.0]
    for a, b in zip(P, P[1:] + P[:1]):
        L.append(L[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return P, L

def at_arc(P, L, s):
    s %= L[-1]
    i = max(k for k in range(len(P)) if L[k] <= s)
    a, b = P[i], P[(i + 1) % len(P)]
    t = (s - L[i]) / max(L[i + 1] - L[i], 1e-12)
    x, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
    tx, tz = b[0] - a[0], b[1] - a[1]; n = math.hypot(tx, tz) or 1
    return x, z, tz / n, -tx / n          # point and outward normal

def slots(pitch, width, ya, yb, skip):
    Pm, Lm = ring_xy(d_at((ya + yb) / 2))
    s = pitch / 2
    while s < Lm[-1]:
        x, z, _, _ = at_arc(Pm, Lm, s)
        if not skip(x, z):
            quad_o, quad_i = [], []
            for y, hw in ((ya, -1), (ya, 1), (yb, 1), (yb, -1)):
                P, L = ring_xy(d_at(y))
                k = L[-1] / Lm[-1]
                px, pz, nx, nz = at_arc(P, L, (s + hw * width / 2) * k)
                quad_o.append((px + nx * 0.00006, y, pz + nz * 0.00006))
                quad_i.append((px - nx * 0.0008, y, pz - nz * 0.0008))
            add("vent", loft([quad_i, quad_o], False, True, False))
        s += pitch

def round_slot(face, u0, u1, v, w, o=0.00005):
    pts = [(u0, v - w / 2), (u1, v - w / 2), (u1, v + w / 2), (u0, v + w / 2)]
    prism(face, pts, -0.0012, o, "vent")

cuts = []      # (frame, outline (u, v) points, o0, o1) boxes cut out of the housing
TOP, BOTTOM = side_frame(1), side_frame(-1)

if not ROUTER:
    # ── modem ──
    # underneath: the port pocket, 9 mm deep, the jacks facing down out of its ceiling
    PK = (-0.071, 0.081)
    vlen = (Y2 - Y1)
    cuts.append((BOTTOM, rr(PK[1] - PK[0], vlen - 0.006, 0.004, 4), (sum(PK) / 2, -0.0005), -0.009, 0.03))
    O = BOTTOM
    CEIL = lambda u, v, o: O(u, v, o - 0.009)
    rj11(CEIL, -0.0405, -0.002); rj11(CEIL, -0.0255, -0.002)
    write(CEIL, "Voice", 0.0030, -0.056, -0.002, rot=270)
    write(CEIL, "1", 0.0030, -0.0405, 0.0085, rot=180); write(CEIL, "2", 0.0030, -0.0255, 0.0085, rot=180)
    for x in (-0.0405, -0.0255):
        prism(CEIL, [(x - 0.004, 0.0062), (x, 0.0072), (x + 0.004, 0.0062), (x + 0.004, 0.0066), (x, 0.0076), (x - 0.004, 0.0066)], 0.0, 0.0002, "legend")
    lock_screw(CEIL, -0.003, -0.002)
    write(CEIL, "Lock", 0.0030, -0.003, -0.0105, rot=180)
    coax(CEIL, 0.019, -0.002)
    write(CEIL, "Coax", 0.0030, 0.019, 0.0085, rot=180)
    barrel(CEIL, 0.058, -0.002, ring="red")
    write(CEIL, "Power", 0.0030, 0.058, 0.0095, rot=180)
    # on top: Reset beside the label (the label itself is laid on by apply_labels), a small moulded chevron
    reset_button(TOP, 0.035, 0.001)
    write(TOP, "Reset", 0.0022, 0.035, 0.0105)
    for k in range(3):      # the Reset braille, three raised dots
        prism(TOP, circle(0.00045, 10, (0.0442 + 0.0011 * (k % 2), -0.0035 + 0.0028 * k)), 0.0, 0.0004, "shell", smooth=True)
    prism(TOP, [(-0.068, -0.010), (-0.058, -0.010), (-0.063, 0.006)], -0.0005, 0.0012, "shell")
    # walls: slots everywhere but round the label and Reset on top and the pocket underneath
    def skip(x, z):
        # the flat top and bottom sit DB-ish inside the outline, so test well inside the corner arcs
        if z > ZC + H / 2 - 0.015 and -0.066 < x < 0.047: return True
        if z < ZC - H / 2 + 0.015 and PK[0] - 0.004 < x < PK[1] + 0.004: return True
        return False
    slots(0.0042, 0.0019, Y1 + 0.004, YW - 0.006, skip)
    # wall side: the PoE bay at the upper left (seen from the front), its grille and the cable channel down
    BX0, BX1, BZ0, BZ1, BD = -0.088, -0.034, 0.082, 0.176, 0.016
    cuts.append((BACK, rr(BX1 - BX0, BZ1 - BZ0, 0.008, 6), ((BX0 + BX1) / 2, (BZ0 + BZ1) / 2), -BD, 0.02))
    cuts.append((BACK, rr(0.022, 0.12, 0.004, 4), (-0.053, 0.028), -0.009, 0.02))
    FLOOR = lambda u, v, o: BACK(u, v, o - BD)
    for k in range(15):
        round_slot(FLOOR, -0.0835, -0.050, 0.098 + k * 0.0048, 0.0018)
    WALL = frame((BX1, YW - BD / 2, 0), (0, 0, 1), (0, 1, 0), (-1, 0, 0))     # u world z, v world y
    rj45(WALL, 0.150, 0.0, "wan", rot=90)
    prism(BACK, [(-0.0315, 0.128), (-0.0300, 0.128), (-0.0300, 0.172), (-0.0315, 0.172)], 0.0, 0.00012, "wan")
    write(BACK, "Internet 2.5G", 0.0024, -0.0270, 0.150, rot=90)
    write(BACK, "PoE Out", 0.0020, -0.0232, 0.150, rot=90)
    # pads, bosses and the regulatory block are on the plate
    for x in (0.089, -0.089):
        for z in (0.057, 0.127):
            prism(BACK, [(x + a, z + b) for a, b in rr(0.0062, 0.021, 0.0030, 5)], -0.0005, 0.0013, "pads", smooth=True)
    for x, z in ((0.015, 0.150), (0.088, 0.040), (-0.062, 0.040)):
        annulus(BACK, 0.0045, 0.0075, 0.0009, "body", (x, z))
        prism(BACK, [(x + a, z + b) for a, b in circle(0.0075, 32)], 0.0, 0.0009, "body", smooth=True)
        prism(BACK, [(x + a, z + b) for a, b in circle(0.0042, 28)], 0.0005, 0.00095, "vent", smooth=True)
        prism(BACK, [(x - 0.0014, z - 0.0085), (x + 0.0014, z - 0.0085), (x + 0.0014, z), (x - 0.0014, z)], 0.0005, 0.00095, "vent")
    # the face: three lights in the ring at the top, the logo below them
    zt = ZC + H / 2 - (DF - 0.0010)
    for x, w in ((-0.020, 0.0070), (0.0, 0.0100), (0.020, 0.0070)):
        y = YF + DOME + 0.0002
        add("led", loft([[(x - w / 2, y - 0.0003, zt - 0.0006), (x + w / 2, y - 0.0003, zt - 0.0006), (x + w / 2, y - 0.0003, zt + 0.0006), (x - w / 2, y - 0.0003, zt + 0.0006)],
                          [(x - w / 2, y + 0.0012, zt - 0.0006), (x + w / 2, y + 0.0012, zt - 0.0006), (x + w / 2, y + 0.0012, zt + 0.0006), (x - w / 2, y + 0.0012, zt + 0.0006)]], True, True, False))
    LZ, LW = ZC + H / 2 - DF - 0.017, 0.048
else:
    # ── router ──
    # underneath: Lock, Reset and the LAN jack, a small serial label at the right
    reset_button(BOTTOM, -0.010, 0.001, r=0.0055)
    lock_screw(BOTTOM, -0.041, 0.002)
    rj45(BOTTOM, 0.016, 0.001, "lan")
    for x, s, mat in ((-0.041, "Lock", None), (-0.010, "Reset", None), (0.016, "Ethernet", "lan")):
        write(BOTTOM, s, 0.0026, x, -0.0105, rot=180)
        if mat:
            prism(BOTTOM, [(x - 0.0055, -0.0130), (x + 0.0055, -0.0130), (x + 0.0055, -0.0124), (x - 0.0055, -0.0124)], 0.0, 0.00012, mat)
    prism(BOTTOM, [(0.075 + a, 0.0 + b) for a, b in rr(0.044, 0.016, 0.0012, 3)], -0.0002, 0.00015, "sticker")
    for k, ln in enumerate((0.030, 0.034, 0.026)):
        prism(BOTTOM, [(0.0555, 0.0045 - k * 0.0045), (0.0555 + ln, 0.0045 - k * 0.0045), (0.0555 + ln, 0.0060 - k * 0.0045), (0.0555, 0.0060 - k * 0.0045)], 0.0001, 0.00025, "ink")
    # wall side: the bay open through the left end (seen from the front), ports on its inner wall
    BX, BH, BD = -0.075, 0.043, 0.025
    cuts.append((BACK, rr(0.25, 2 * BH, 0.006, 6), (BX - 0.125, ZC), -BD, 0.02))
    WALL = frame((BX, YW - BD / 2, ZC), (0, 0, 1), (0, 1, 0), (-1, 0, 0))     # u world z, v world y
    rj45(WALL, 0.024, 0.0, "lan", rot=90)
    rj45(WALL, 0.0, 0.0, "wan", rot=90)
    barrel(WALL, -0.024, 0.0)
    FLOOR = lambda u, v, o: BACK(u, v, o - BD)
    for z, s, mat in ((0.024, "Ethernet", "lan"), (0.0, "Internet", "wan"), (-0.024, "Power", "red")):
        write(FLOOR, s, 0.0026, BX - 0.0085, ZC + z, rot=90)
        prism(FLOOR, [(BX - 0.0050, ZC + z - 0.0060), (BX - 0.0044, ZC + z - 0.0060), (BX - 0.0044, ZC + z + 0.0060), (BX - 0.0050, ZC + z + 0.0060)], 0.0, 0.00012, mat)
    write(FLOOR, "PoE In", 0.0019, BX - 0.0118, ZC, rot=90)
    for k in range(9):
        round_slot(FLOOR, -0.128, -0.100, ZC - 0.026 + k * 0.0065, 0.0022)
    # walls: slots everywhere but the bay end and the middle of the underside
    def skip(x, z):
        if x < -W / 2 + 0.02 and abs(z - ZC) < BH + 0.004: return True
        if z < ZC - H / 2 + 0.015 and -0.057 < x < 0.100: return True
        return False
    slots(0.0036, 0.0016, Y1 + 0.003, YW - 0.005, skip)
    # the plate: bumpers round the corners, keyholes, the raised blank where the bracket clips
    for cx, cz, a0 in ((W / 2 - R, H - R, 0), (-W / 2 + R, H - R, 90), (-W / 2 + R, R, 180), (W / 2 - R, R, 270)):
        r = R - DB - 0.0075
        pts_o = [(cx + (r + 0.0025) * math.cos(math.radians(a)), cz + (r + 0.0025) * math.sin(math.radians(a))) for a in range(a0 + 15, a0 + 76, 5)]
        pts_i = [(cx + (r - 0.0025) * math.cos(math.radians(a)), cz + (r - 0.0025) * math.sin(math.radians(a))) for a in range(a0 + 15, a0 + 76, 5)]
        ring_ = pts_o + pts_i[::-1]
        prism(BACK, ring_, -0.0005, 0.0014, "pads", smooth=True)
    for z in (H - 0.020, 0.030):
        prism(BACK, [(-0.025 + a, z + b) for a, b in circle(0.0048, 28)], -0.002, 0.00005, "vent", smooth=True)
        prism(BACK, [(-0.0265, z - 0.010), (-0.0235, z - 0.010), (-0.0235, z), (-0.0265, z)], -0.002, 0.00005, "vent")
    prism(BACK, [(0.093 + a, ZC + b) for a, b in rr(0.078, 0.092, 0.005, 4)], -0.0005, 0.0008, "body")
    LZ, LW = ZC - H / 2 + DF + 0.016, 0.050
    zb = ZC - H / 2 + (DF - 0.0010)
    y = YF + DOME + 0.0002
    add("led", loft([[(-0.006, y - 0.0003, zb - 0.0006), (0.006, y - 0.0003, zb - 0.0006), (0.006, y - 0.0003, zb + 0.0006), (-0.006, y - 0.0003, zb + 0.0006)],
                      [(-0.006, y + 0.0012, zb - 0.0006), (0.006, y + 0.0012, zb - 0.0006), (0.006, y + 0.0012, zb + 0.0006), (-0.006, y + 0.0012, zb + 0.0006)]], True, True, False))

# ── the face logo, tilted to the dome where it sits ──
ins_c = (ZC + H / 2 - LZ) if not ROUTER else (LZ - (ZC - H / 2))
y0, y1 = dome_y(ins_c - 0.004), dome_y(ins_c + 0.004)
tilt = math.atan2(y1 - y0, 0.008) * (1 if not ROUTER else -1)
R_FACE = Matrix.Rotation(tilt, 4, "X") @ Matrix.Rotation(math.radians(90), 4, "X")
logo(LW, (0, (y0 + y1) / 2 - 0.0002, LZ), R_FACE, "logo")

# ── cut the bays and pockets out of the housing, then gather and export ──
me = bpy.data.meshes.new("body"); BODY.to_mesh(me); BODY.free()
body_ob = bpy.data.objects.new("body", me); bpy.context.scene.collection.objects.link(body_ob)
for face, pts, (cu, cv), o0, o1 in cuts:
    cbm = loft([[face(cu + u, cv + v, o) for u, v in pts] for o in (o0, o1)], True, True, False)
    cme = bpy.data.meshes.new("cut"); cbm.to_mesh(cme); cbm.free()
    cob = bpy.data.objects.new("cut", cme); bpy.context.scene.collection.objects.link(cob)
    mod = body_ob.modifiers.new("cut", "BOOLEAN"); mod.operation = "DIFFERENCE"; mod.object = cob; mod.solver = "EXACT"
    with bpy.context.temp_override(object=body_ob, active_object=body_ob):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cob); bpy.data.meshes.remove(cme)
body_ob.data.set_sharp_from_angle(angle=math.radians(35))
bm = bmesh.new(); bm.from_mesh(body_ob.data); bpy.data.objects.remove(body_ob)
add("body", bm)

objs = []
for key in MATS:
    if key not in parts: continue
    bm = bmesh.new()
    for b in parts[key]:
        me = bpy.data.meshes.new("tmp"); b.to_mesh(me); b.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    name, col, rough, metal = MATS[key]
    for pool in (bpy.data.objects, bpy.data.meshes, bpy.data.materials):   # keep the GLB's names free of .001s
        if pool.get(name) is not None: pool[name].name = name + "~old"
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*col, 1); p.inputs["Roughness"].default_value = rough; p.inputs["Metallic"].default_value = metal
    if key == "vent": p.inputs["Specular IOR Level"].default_value = 0.0
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); objs.append(ob)
    ob["wall"] = MODEL
for ob in bpy.context.scene.objects: ob.select_set(False)
for ob in objs: ob.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                          export_normals=True, export_texcoords=False, export_materials="EXPORT", export_cameras=False, export_lights=False)
print("wrote", OUT, len(objs))
