# Builds the Spectrum Advanced WiFi 6 router (SAX1V1K Askey / SAX1V1R Sercomm / SAX1V1S Sagemcom) for /equipment.
#
#   F:/Blender/blender.exe -b --factory-startup -P equipment/tools/build_wifi6.py -- <out.glb>
#
# or from a live Blender session (the MCP): exec the file with OUT set in its globals; it builds into a
# scratch collection, exports, and removes what it made (KEEP in globals leaves it in "wifi6 build").
#
# Compress before it goes in equipment/models/wifi6.glb (after the stickers are applied, see
# labels/apply_labels.py):
#   npx -y @gltf-transform/cli@4.1.1 optimize in.glb out.glb --compress meshopt --texture-compress false --palette false
#
# Shape, rebuilt from Spectrum's own front drawing (status-light guide), its product render, and resale
# photos of the front, both ends and the back:
#   * a soft oval tower, wider (126 mm) than deep (86 mm), 259 mm tall at its high end;
#   * the top is cut on a slant ALONG THE WIDTH: seen from the front it falls about 27 mm to the left, and
#     it is filled with a grille of slats running the long way;
#   * a parting line a third of the way up; above it the sides draw in gently to the top, below it the
#     band tucks in a little to the foot;
#   * the lit "Spectrum" tab sits on the parting line at the front, set 20 mm toward the low (left) end;
#   * the status light is a wide slot across the bottom of the front;
#   * the ports are on the BACK, in a D-shaped scoop whose straight edge runs up the back near the high
#     end: padlock and pinhole, the round WPS/Reset button, three cyan LAN jacks, the yellow Internet
#     jack, the round power jack. The legends (Reset, Ethernet, Internet, Power, each with a coloured rule)
#     are printed round the corner beside them, and the black sticker sits on the scoop's turning wall.
#
# The shell and the port scoop are built with the front facing +X and the width along Y (the scoop's
# prism cuts along X), then turned so the front faces -Y for export like the other models.

import bpy, bmesh, math, os, sys
from mathutils import Matrix, Vector

if "OUT" not in globals():
    ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    OUT = ARGV[0] if ARGV else os.path.join(os.path.dirname(os.path.abspath(__file__)), "wifi6.glb")

H = 0.259                 # height at the high end of the slanted top
DROP = 0.027              # the top falls this much across the width, toward the low (left) end
DROPX = 0.008             # ...and this much from the front to the back (the end photos: the front edge stands highest)
ZS = 0.083                # parting line
WS, DS = 0.126, 0.086     # width (Y) and depth (X) at the parting line, the fullest section
WT, DT = 0.106, 0.075     # at the top
WB, DB = 0.116, 0.079     # at the foot
RB = 0.008                # rounding of the bottom edge
NSE = 2.4                 # superellipse exponent of the cross-section

MATS = {
    "light": ("Blue • status light", (0.0, 0.05, 0.8), 0.23, 0.0),          # first: the page faces it forward
    "body": ("Graphite • fine textured ABS", (0.012, 0.012, 0.013), 0.48, 0.0),
    "rim": ("Graphite • molded rims", (0.020, 0.020, 0.022), 0.36, 0.0),
    "vent": ("Socket & vent darkness", (0.0, 0.0, 0.0), 0.65, 0.0),
    "inset": ("Piano black • inset surrounds", (0.004, 0.004, 0.005), 0.12, 0.0),
    "badge": ("Spectrum • badge LED", (0.03, 0.16, 0.85), 0.2, 0.0),     # the light guide: lens walls, lit hard
    "lens": ("Spectrum • frosted lens", (0.015, 0.07, 0.60), 0.45, 0.0), # its frosted face, glowing softer
    "lettering": ("Spectrum • badge lettering", (0.85, 0.92, 1.0), 0.4, 0.0),
    "lan": ("LAN • cyan jack", (0.010, 0.33, 0.55), 0.35, 0.0),
    "wan": ("Internet • yellow jack", (0.80, 0.47, 0.01), 0.35, 0.0),
    "gold": ("Gold • contacts", (0.59, 0.34, 0.06), 0.25, 0.8),
    "nickel": ("Nickel • connector metal", (0.45, 0.50, 0.56), 0.30, 0.8),
    "feet": ("Rubber • feet & cable", (0.0, 0.01, 0.01), 0.65, 0.0),
    "legend": ("Warm white • printed legends", (0.72, 0.76, 0.79), 0.5, 0.0),
    "rule_blue": ("Legend rule • blue", (0.02, 0.13, 0.62), 0.5, 0.0),
    "rule_yellow": ("Legend rule • yellow", (0.75, 0.48, 0.02), 0.5, 0.0),
    "rule_red": ("Legend rule • red", (0.62, 0.05, 0.03), 0.5, 0.0),
}
parts = {k: [] for k in MATS}
made = []          # every datablock this run creates, removed again at the end in a live session


def add(key, bm):
    parts[key].append(bm)


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    made.append(ob)
    return ob


def clamp(v, lo=0.0, hi=1.0):
    return min(max(v, lo), hi)


def half(z):
    """half depth (X) and half width (Y) of the shell at height z."""
    if z >= ZS:
        t = clamp((z - ZS) / (H - ZS), 0.0, 1.2) ** 1.7
        d, w = DS + (DT - DS) * t, WS + (WT - WS) * t
        d, w = d - 0.0006, w - 0.0006       # the upper shell sits a hair inside the band
    else:
        t = ((ZS - z) / ZS) ** 1.8
        d, w = DS + (DB - DS) * t, WS + (WB - WS) * t
    if z < RB:
        s = RB - math.sqrt(max(RB * RB - (RB - z) ** 2, 0.0))
        d, w = d - 2 * s, w - 2 * s
    return d / 2, w / 2


