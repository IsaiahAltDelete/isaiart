# Builds the Spectrum Advanced WiFi 6 router (SAX1V1K Askey / SAX1V1R Sercomm / SAX1V1S Sagemcom) for /equipment.
#
#   F:/Blender/blender.exe -b --factory-startup -P equipment/tools/build_wifi6.py -- <out.glb>
#
# or from a live Blender session (the MCP): exec the file with OUT set in its globals; it builds into a
# scratch collection, exports, and removes what it made.
#
# Compress before it goes in equipment/models/wifi6.glb (after the stickers are applied, see
# labels/apply_labels.py):
#   npx -y @gltf-transform/cli@4.1.1 optimize in.glb out.glb --compress meshopt --texture-compress false --palette false
#
# Shape from owner and resale photos (eBay SAX1V1K listings, the Askey SAX1V1K user guide figures 2-3,
# Spectrum's self-install drawing): a dark oval tower whose top is cut on a slant (high at the back) and
# filled with a slatted grille, split by a parting line about a third of the way up. The ports are not on
# the back: they sit in a wide D-shaped scoop cut into the right side and running into the front corner,
# in a column down its straight rear edge (padlock and pinhole, the round WPS/Reset button, three cyan LAN
# jacks, the yellow Internet jack, the round power jack). The black sticker sits on the wall in front of
# the ports, which turns back into a deep pocket toward the front corner, and the legends (Reset,
# Ethernet, Internet, Power, each with a coloured rule) are printed down the outside behind the scoop. "Spectrum" is a small lit badge on the parting
# line at the front; the blue status light is a thin line just above the base that runs across the front
# and round both front corners.
# Blender: up is +Z, the front faces -Y (glTF +Z after export, like the other models).

import bpy, bmesh, math, os, sys
from mathutils import Matrix, Vector

if "OUT" not in globals():
    ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    OUT = ARGV[0] if ARGV else os.path.join(os.path.dirname(os.path.abspath(__file__)), "wifi6.glb")

H = 0.256                 # height at the back of the slanted top
DROP = 0.024              # the top falls this much toward the front
W0, D0 = 0.114, 0.088     # width and depth below the parting line
WT, DT = 0.094, 0.076     # at the top
ZS = 0.087                # parting line
RB = 0.010                # rounding of the bottom edge
NSE = 2.5                 # superellipse exponent of the cross-section