def se(a, b, t):
    c, s = math.cos(t), math.sin(t)
    return (a * math.copysign(abs(c) ** (2 / NSE), c), b * math.copysign(abs(s) ** (2 / NSE), s))


def ring(z, n=160, inset=0.0):
    a, b = half(z)
    return [(x, y, z) for x, y in (se(a - inset, b - inset, 2 * math.pi * k / n) for k in range(n))]


def surf_x(y, z):
    """|x| of the shell (front or back face) at width position y and height z."""
    a, b = half(z)
    q = min(abs(y) / b, 1.0)
    return a * (1 - q ** NSE) ** (1 / NSE)


def loft(rings, cap0, cap1, smooth=True):
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    N = len(rings[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(N):
            j = (i + 1) % N
            f = bm.faces.new([a[i], a[j], b[j], b[i]]); f.smooth = smooth
    for r, want in ((vs[0], cap0), (vs[-1], cap1)):
        if want:
            f = bm.faces.new(r); f.smooth = False
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def rr(w, h, r, n=8):
    """rounded rectangle centred on the origin, counter-clockwise, as (u, v)."""
    r = min(r, w / 2 - 1e-6, h / 2 - 1e-6)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def circle(r, n=24):
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def side_prism(pts, x0, x1, closed=True):
    """a prism along X from a (y, z) outline."""
    return loft([[(x0, y, z) for y, z in pts], [(x1, y, z) for y, z in pts]], closed, closed, smooth=False)


# ── shell ──
SLOPE, SLOPEX = DROP / WS, DROPX / DS
PN = Vector((-SLOPEX, -SLOPE, 1.0)).normalized()         # the top plane: high at the front right, low at the back left


def top_z(x, y):
    return H - DROP / 2 - DROPX / 2 + SLOPE * y + SLOPEX * x


def roll_r(y):
    """the top edge rolls over in 4.5 mm at the high end, 7 mm at the low end."""
    t = clamp((y / (WS / 2) + 1) / 2)
    return 0.0045 + 0.0025 * (1 - t) ** 2


def rolled_ring(z, n=160):
    """a ring at height z, clamped to the slanted top and drawn in round the rolled edge."""
    pts = []
    for k in range(n):
        t = 2 * math.pi * k / n
        ze = z
        for _ in range(6):                     # settle onto the plane: the section changes with height
            a, b = half(ze)
            x, y = se(a, b, t)
            ze = min(z, top_z(x, y))
        a, b = half(ze)
        x, y = se(a, b, t)
        zp = top_z(x, y)
        r = roll_r(y)
        d = ze - (zp - r)
        if d > 0:
            nx, ny = x / a ** 2, y / b ** 2
            L = math.hypot(nx, ny)
            kk = r - math.sqrt(max(r * r - d * d, 0.0))
            x0, y0 = x, y
            x, y = x - nx / L * kk, y - ny / L * kk
            ze += top_z(x, y) - top_z(x0, y0)          # drawn in along the slope: keep the same depth under the plane
        pts.append((x, y, ze))
    return pts


zs = [0.0004, 0.001, 0.002, 0.003, 0.0045, 0.006, RB]
z = RB
while z < ZS - 0.005:
    z += 0.005; zs.append(min(z, ZS - 0.0012))
rings = [ring(z) for z in sorted(set(zs))]
rings += [ring(ZS - 0.0004, inset=0.0006), ring(ZS + 0.0004, inset=0.0006), ring(ZS + 0.0012)]
z = ZS + 0.0012
while z < H - DROP - DROPX - 0.012:
    z += 0.006; rings.append(ring(z))
while z < H:
    z += 0.0005; rings.append(rolled_ring(z))
rings.append(rolled_ring(H + 0.001))           # every point on the top plane: the cap's outline
BODY = loft(rings, True, True)
bmesh.ops.remove_doubles(BODY, verts=BODY.verts, dist=0.00008)
bmesh.ops.dissolve_degenerate(BODY, edges=BODY.edges, dist=0.00002)
BODY.normal_update()
top = max((f for f in BODY.faces if f.normal.dot(PN) > 0.995), key=lambda f: f.calc_area())
top.smooth = False
# a smooth rim inside the roll, then the grille floor 3 mm down
bmesh.ops.inset_region(BODY, faces=[top], thickness=0.0022, depth=0.0)
wall = bmesh.ops.inset_region(BODY, faces=[top], thickness=0.0001, depth=-0.003)
for f in wall["faces"]: f.smooth = False
top.material_index = 1                    # becomes the vent material
bmesh.ops.recalc_face_normals(BODY, faces=BODY.faces)
# grille slats: the long way (along the slope), spaced across the depth
U = Vector((1, 0, 0)); U = (U - PN * U.dot(PN)).normalized(); V = PN.cross(U).normalized()   # in the top plane
floor = [Vector(v.co) for v in top.verts]
c0 = sum(floor, Vector()) / len(floor)
poly = [((p - c0).dot(U), (p - c0).dot(V)) for p in floor]
umin, umax = min(p[0] for p in poly), max(p[0] for p in poly)
u = umin + 0.0022
while u < umax - 0.0015:
    vs_ = []
    for i in range(len(poly)):
        (u1, v1), (u2, v2) = poly[i - 1], poly[i]
        if (u1 - u) * (u2 - u) < 0:
            vs_.append(v1 + (u - u1) / (u2 - u1) * (v2 - v1))
    if len(vs_) >= 2:
        v0, v1 = min(vs_) + 0.0004, max(vs_) - 0.0004
        q = [c0 + U * uu + V * vv for uu, vv in ((u - 0.0006, v0), (u + 0.0006, v0), (u + 0.0006, v1), (u - 0.0006, v1))]
        add("rim", loft([[p + PN * 0.0001 for p in q], [p + PN * 0.0024 for p in q]], True, True, smooth=False))
    u += 0.0028

# the underside: a rubber plate just inside the rounded bottom edge
add("feet", loft([[(x * 0.86, y * 0.86, 0.0001) for x, y, _ in ring(0.0004)], [(x * 0.86, y * 0.86, 0.0006) for x, y, _ in ring(0.0004)]], True, True, smooth=False))

cutters = []

# ── front: the wide status-light slot across the bottom ──
SLOT_W, SLOT_H, SLOT_Z = 0.086, 0.0085, 0.0118
slot = [(y, SLOT_Z + z) for y, z in rr(SLOT_W, SLOT_H, SLOT_H / 2 - 0.0001, 10)]
cutters.append((loft([[(surf_x(y, z) - 0.0035, y, z) for y, z in slot], [(0.09, y, z) for y, z in slot]], True, True, smooth=False), "inset"))
lit = [(y, SLOT_Z + z) for y, z in rr(SLOT_W - 0.0016, SLOT_H - 0.0016, SLOT_H / 2 - 0.0009, 10)]
add("light", loft([[(surf_x(y, z) - 0.0037, y, z) for y, z in lit], [(surf_x(y, z) - 0.0030, y, z) for y, z in lit]], True, True, smooth=False))


# ── the port scoop, on the back corner of the high end ──
# Built in its own frame (opening facing -X, lateral position y, +y toward the front) and then turned so it
# faces PHI round from the back toward the high end: the end photos show it opening mostly sideways.
PHI = math.radians(55)
SCOOP_TURN = Matrix.Rotation(-PHI, 3, "Z")
_marks = (None, len(cutters))
_before = {id(b) for v in parts.values() for b in v}
_surf_front = surf_x


def surf_x(y, z):
    """in the scoop frame: how far along -X the shell's skin lies at lateral position y and height z."""
    a, b = half(z)
    c, s_ = math.cos(PHI), math.sin(PHI)

    def inside(r):
        px, py = -r * c + y * s_, r * s_ + y * c
        return abs(px / a) ** NSE + abs(py / b) ** NSE <= 1.0
    if not inside(0.0):
        return 0.0
    lo, hi = 0.0, 0.2
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if inside(mid) else (lo, mid)
    return lo


REAR_Y = 0.018                              # the scoop's straight edge, on the front side of the opening
FRONT_A = 0.058                             # how far it reaches toward the back
Z0, Z1 = 0.011, 0.168                       # bottom and top of the opening
RBOT = 0.008                                # rounding of its bottom corner
ARCH_H = 0.030                              # its top arch leaves the straight edge this far below the top


def scoop_outline(n=96):
    """D-shaped opening in (y, z): a straight edge, one arch over the top peaking 40% of the way across,
    a broad sweep down the far side and back along the bottom to a rounded corner."""
    W = FRONT_A
    yc = REAR_Y - 0.4 * W
    zc, b = (Z0 + Z1) / 2, (Z1 - Z0) / 2
    pts = []
    for k in range(n):
        y, z = se(0.6 * W, b, math.pi / 2 + math.pi * k / (n - 1))
        pts.append((yc + y, zc + z))
    for k in range(1, 9):
        t = -math.pi / 2 + (math.pi / 2) * k / 8
        pts.append((REAR_Y - RBOT + RBOT * math.cos(t), Z0 + RBOT + RBOT * math.sin(t)))
    for k in range(0, 17):
        t = (math.pi / 2) * k / 16
        pts.append((yc + 0.4 * W * math.cos(t), Z1 - ARCH_H + ARCH_H * math.sin(t)))
    out = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 1e-6:
            out.append(p)
    if math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < 1e-6:
        out.pop()
    return out


SCOOP = scoop_outline()
PY = 0.0065                                 # port column centre: clear of the lip's roll-up (LIP_Y)
PANEL_X = -(surf_x(PY, 0.09) - 0.0090)      # the port panel, about 9 mm under the skin
LIP_Y = 0.0135                              # between the panel and the straight edge the floor rolls up to the lip
PANEL_Y = -0.0050                           # beyond the port numbers the wall starts turning in
TURN_L = 0.020                              # ...over this width, from 20 to 60 degrees
TAN0, TAN1 = math.tan(math.radians(20)), math.tan(math.radians(60))
LEAN = math.tan(math.radians(7))            # the turning wall also leans back toward its top


MIN_D = 0.0078                              # the turning wall never rises closer than this under the skin, so
                                            # the mouth is a real edge all round and its lip can roll evenly
CUP_R = 0.0085                              # the floor rolls up into the bottom of the D on this radius
CUP_LIP = 0.0066                            # ...to this far under the skin at the bottom edge: a real wall under the
CUP_E0 = 0.0025                             # lip's round, met at a firm angle (the arc starts 2.5 mm in, not vertical)


def bottom_z(y):
    """the lowest point of the opening's outline above width position y."""
    best = None
    for i in range(len(SCOOP)):
        (y1, z1), (y2, z2) = SCOOP[i - 1], SCOOP[i]
        if (y1 - y) * (y2 - y) <= 0 and y1 != y2:
            zz = z1 + (y - y1) / (y2 - y1) * (z2 - z1)
            best = zz if best is None else min(best, zz)
    return Z0 if best is None else best


def smin(a, b, k):
    return (a + b - math.sqrt((a - b) ** 2 + k * k)) / 2


def turn_drop(sv):
    """how far the wall has come up from the panel, sv beyond the port numbers: 20 degrees easing to 60,
    then carrying on at 60 (no flat step where the turn ends)."""
    sv = max(sv, 0.0)
    if sv <= TURN_L:
        return TAN0 * sv + (TAN1 - TAN0) * sv * sv / (2 * TURN_L)
    return TAN0 * TURN_L + (TAN1 - TAN0) * TURN_L / 2 + TAN1 * (sv - TURN_L)


def smoothstep(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def smax(a, b, k):
    return (a + b + math.sqrt((a - b) ** 2 + k * k)) / 2


def wall_x(y, z=None):
    """x of the scoop's inner surface (negative: the back) at width position y and height z."""
    z = 0.09 if z is None else z
    skin = surf_x(y, z)
    if y > LIP_Y:                                          # roll up to 3 mm under the skin at the straight edge
        t = clamp((y - LIP_Y) / (REAR_Y - LIP_Y))
        d = abs(PANEL_X) + (surf_x(REAR_Y, 0.1) - 0.0048 - abs(PANEL_X)) * math.sin(t * math.pi / 2)
    else:
        sv = PANEL_Y - y
        lean = LEAN * (z - 0.09) * smoothstep(sv / (TURN_L / 2))
        d = abs(PANEL_X) - turn_drop(sv) - lean
        d = skin - smax(skin - d, MIN_D, 0.0008)          # one depth all along: a ramp here grew a fin on the far wall           # tight blend: the port panel itself stays put
    # the bottom of the D is a cup, not a shelf: within CUP_R of the outline's bottom the floor rolls up
    e = z - bottom_z(y)
    if e < CUP_R:
        arc = lambda u: math.sqrt(max(CUP_R * CUP_R - (CUP_R - min(u, CUP_R)) ** 2, 0.0))
        under = CUP_LIP + (arc(max(e, 0.0) + CUP_E0) - arc(CUP_E0)) * 1.15
        d = skin - smin(skin - d, under, 0.0012)
    return -d


def scoop_cutter():
    """the opening's prism, intersected with everything behind the floor surface wall_x(y, z)."""
    ys = [p[0] for p in SCOOP]; zs_ = [p[1] for p in SCOOP]
    y0, y1, z0, z1 = min(ys) - 0.002, max(ys) + 0.002, min(zs_) - 0.002, max(zs_) + 0.002
    ny, nz = 160, 110
    # rows bunch up toward the bottom, where the cup turns on an 8.5 mm radius (about 0.4 mm rows there)
    zrow = [z0 + (z1 - z0) * (0.25 * (j / nz) + 0.75 * (j / nz) ** 1.8) for j in range(nz + 1)]
    bm = bmesh.new()
    grid = [[bm.verts.new((wall_x(y0 + (y1 - y0) * i / ny, zrow[j]), y0 + (y1 - y0) * i / ny, zrow[j]))
             for j in range(nz + 1)] for i in range(ny + 1)]
    outer = [[bm.verts.new((-0.09, v.co.y, v.co.z)) for v in col] for col in grid]
    for g in (grid, outer):
        for i in range(ny):
            for j in range(nz):
                bm.faces.new([g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]])
    rim = [(i, 0) for i in range(ny)] + [(ny, j) for j in range(nz)] + [(i, nz) for i in range(ny, 0, -1)] + [(0, j) for j in range(nz, 0, -1)]
    for (i, j), (k, l) in zip(rim, rim[1:] + rim[:1]):
        bm.faces.new([grid[i][j], grid[k][l], outer[k][l], outer[i][j]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mouth_prism(), bm


MOUTH_R = 0.0026                            # the lip rolls over on this radius (the photos: about 2.5 mm)


def grow(pts, d):
    """offset a closed (y, z) outline outward by d along each point's bisector."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    sgn = 1.0 if area > 0 else -1.0                      # counter-clockwise: the left normal points in
    out = []
    N = len(pts)
    for i in range(N):
        a, p, b = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % N])
        n1 = Vector((-(p - a).y, (p - a).x)).normalized(); n2 = Vector((-(b - p).y, (b - p).x)).normalized()
        m = (n1 + n2).normalized()
        s = max(m.dot(n1), 0.4)
        q = p - m * sgn * (d / s)
        out.append((q.x, q.y))
    return out


def lip_x(y, z):
    """the skin the lip rolls over, with the band's 0.6 mm step at the parting line eased out over 4 mm above it,
    so the round does not jog where it crosses the groove"""
    x = surf_x(y, z)
    if z >= ZS:
        x += 0.0006 * (1 - smoothstep((z - ZS) / 0.004))
    return x


def mouth_prism(n=9):
    """the opening's cutter with the lip's round built in, like a router bit: straight walls up to MOUTH_R under
    the skin, then a quarter round flaring out by MOUTH_R as it reaches the skin, then straight on out. Cutting the
    round instead of bevelling the boolean's seam afterwards keeps the lip clean where the walls meet the skin at a
    shallow angle (the bottom of the cup)."""
    rings = [[(-0.004, y, z) for y, z in SCOOP]]
    for k in range(n + 1):
        th = (math.pi / 2) * k / n
        o, dep = MOUTH_R * (1 - math.cos(th)), MOUTH_R * (1 - math.sin(th))
        rings.append([(-(lip_x(y, z) - dep), y, z) for y, z in grow(SCOOP, o)])
    far = grow(SCOOP, MOUTH_R + 0.0006)
    rings.append([(-(surf_x(y, z) + 0.0008), y, z) for y, z in far])
    rings.append([(-0.09, y, z) for y, z in far])
    return loft(rings, True, True, smooth=True)


SCOOP_PRISM, SCOOP_FLOOR = scoop_cutter()

JW, JH, NOTCH = 0.0112, 0.0096, 0.0042      # RJ45 opening (along Y, along Z), latch slot width
JACKS = [(0.1155, "lan", "3"), (0.0985, "lan", "2"), (0.0815, "lan", "1"), (0.0590, "wan", None)]
PWR_Z, BTN_Z, PIN_Z, LOCK_Z = 0.0370, 0.1335, 0.1480, 0.1565


def opening():
    w, h = JW, JH
    return [(-w / 2, h / 2), (-w / 2, -h / 2), (-NOTCH / 2, -h / 2), (-NOTCH / 2, -h / 2 - 0.0018),
            (NOTCH / 2, -h / 2 - 0.0018), (NOTCH / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2)]


def panel_face(outer, hole, x, mat):
    """a flat frame facing -X between two (y, z) loops."""
    bm = bmesh.new()
    ro = [bm.verts.new((x, y, z)) for y, z in outer]
    hi = [bm.verts.new((x, y, z)) for y, z in hole]
    edges = [bm.edges.new((ro[i], ro[(i + 1) % len(ro)])) for i in range(len(ro))]
    edges += [bm.edges.new((hi[i], hi[(i + 1) % len(hi)])) for i in range(len(hi))]
    bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges)
    for f in bm.faces:
        f.smooth = False
        if f.normal.x > 0: f.normal_flip()
    add(mat, bm)


def flat(pts, x, mat, t=0.00012):
    add(mat, side_prism(pts, x - t, x))


PROUD = 0.0008
for zc, mat, _ in JACKS:
    hole = [(PY + y, zc + z) for y, z in opening()]
    cutters.append((side_prism(hole, PANEL_X + 0.007, -0.09), mat))
    flat([(PY + y, zc + JH * 0.2 - 0.0004 + z) for y, z in rr(JW * 0.86, JH * 0.6, 0.0003, 2)], PANEL_X + 0.0069, "vent")
    flat([(PY + y, zc - JH / 2 - 0.0009 + z) for y, z in rr(NOTCH * 0.9, 0.0016, 0.0002, 2)], PANEL_X + 0.0069, "vent")
    outer = [(PY + y, zc + z - 0.0009) for y, z in rr(JW + 0.0016, JH + 0.0034, 0.0006, 3)]
    panel_face(outer, hole, PANEL_X - PROUD, mat)
    add(mat, side_prism(outer, PANEL_X - PROUD, PANEL_X + 0.0003, closed=False))
    add(mat, side_prism(hole, PANEL_X - PROUD, PANEL_X + 0.0058, closed=False))
    for k in range(8):
        y = PY - 0.0035 + k * 0.001
        add("gold", side_prism([(y - 0.00025, zc + JH / 2 - 0.0035), (y + 0.00025, zc + JH / 2 - 0.0035),
                                (y + 0.00025, zc + JH / 2 - 0.0004), (y - 0.00025, zc + JH / 2 - 0.0004)],
                               PANEL_X + 0.0035, PANEL_X + 0.0042))

pc = [(PY + y, PWR_Z + z) for y, z in circle(0.0042, 28)]
pr = [(PY + y, PWR_Z + z) for y, z in circle(0.0056, 28)]
cutters.append((side_prism(pc, PANEL_X + 0.008, -0.09), "vent"))
panel_face(pr, pc, PANEL_X - 0.0006, "rim")
add("rim", side_prism(pr, PANEL_X - 0.0006, PANEL_X + 0.0003, closed=False))
add("rim", side_prism(pc, PANEL_X - 0.0006, PANEL_X + 0.0003, closed=False))
add("nickel", side_prism([(PY + y, PWR_Z + z) for y, z in circle(0.0010, 12)], PANEL_X + 0.0025, PANEL_X + 0.008))

well = [(PY + y, BTN_Z + z) for y, z in circle(0.0050, 32)]
cutters.append((side_prism(well, PANEL_X + 0.0022, -0.09), "vent"))
add("rim", side_prism([(PY + y, BTN_Z + z) for y, z in circle(0.0041, 32)], PANEL_X - 0.0012, PANEL_X + 0.0022))


def arc_strip(cy, cz, r0, r1, a0, a1, x, mat, n=14):
    pts = [(cy + r1 * math.cos(a), cz + r1 * math.sin(a)) for a in (a0 + (a1 - a0) * k / n for k in range(n + 1))]
    pts += [(cy + r0 * math.cos(a), cz + r0 * math.sin(a)) for a in (a1 + (a0 - a1) * k / n for k in range(n + 1))]
    flat(pts, x, mat)


for a0 in (math.radians(20), math.radians(200)):
    arc_strip(PY, BTN_Z, 0.0016, 0.0022, a0, a0 + math.radians(130), PANEL_X - 0.0012, "legend")
    tip = a0 + math.radians(130)
    ty, tz = PY + 0.0019 * math.cos(tip), BTN_Z + 0.0019 * math.sin(tip)
    dy, dz = -math.sin(tip), math.cos(tip)
    ny, nz = math.cos(tip), math.sin(tip)
    flat([(ty + ny * 0.0011, tz + nz * 0.0011), (ty - ny * 0.0011, tz - nz * 0.0011), (ty + dy * 0.0012, tz + dz * 0.0012)],
         PANEL_X - 0.0012, "legend")

pin = [(PY + y, PIN_Z + z) for y, z in circle(0.0007, 12)]
cutters.append((side_prism(pin, PANEL_X + 0.003, -0.09), "vent"))
panel_face([(PY + y, PIN_Z + z) for y, z in circle(0.0016, 16)], pin, PANEL_X - 0.00005, "rim")
flat([(PY + y, LOCK_Z - 0.0006 + z) for y, z in rr(0.0026, 0.0019, 0.0002, 2)], PANEL_X, "legend")
arc_strip(PY, LOCK_Z + 0.0003, 0.0006, 0.00095, 0.0, math.pi, PANEL_X, "legend")


# ── text ──
FONT = None


def text_mesh(s, size, align="LEFT"):
    """flat text in the XY plane, reading +X, baseline at y 0, as a bmesh."""
    global FONT
    if FONT is None:
        FONT = bpy.data.fonts.load("C:/Windows/Fonts/segoeuib.ttf", check_existing=True)
    cu = bpy.data.curves.new("t", "FONT"); cu.body = s
    cu.font = FONT
    cu.align_x = align; cu.size = 1.0; cu.resolution_u = 3
    ob = bpy.data.objects.new("t", cu); bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
    me.transform(Matrix.Scale(size, 4))
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    for f in bm.faces: f.smooth = False
    return bm


def place(bm, origin, R, U_, N):
    for v in bm.verts:
        u_, w_ = v.co.x, v.co.y
        v.co = Vector(origin) + Vector(R) * u_ + Vector(U_) * w_
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.dot(Vector(N)) < 0: f.normal_flip()
    return bm


def on_back(bm, lift=0.00012):
    """press flat text or rules onto the curved back."""
    for v in bm.verts:
        v.co.x = -(surf_x(v.co.y, v.co.z) + lift)
    return bm


def on_front(bm, lift=0.00012):
    for v in bm.verts:
        v.co.x = surf_x(v.co.y, v.co.z) + lift
    return bm


# port numbers beside the LAN jacks, each with a short rule under it
for zc, mat, num in JACKS:
    if num:
        add("legend", place(text_mesh(num, 0.0026, "CENTER"), (PANEL_X - 0.0001, PY - JW / 2 - 0.0026, zc + 0.0022),
                            (0, -1, 0), (0, 0, 1), (-1, 0, 0)))
        flat([(PY - JW / 2 - 0.0042, zc - 0.0016), (PY - JW / 2 - 0.0012, zc - 0.0016),
              (PY - JW / 2 - 0.0012, zc - 0.0011), (PY - JW / 2 - 0.0042, zc - 0.0011)], PANEL_X, "legend")

# legends round the corner beside the straight edge: a coloured rule, the word beside it reading downward
RULE_Y = REAR_Y + 0.0046
WORD_Y = RULE_Y + 0.0036
LEGENDS = [("Reset", "legend", BTN_Z + 0.0060, BTN_Z - 0.0060),
           ("Ethernet", "rule_blue", JACKS[0][0] + 0.0070, JACKS[2][0] - 0.0070),
           ("Internet", "rule_yellow", JACKS[3][0] + 0.0065, JACKS[3][0] - 0.0065),
           ("Power", "rule_red", PWR_Z + 0.0065, PWR_Z - 0.0065)]
for word, rule, zt, zb in LEGENDS:
    bm = bmesh.new()
    n = max(4, int((zt - zb) / 0.003))
    a = [bm.verts.new((0, RULE_Y - 0.00028, zt - (zt - zb) * k / n)) for k in range(n + 1)]
    b = [bm.verts.new((0, RULE_Y + 0.00028, zt - (zt - zb) * k / n)) for k in range(n + 1)]
    for k in range(n):
        bm.faces.new([a[k], a[k + 1], b[k + 1], b[k]])
    for f in bm.faces: f.smooth = False
    add(rule, on_back(bm))
    add("legend", on_back(place(text_mesh(word, 0.0034), (0, WORD_Y, zt), (0, 0, -1), (0, -1, 0), (-1, 0, 0))))

# turn everything the scoop section made into place, and go back to the front's surface
for key in MATS:
    for b in parts[key]:
        if id(b) not in _before:
            bmesh.ops.rotate(b, verts=b.verts, cent=(0, 0, 0), matrix=SCOOP_TURN)
for b, _m in cutters[_marks[1]:]:
    bmesh.ops.rotate(b, verts=b.verts, cent=(0, 0, 0), matrix=SCOOP_TURN)
for b in (SCOOP_PRISM, SCOOP_FLOOR):
    bmesh.ops.rotate(b, verts=b.verts, cent=(0, 0, 0), matrix=SCOOP_TURN)
_surf_scoop, surf_x = surf_x, _surf_front

# ── front: the lit Spectrum tab on the parting line, set toward the low end ──
# A frosted lens (Spectrum's drawing and product render): a trapezoid standing on the parting line, its top
# corners well rounded, its face following the shell and rolled over at the edge, seated in a shallow
# pocket so a thin dark gap rings it. "Spectrum" and the arrow are printed on the lens face.
BY = -0.020
BWB, BWT, BHT = 0.037, 0.031, 0.0078        # bottom width, top width, height
B0 = ZS + 0.0001                            # the lens stands on the band's ledge at the parting line


def lens_x(y, z):
    """the upper shell's skin, even below the parting line: the lens and its pocket follow one surface"""
    return surf_x(y, max(z, ZS + 0.0005))


def fillet_poly(corners, radii, n=8):
    """a convex polygon (y, z), counter-clockwise, with each corner rounded by its own radius."""
    out = []
    N = len(corners)
    for i in range(N):
        p, a, b = Vector(corners[i]), Vector(corners[i - 1]), Vector(corners[(i + 1) % N])
        r = radii[i]
        u, w = (a - p).normalized(), (b - p).normalized()
        half_ = math.acos(max(-1.0, min(1.0, u.dot(w)))) / 2
        if r <= 0:
            out.append((p.x, p.y)); continue
        d = r / math.tan(half_)
        p0, p1 = p + u * d, p + w * d
        c = p + (u + w).normalized() * (r / math.sin(half_))
        a0 = math.atan2(p0.y - c.y, p0.x - c.x); a1 = math.atan2(p1.y - c.y, p1.x - c.x)
        da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        for k in range(n + 1):
            t = a0 + da * k / n
            out.append((c.x + r * math.cos(t), c.y + r * math.sin(t)))
    return out


def offset_poly(pts, d):
    """move every point of a closed counter-clockwise outline d inward along its bisector."""
    out = []
    N = len(pts)
    for i in range(N):
        a, p, b = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % N])
        n1 = Vector((-(p - a).y, (p - a).x)).normalized(); n2 = Vector((-(b - p).y, (b - p).x)).normalized()
        m = (n1 + n2).normalized()
        s = max(m.dot(n1), 0.35)
        q = p + m * (d / s)
        out.append((q.x, q.y))
    return out


TAB = fillet_poly([(BY - BWB / 2, B0), (BY + BWB / 2, B0), (BY + BWT / 2, B0 + BHT), (BY - BWT / 2, B0 + BHT)],
                  [0.0009, 0.0009, 0.0019, 0.0019], 10)
PROUD_T, ROLL = 0.0011, 0.0008               # the lens stands 1.1 mm proud, its edge rolled over 0.8 mm
rings = [[(lens_x(y, z) - 0.0025, y, z) for y, z in offset_poly(TAB, 0.0004)]]     # the walls taper in going back
for k in range(7):
    th = (math.pi / 2) * k / 6
    o = offset_poly(TAB, ROLL * (1 - math.cos(th)))
    rings.append([(lens_x(y, z) + PROUD_T - ROLL + ROLL * math.sin(th), y, z) for y, z in o])
guide = loft(rings, True, False, smooth=True)         # walls and rolled edge: the light guide, lit hardest at the rim
add("badge", guide)
cap = bmesh.new(); cap.faces.new([cap.verts.new(p) for p in rings[-1]])
bmesh.ops.recalc_face_normals(cap, faces=cap.faces)
for f in cap.faces:
    f.smooth = False
    if f.normal.x < 0: f.normal_flip()
add("lens", cap)                                       # the face inside the rim: frosted, glowing softer
# the lens face is printed with the word, so the bit of guide wall that shows in the gap is all that reads as LED
# the pocket it sits in: 0.35 mm of dark gap all round, 1.5 mm deep
pocket = [(y, max(z, ZS + 0.0002)) for y, z in offset_poly(TAB, -0.00035)]   # kept out of the band below the groove
cutters.append((loft([[(lens_x(y, z) - 0.0015, y, z) for y, z in pocket], [(0.09, y, z) for y, z in pocket]],
                     True, True, smooth=False), "inset"))
FACE = PROUD_T + 0.00006                    # printed just over the lens face
VIS_C = (ZS + B0 + BHT) / 2                 # middle of the part that shows above the groove
# the word and its arrow are centred on the lens together, the arrow a letter-space after the "m"
AW, AGAP = 0.0015, 0.0007
word = text_mesh("Spectrum", 0.0047, "LEFT")
wx0, wx1 = min(v.co.x for v in word.verts), max(v.co.x for v in word.verts)
gx = BY - (wx1 - wx0 + AGAP + AW) / 2 - wx0                # where the text's origin goes
bm = place(word, (0, gx, VIS_C - 0.0017), (0, 1, 0), (0, 0, 1), (1, 0, 0))
for v in bm.verts:
    v.co.x = surf_x(v.co.y, v.co.z) + FACE
add("lettering", bm)
# the arrow right after the word, as in the logo
ax, az = gx + wx1 + AGAP, VIS_C - 0.00005
flat_tri = [(ax, az + 0.00125), (ax, az - 0.00125), (ax + AW, az)]
bm = bmesh.new()
lo = [bm.verts.new((surf_x(y, z) + FACE - 0.0001, y, z)) for y, z in flat_tri]
hi = [bm.verts.new((surf_x(y, z) + FACE, y, z)) for y, z in flat_tri]
bm.faces.new(lo); bm.faces.new(hi[::-1])
for i in range(3):
    j = (i + 1) % 3
    bm.faces.new([lo[i], lo[j], hi[j], hi[i]])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces: f.smooth = False
add("lettering", bm)


# ── cut the scoop, the slot, the sockets and the button well out of the shell ──
def to_ob(bm, name, mats):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    return link(bpy.data.objects.new(name, me))


def material(key):
    name, col, rough, metal = MATS[key]
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*col, 1); p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if key == "lettering":                 # lit from behind with the lens: reads brighter than the blue round it
        p.inputs["Emission Color"].default_value = (0.62, 0.78, 1.0, 1); p.inputs["Emission Strength"].default_value = 3.0
    if key == "lens":                      # frosted: a saturated glow of its own, softer than the guide's edges
        p.inputs["Emission Color"].default_value = (0.02, 0.12, 1.0, 1); p.inputs["Emission Strength"].default_value = 1.6
    made.append(m)
    return m


MAT = {k: material(k) for k in MATS}
body_ob = to_ob(BODY, "wifi6 body", [MAT["body"], MAT["vent"]])
scoop_ob = to_ob(SCOOP_PRISM, "scoop", [MAT["inset"]])
floor_ob = to_ob(SCOOP_FLOOR, "scoop floor", [MAT["inset"]])
mod = scoop_ob.modifiers.new("floor", "BOOLEAN"); mod.operation = "INTERSECT"; mod.object = floor_ob; mod.solver = "EXACT"
mod = body_ob.modifiers.new("scoop", "BOOLEAN"); mod.operation = "DIFFERENCE"; mod.object = scoop_ob
mod.solver = "EXACT"; mod.material_mode = "TRANSFER"
for ob in (scoop_ob, floor_ob): ob.hide_set(True); ob.hide_render = True
for bm, mat in cutters:
    cob = to_ob(bm, "cut", [MAT[mat]])
    mod = body_ob.modifiers.new("cut", "BOOLEAN"); mod.operation = "DIFFERENCE"; mod.object = cob
    mod.solver = "EXACT"; mod.material_mode = "TRANSFER"
dg = bpy.context.evaluated_depsgraph_get()
me = bpy.data.meshes.new_from_object(body_ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
names = [m.name for m in me.materials]
whole = bmesh.new(); whole.from_mesh(me)
# the lip's round was cut by the mouth_prism (see there): the faces it left within MOUTH_R of the skin are the
# shell rolling over, so they take the shell's textured graphite, not the glossy inset black, and shade smooth
bi, si = names.index(MAT["body"].name), names.index(MAT["inset"].name)
for f in whole.faces:
    if f.material_index != si:
        continue
    # back into the scoop's own frame, where the round was cut; every corner has to be on the round, so a sliver
    # straddling the round's end stays black instead of flecking the wall grey
    ps = [SCOOP_TURN.transposed() @ v.co for v in f.verts]
    if all(p.x < 0.0 and _surf_scoop(p.y, p.z) - abs(p.x) < MOUTH_R - 0.0001 for p in ps):   # the scoop, not the badge pocket
        f.material_index = bi; f.smooth = True
whole.to_mesh(me)
me.set_sharp_from_angle(angle=math.radians(32))
whole.free(); whole = bmesh.new(); whole.from_mesh(me)
bpy.data.meshes.remove(me)
key_of = {MAT[k].name: k for k in MAT}
for idx, nm in enumerate(names):
    sub = whole.copy()
    bmesh.ops.delete(sub, geom=[f for f in sub.faces if f.material_index != idx], context="FACES")
    if sub.faces:
        for f in sub.faces: f.material_index = 0
        add(key_of[nm], sub)
whole.free()

# ── turn the front from +X to -Y, and export ──
TURN = Matrix.Rotation(-math.pi / 2, 3, "Z")
objs = []
for key, bms in parts.items():
    if not bms:
        continue
    bm = bmesh.new()
    for b in bms:
        tmp = bpy.data.meshes.new("tmp"); b.to_mesh(tmp); b.free(); bm.from_mesh(tmp); bpy.data.meshes.remove(tmp)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=TURN)
    objs.append(to_ob(bm, "wifi6 " + key, [MAT[key]]))
    objs[-1].name = MATS[key][0]
for ob in bpy.context.scene.objects: ob.select_set(False)
for ob in objs: ob.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                          export_normals=True, export_texcoords=False, export_materials="EXPORT", export_cameras=False,
                          export_lights=False)


def clean_names(path):
    """strip Blender's .NNN duplicate suffixes (a live session already holds materials of these names)."""
    import json, re, struct
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    js = json.loads(b[20:20 + n])
    for key in ("materials", "meshes", "nodes"):
        for it in js.get(key, []):
            if "name" in it: it["name"] = re.sub(r"\.\d{3}$", "", it["name"])
    j = json.dumps(js, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    j += b" " * (-len(j) % 4)
    rest = b[20 + n:]
    open(path, "wb").write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(j) + len(rest)) + struct.pack("<I", len(j)) + b"JSON" + j + rest)


clean_names(OUT)
if globals().get("KEEP"):
    col = bpy.data.collections.get("wifi6 build") or bpy.data.collections.new("wifi6 build")
    if col.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(col)
    for ob in list(col.objects):
        col.objects.unlink(ob)
    for ob in objs:
        bpy.context.scene.collection.objects.unlink(ob); col.objects.link(ob)
    made[:] = [d for d in made if d not in objs and not (isinstance(d, bpy.types.Material) and d.users)]
for d in made:
    if isinstance(d, bpy.types.Object):
        me = d.data; bpy.data.objects.remove(d)
        if me and me.users == 0: bpy.data.meshes.remove(me)
for d in made:
    if isinstance(d, bpy.types.Material) and d.users == 0:
        bpy.data.materials.remove(d)
print("wrote", OUT)