MATS = {
    "body": ("Graphite • fine textured ABS", (0.012, 0.012, 0.013), 0.48, 0.0),
    "rim": ("Graphite • molded rims", (0.020, 0.020, 0.022), 0.36, 0.0),
    "vent": ("Socket & vent darkness", (0.0, 0.0, 0.0), 0.65, 0.0),
    "inset": ("Piano black • inset surrounds", (0.004, 0.004, 0.005), 0.12, 0.0),
    "badge": ("Spectrum • badge glass", (0.006, 0.006, 0.008), 0.15, 0.0),
    "lettering": ("Spectrum • lit lettering", (0.55, 0.72, 1.0), 0.4, 0.0),
    "light": ("Blue • status light", (0.0, 0.05, 0.8), 0.23, 0.0),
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
parts = {}
made = []          # every datablock this run creates, removed again at the end in a live session


def add(key, bm):
    parts.setdefault(key, []).append(bm)


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    made.append(ob)
    return ob


# ── the body's cross-section ──
# side profile (owner photos r1, r6): the back is a straight upright; all the shape is in the front, which
# bows out to its fullest a third of the way up, tucks in a little toward the base and draws in to the top
REAR = D0 / 2
ZM = 0.110                 # height of the fullest front
FM, FB, FT = 0.0455, 0.0435, 0.041   # front reach at the fullest point, at the base, at the top


def front(z):
    if z <= ZM:
        return FM - (FM - FB) * ((ZM - z) / ZM) ** 2
    return FM - (FM - FT) * (min((z - ZM) / (H - ZM), 1.2)) ** 1.7


def rear(z):
    """the back: upright, with a faint 1.5 mm bow at the waist."""
    return REAR + 0.0008 * math.sin(math.pi * min(max(z / H, 0.0), 1.0)) ** 2


def yoff(z):
    """the cross-section's centre moves toward the back where the front draws in."""
    return (rear(z) - front(z)) / 2


def half(z):
    """half width and half depth of the shell at height z (the section is centred on y = yoff(z))."""
    d = rear(z) + front(z)
    if z <= ZS:
        w = W0
    else:
        t = min((z - ZS) / (H - ZS), 1.2) ** 1.3
        w = W0 + (WT - W0) * t
        w, d = w - 0.0006, d - 0.0006       # the upper shell sits a hair inside the lower one
    if z < RB:
        s = RB - math.sqrt(max(RB * RB - (RB - z) ** 2, 0.0))
        w, d = w - 2 * s, d - 2 * s
    return w / 2, d / 2


def se(a, b, t):
    c, s = math.cos(t), math.sin(t)
    return (a * math.copysign(abs(c) ** (2 / NSE), c), b * math.copysign(abs(s) ** (2 / NSE), s))


def ring(z, n=144, inset=0.0):
    a, b = half(z)
    c = yoff(z)
    return [(x, y + c, z) for x, y in (se(a - inset, b - inset, 2 * math.pi * k / n) for k in range(n))]


def surf_x(y, z):
    """|x| of the shell surface at depth y and height z."""
    a, b = half(z)
    q = min(abs(y - yoff(z)) / b, 1.0)
    return a * (1 - q ** NSE) ** (1 / NSE)


def surf_y(x, z):
    """how far forward (-y) the front surface reaches at x, z."""
    a, b = half(z)
    q = min(abs(x) / a, 1.0)
    return b * (1 - q ** NSE) ** (1 / NSE) - yoff(z)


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


# ── shell: lofted oval tower with a groove at the parting line, its top slanted and rolled over ──
zs = [0.0004, 0.001, 0.002, 0.003, 0.0045, 0.006, 0.0075, 0.009, RB]
z = RB
while z < ZS - 0.004:
    z += 0.006; zs.append(min(z, ZS - 0.0012))
rings = [ring(z) for z in sorted(set(zs))]
rings += [ring(ZS - 0.0004, inset=0.0005), ring(ZS + 0.0004, inset=0.0005), ring(ZS + 0.0012)]
PN = Vector((0.0, -DROP / D0, 1.0)).normalized()        # the top plane, high at the back
PC = Vector((0.0, 0.0, H - DROP / 2))


def top_z(y):
    return H - DROP / 2 + DROP / D0 * y


def roll_r(y):
    """the top rolls over: a big 25 mm dome at the back (owner photos r1, r6), about 10 mm round the sides and
    front so the grille stays wide seen from the front (r5)."""
    t = min(max((y / (D0 / 2) + 1) / 2, 0.0), 1.0)
    return 0.009 + 0.016 * t ** 3


def rolled_ring(z, n=144):
    """a ring at height z, clamped to the slanted top and drawn in round the rolled edge."""
    pts = []
    for k in range(n):
        t = 2 * math.pi * k / n
        ze = z
        for _ in range(6):                     # settle the point onto the slanted plane: the section changes with height
            a, b = half(ze)
            x, y = se(a, b, t)
            zp = top_z(y + yoff(ze))
            ze = min(z, zp)
        a, b = half(ze)
        x, y = se(a, b, t)
        c = yoff(ze)
        r = roll_r(y + c)
        d = ze - (zp - r)
        if d > 0:
            nx, ny = x / a ** 2, y / b ** 2
            L = math.hypot(nx, ny)
            kk = r - math.sqrt(max(r * r - d * d, 0.0))
            y0 = y
            x, y = x - nx / L * kk, y - ny / L * kk
            ze += top_z(y + c) - top_z(y0 + c)     # drawn in along the slope: stay the same height under the plane
        pts.append((x, y + c, ze))
    return pts


z = ZS + 0.0012
while z < H - DROP - 0.032:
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
# a narrow flat rim inside the roll, then the grille floor 3 mm down
rim = bmesh.ops.inset_region(BODY, faces=[top], thickness=0.0018, depth=0.0)
wall = bmesh.ops.inset_region(BODY, faces=[top], thickness=0.0001, depth=-0.003)
for f in wall["faces"]: f.smooth = False
top.material_index = 1                    # becomes the vent material below
bmesh.ops.recalc_face_normals(BODY, faces=BODY.faces)
# grille slats: across the width, spaced up the slope
U = Vector((1, 0, 0)); V = PN.cross(U).normalized()
floor = [Vector(v.co) for v in top.verts]
c0 = sum(floor, Vector()) / len(floor)
poly = [((p - c0).dot(U), (p - c0).dot(V)) for p in floor]
vmin, vmax = min(p[1] for p in poly), max(p[1] for p in poly)
v = vmin + 0.0022
while v < vmax - 0.0015:
    xs = []
    for i in range(len(poly)):
        (u1, v1), (u2, v2) = poly[i - 1], poly[i]
        if (v1 - v) * (v2 - v) < 0:
            xs.append(u1 + (v - v1) / (v2 - v1) * (u2 - u1))
    if len(xs) >= 2:
        u0, u1 = min(xs) + 0.0004, max(xs) - 0.0004
        q = [c0 + U * uu + V * vv for uu, vv in ((u0, v - 0.0006), (u1, v - 0.0006), (u1, v + 0.0006), (u0, v + 0.0006))]
        add("rim", loft([[p + PN * 0.0001 for p in q], [p + PN * 0.0024 for p in q]], True, True, smooth=False))
    v += 0.0028

# the underside: a rubber plate just inside the rounded bottom edge
add("feet", loft([[(x * 0.86, y * 0.86, 0.0001) for x, y, _ in ring(0.0004)], [(x * 0.86, y * 0.86, 0.0006) for x, y, _ in ring(0.0004)]], True, True, smooth=False))

# ── the port scoop: on the right side (seen from the front: -X), running into the front corner ──
# Owner photos (eBay SAX1V1K listings): a wide D-shaped opening with a near-straight rear edge and one
# broad curve over the top, down the front corner and round the bottom, ending just above the blue base
# light. The rear edge stays just in front of the side's widest line, so the outline seen from the front
# or the back is unbroken, as in the front photos. The legends run down the outside behind it; inside, the port column stands on a flat panel
# along the rear edge, and the wall in front of the ports turns back toward the front corner into a deep
# pocket. The sticker sits on that turning wall, which is why it looks foreshortened face-on.
REAR_Y = 0.030                              # the straight rear edge of the opening (about 15% of the depth in from the back: r1, r6)
FRONT_A = 0.067                             # how far the opening reaches toward the front corner
Z0, Z1 = 0.012, 0.166                       # bottom and top of the opening
RBOT = 0.008                                # rounding of the bottom-rear corner
ARCH_H = 0.030                              # the top arch leaves the rear edge this far below the top


def scoop_outline(n=96):
    """D-shaped opening in (y, z): a straight rear edge, then one arch over the top (a quarter ellipse out of
    the rear edge, peaking 40% of the way across, running on into the front sweep), down the front corner and
    back along the bottom to a rounded bottom-rear corner."""
    W = FRONT_A
    yc = REAR_Y - 0.4 * W                                  # where the arch peaks
    zc, b = (Z0 + Z1) / 2, (Z1 - Z0) / 2
    pts = []
    for k in range(n):                                     # front sweep: peak, front corner, bottom
        y, z = se(0.6 * W, b, math.pi / 2 + math.pi * k / (n - 1))
        pts.append((yc + y, zc + z))
    for k in range(1, 9):                                  # along the bottom into the bottom-rear corner
        t = -math.pi / 2 + (math.pi / 2) * k / 8
        pts.append((REAR_Y - RBOT + RBOT * math.cos(t), Z0 + RBOT + RBOT * math.sin(t)))
    for k in range(0, 17):                                 # up the rear edge and over into the arch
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
PANEL_X = -0.044                            # the port panel
PY = 0.018                                  # port column centre
LIP_Y = 0.0255                              # behind the panel the floor rolls up to the rear lip
PANEL_Y = 0.0062                           # in front of the panel the wall starts turning back
TURN_L = 0.022                              # ...over this depth, from 20 to 60 degrees
POCKET_Y = PANEL_Y - TURN_L                 # and beyond it a flat-floored pocket
TAN0, TAN1 = math.tan(math.radians(20)), math.tan(math.radians(68))
LEAN = math.tan(math.radians(7))           # the turning wall also leans back toward its top


def turn_drop(sv):
    """how far the turning wall has fallen back, sv metres in front of the panel."""
    sv = min(max(sv, 0.0), TURN_L)
    return TAN0 * sv + (TAN1 - TAN0) * sv * sv / (2 * TURN_L)


def wall_x(y, z=None):
    """x of the scoop's inner surface at depth y and height z (negative: the right side)."""
    if y > LIP_Y:                                          # roll up to 4 mm under the skin at the rear edge
        t = min((y - LIP_Y) / (REAR_Y - LIP_Y), 1.0)
        depth = abs(PANEL_X) + (surf_x(REAR_Y, 0.1) - 0.004 - abs(PANEL_X)) * math.sin(t * math.pi / 2)
        return -depth
    sv = PANEL_Y - y
    lean = LEAN * ((z if z is not None else 0.097) - 0.097) * min(max(sv / (TURN_L / 2), 0.0), 1.0)
    return -(abs(PANEL_X) - turn_drop(sv) - min(max(lean, -0.004), 0.008))


def clip(pts, keep):
    """clip a (y, z) polygon to keep(y) >= 0 (keep is linear in y)."""
    out = []
    for i in range(len(pts)):
        a, b = pts[i - 1], pts[i]
        da, db = keep(a[0]), keep(b[0])
        if (da >= 0) != (db >= 0):
            t = da / (da - db)
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
        if db >= 0:
            out.append(b)
    return out


def scoop_cutter():
    """the opening's prism, intersected with everything outside the floor surface wall_x(y, z)."""
    ys = [p[0] for p in SCOOP]; zs_ = [p[1] for p in SCOOP]
    y0, y1, z0, z1 = min(ys) - 0.002, max(ys) + 0.002, min(zs_) - 0.002, max(zs_) + 0.002
    ny, nz = 90, 40
    bm = bmesh.new()
    grid = [[bm.verts.new((wall_x(y0 + (y1 - y0) * i / ny, z0 + (z1 - z0) * j / nz), y0 + (y1 - y0) * i / ny,
                           z0 + (z1 - z0) * j / nz)) for j in range(nz + 1)] for i in range(ny + 1)]
    outer = [[bm.verts.new((-0.09, v.co.y, v.co.z)) for v in col] for col in grid]
    for g in (grid, outer):
        for i in range(ny):
            for j in range(nz):
                bm.faces.new([g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]])
    rim = [(i, 0) for i in range(ny)] + [(ny, j) for j in range(nz)] + [(i, nz) for i in range(ny, 0, -1)] + [(0, j) for j in range(nz, 0, -1)]
    for (i, j), (k, l) in zip(rim, rim[1:] + rim[:1]):
        bm.faces.new([grid[i][j], grid[k][l], outer[k][l], outer[i][j]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return side_prism(SCOOP, -0.012, -0.09), bm


SCOOP_PRISM, SCOOP_FLOOR = scoop_cutter()
cutters = []

JW, JH, NOTCH = 0.0118, 0.0100, 0.0044      # RJ45 opening (along Y, along Z), latch slot width
JACKS = [(0.1185, "lan", "3"), (0.1015, "lan", "2"), (0.0845, "lan", "1"), (0.0645, "wan", None)]
PWR_Z, BTN_Z, PIN_Z, LOCK_Z = 0.0465, 0.1325, 0.1470, 0.1555


def opening():
    """the jack opening in (y, z) about its centre, latch slot at the bottom."""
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
    """a thin printed mark on the panel."""
    add(mat, side_prism(pts, x - t, x))


# RJ45 jacks: the coloured insert itself stands 1.2 mm proud of the panel, a thin wall round its opening
PROUD = 0.0012
for zc, mat, _ in JACKS:
    hole = [(PY + y, zc + z) for y, z in opening()]
    cutters.append((side_prism(hole, PANEL_X + 0.007, -0.09), mat))
    # inside, the plug's contact slot is dark (the upper 60%), and so is the latch notch below it
    flat([(PY + y, zc + JH * 0.2 - 0.0004 + z) for y, z in rr(JW * 0.86, JH * 0.6, 0.0003, 2)], PANEL_X + 0.0069, "vent")
    flat([(PY + y, zc - JH / 2 - 0.0009 + z) for y, z in rr(NOTCH * 0.9, 0.0016, 0.0002, 2)], PANEL_X + 0.0069, "vent")
    outer = [(PY + y, zc + z - 0.0009) for y, z in rr(JW + 0.0016, JH + 0.0034, 0.0006, 3)]
    panel_face(outer, hole, PANEL_X - PROUD, mat)
    add(mat, side_prism(outer, PANEL_X - PROUD, PANEL_X + 0.0003, closed=False))     # the insert's sides
    add(mat, side_prism(hole, PANEL_X - PROUD, PANEL_X + 0.0058, closed=False))      # coloured all the way in
    for k in range(8):                                                              # contacts along the top
        y = PY - 0.0035 + k * 0.001
        add("gold", side_prism([(y - 0.00025, zc + JH / 2 - 0.0035), (y + 0.00025, zc + JH / 2 - 0.0035),
                                (y + 0.00025, zc + JH / 2 - 0.0004), (y - 0.00025, zc + JH / 2 - 0.0004)],
                               PANEL_X + 0.0035, PANEL_X + 0.0042))

# round power jack: a dark rim, a deep socket, a centre pin
pc = [(PY + y, PWR_Z + z) for y, z in circle(0.0042, 28)]
pr = [(PY + y, PWR_Z + z) for y, z in circle(0.0056, 28)]
cutters.append((side_prism(pc, PANEL_X + 0.008, -0.09), "vent"))
panel_face(pr, pc, PANEL_X - 0.0006, "rim")
add("rim", side_prism(pr, PANEL_X - 0.0006, PANEL_X + 0.0003, closed=False))
add("rim", side_prism(pc, PANEL_X - 0.0006, PANEL_X + 0.0003, closed=False))
add("nickel", side_prism([(PY + y, PWR_Z + z) for y, z in circle(0.0010, 12)], PANEL_X + 0.0025, PANEL_X + 0.008))

# WPS / reset button: a round cap in a well, with the circling-arrows mark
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
    dy, dz = -math.sin(tip), math.cos(tip)           # along the arc
    ny, nz = math.cos(tip), math.sin(tip)
    flat([(ty + ny * 0.0011, tz + nz * 0.0011), (ty - ny * 0.0011, tz - nz * 0.0011), (ty + dy * 0.0012, tz + dz * 0.0012)],
         PANEL_X - 0.0012, "legend")

# pinhole with a raised collar, the padlock mark above it
pin = [(PY + y, PIN_Z + z) for y, z in circle(0.0007, 12)]
cutters.append((side_prism(pin, PANEL_X + 0.003, -0.09), "vent"))
panel_face([(PY + y, PIN_Z + z) for y, z in circle(0.0016, 16)], pin, PANEL_X - 0.0003, "rim")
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


def place(bm, origin, R, U, N):
    for v in bm.verts:
        u, w = v.co.x, v.co.y
        v.co = Vector(origin) + Vector(R) * u + Vector(U) * w
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.dot(Vector(N)) < 0: f.normal_flip()
    return bm


def on_side(bm, lift=0.00012):
    """press flat text or rules onto the curved right side."""
    for v in bm.verts:
        v.co.x = -(surf_x(v.co.y, v.co.z) + lift)
    return bm


# port numbers beside the LAN jacks, toward the sticker, each with a short rule under it
for zc, mat, num in JACKS:
    if num:
        add("legend", place(text_mesh(num, 0.0026, "CENTER"), (PANEL_X - 0.0001, PY - JW / 2 - 0.0026, zc + 0.0022),
                            (0, -1, 0), (0, 0, 1), (-1, 0, 0)))
        flat([(PY - JW / 2 - 0.0042, zc - 0.0016), (PY - JW / 2 - 0.0012, zc - 0.0016),
              (PY - JW / 2 - 0.0012, zc - 0.0011), (PY - JW / 2 - 0.0042, zc - 0.0011)], PANEL_X, "legend")

# legends down the outside, behind the scoop: a coloured rule, the word beside it reading downward with
# its letter tops toward the scoop
RULE_Y = REAR_Y + 0.0046
WORD_Y = RULE_Y + 0.0036                    # the words' baseline
LEGENDS = [("Reset", "legend", BTN_Z + 0.0060, BTN_Z - 0.0060),
           ("Ethernet", "rule_blue", 0.1305 + 0.0070, 0.0965 - 0.0070),
           ("Internet", "rule_yellow", 0.0765 + 0.0065, 0.0765 - 0.0065),
           ("Power", "rule_red", PWR_Z + 0.0065, PWR_Z - 0.0065)]
for word, rule, zt, zb in LEGENDS:
    bm = bmesh.new()
    n = max(4, int((zt - zb) / 0.003))
    a = [bm.verts.new((0, RULE_Y - 0.00028, zt - (zt - zb) * k / n)) for k in range(n + 1)]
    b = [bm.verts.new((0, RULE_Y + 0.00028, zt - (zt - zb) * k / n)) for k in range(n + 1)]
    for k in range(n):
        bm.faces.new([a[k], a[k + 1], b[k + 1], b[k]])
    for f in bm.faces: f.smooth = False
    add(rule, on_side(bm))
    add("legend", on_side(place(text_mesh(word, 0.0034), (0, WORD_Y, zt), (0, 0, -1), (0, -1, 0), (-1, 0, 0))))

# ── front: the lit Spectrum badge on the parting line ──
BZ = ZS + 0.0016
yb = -surf_y(0, BZ)
BW, BH = 0.038, 0.0105
badge = [(x, BZ + z) for x, z in rr(BW, BH, 0.0026, 6)]
# the badge follows the front's curve and stands 1.2 mm proud, the parting line running into it
add("badge", loft([[(x, -surf_y(x, z) + 0.002, z) for x, z in badge], [(x, -surf_y(x, z) - 0.0012, z) for x, z in badge]],
                  False, True, smooth=False))
add("lettering", place(text_mesh("Spectrum", 0.0068, "CENTER"), (0, yb - 0.00132, BZ - 0.0022), (1, 0, 0), (0, 0, 1), (0, -1, 0)))
for v in parts["lettering"][-1].verts:                     # onto the curved face
    v.co.y = -surf_y(v.co.x, v.co.z) - 0.00132
# lit from inside: the glow spills out under the badge only
GW, GZ0, GZ1 = BW - 0.008, BZ - BH / 2 - 0.0015, BZ - BH / 2 - 0.0004
bm = bmesh.new()
cols = []
for k in range(41):                                        # a curved strip of quads, following the front
    x = -GW / 2 + GW * k / 40
    cols.append([bm.verts.new((x, -surf_y(x, z) + dy, z)) for z, dy in ((GZ0, 0.001), (GZ0, -0.0003), (GZ1, -0.0003), (GZ1, 0.001))])
for c0, c1 in zip(cols, cols[1:]):
    for i in range(3):
        bm.faces.new([c0[i], c1[i], c1[i + 1], c0[i + 1]])
for c in (cols[0], cols[-1]):
    bm.faces.new(c)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces: f.smooth = False
add("light", bm)
# the light spilling down the shell below it, in bands fading to the shell's own colour
SPILL = 12
for k in range(SPILL):
    t = (k + 0.5) / SPILL
    MATS["spill%d" % k] = ("Spectrum badge glow spill %d" % k,
                           tuple(0.012 + (c - 0.012) * (1 - t) ** 1.6 for c in (0.03, 0.10, 0.55)), 0.45, 0.0)
    gw = GW * (1 - 0.30 * t)                               # thin bands taper to soften the ends, a fade not a stair
    za, zb = GZ0 - 0.00035 * k, GZ0 - 0.00035 * (k + 1)
    bm = bmesh.new()
    cols = []
    for i in range(31):
        x = -gw / 2 + gw * i / 30
        cols.append([bm.verts.new((x, -surf_y(x, z) - 0.00012, z)) for z in (zb, za)])
    for c0, c1 in zip(cols, cols[1:]):
        bm.faces.new([c0[0], c1[0], c1[1], c0[1]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = False
        if f.normal.y > 0: f.normal_flip()
    add("spill%d" % k, bm)

# ── the blue status line above the base: across the front and round both corners ──
LZ0, LZ1 = 0.0068, 0.0094
pts = [p for p in ring(LZ0, n=288) if p[1] < -0.011]
pts.sort(key=lambda p: math.atan2(p[1], p[0]))
bm = bmesh.new()
rows = []
for zz, out in ((LZ0, -0.0008), (LZ0, 0.00022), (LZ1, 0.00022), (LZ1, -0.0008)):
    row = []
    for x, y, _ in pts:
        a, b = half(zz)
        nx, ny = x / a ** 2, (y - yoff(zz)) / b ** 2
        L = math.hypot(nx, ny)
        row.append(bm.verts.new((x + nx / L * out, y + ny / L * out, zz)))
    rows.append(row)
for ra, rb in zip(rows, rows[1:]):
    for j in range(len(pts) - 1):
        bm.faces.new([ra[j], ra[j + 1], rb[j + 1], rb[j]])
for j in (0, len(pts) - 1):
    bm.faces.new([rows[k][j] for k in range(4)])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces: f.smooth = False
add("light", bm)


# ── cut the scoop, the sockets and the button well out of the shell ──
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
me.set_sharp_from_angle(angle=math.radians(32))
whole = bmesh.new(); whole.from_mesh(me)
names = [m.name for m in me.materials]
bpy.data.meshes.remove(me)
# split the result by material into the parts
key_of = {MAT[k].name: k for k in MAT}
for idx, nm in enumerate(names):
    sub = whole.copy()
    bmesh.ops.delete(sub, geom=[f for f in sub.faces if f.material_index != idx], context="FACES")
    if sub.faces:
        for f in sub.faces: f.material_index = 0
        add(key_of[nm], sub)
whole.free()

# ── export ──
objs = []
for key, bms in parts.items():
    bm = bmesh.new()
    for b in bms:
        tmp = bpy.data.meshes.new("tmp"); b.to_mesh(tmp); b.free(); bm.from_mesh(tmp); bpy.data.meshes.remove(tmp)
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
    # leave the build in the open scene, in its own collection, for a look in the viewport
    col = bpy.data.collections.get("wifi6 build") or bpy.data.collections.new("wifi6 build")
    if col.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(col)
    for ob in list(col.objects):
        col.objects.unlink(ob)
    for ob in objs:
        bpy.context.scene.collection.objects.unlink(ob); col.objects.link(ob)
    made[:] = [d for d in made if d not in objs and not (isinstance(d, bpy.types.Material) and d.users)]
# leave a live session as it was
for d in made:
    if isinstance(d, bpy.types.Object):
        me = d.data; bpy.data.objects.remove(d)
        if me and me.users == 0: bpy.data.meshes.remove(me)
for d in made:
    if isinstance(d, bpy.types.Material) and d.users == 0:
        bpy.data.materials.remove(d)
print("wrote", OUT)
