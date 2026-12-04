# Builds the Spectrum WiFi 5 "Wave 2" router (RAC2V1K / RAC2V1S / RAC2V1A) for /equipment.
#
#   F:/Blender/blender.exe -b --factory-startup -P equipment/tools/build_wave2.py -- <out.glb>
#
# Compress before it goes in equipment/models/wifi5.glb:
#   npx -y @gltf-transform/cli@4.1.1 optimize in.glb out.glb --compress meshopt --texture-compress false --palette false
#
# Shape from product photos (Spectrum user guide cover, retail and eBay listings, FCC ID H8N-RAC2V1K):
# a rounded-square tower that flares wider toward the top, standing on a separate plinth band with a
# groove above it. The blue status light sits in that groove: it starts just right of centre on the front
# and wraps round the right-hand corner onto the side (Spectrum RAC2V1S user guide). "Spectrum"
# is moulded into the front of the plinth, and diamond vent holes run in a wave pattern on the sides,
# across the top, round the plinth and along the top of the back. Ports are in a column on the back.
# Blender: up is +Z, the front faces -Y (glTF +Z after export, like the other models).

import bpy, bmesh, math, os, sys
from mathutils import Matrix

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGV[0] if ARGV else os.path.join(os.path.dirname(__file__), "wifi5.glb")

# Overall size kept from the previous model so it sits the same in the grid.
H = 0.227          # height including feet
FEET = 0.003
ZB = 0.033         # top of the plinth / the groove
W0, D0 = 0.088, 0.080   # body width and depth just above the plinth
W1, D1 = 0.102, 0.091   # at the top
RT = 0.011         # rounding of the top edge
PW, PD = 0.086, 0.078   # plinth

MATS = {
    "body": ("Graphite • fine textured ABS", (0.010, 0.010, 0.011), 0.42, 0.0),
    "rim": ("Graphite • molded rims", (0.008, 0.008, 0.009), 0.32, 0.0),
    "vent": ("Socket & vent darkness", (0.0, 0.0, 0.0), 0.65, 0.0),
    "logo": ("Spectrum • black embossed logo", (0.004, 0.004, 0.004), 0.28, 0.0),
    "light": ("Blue • status light", (0.0, 0.05, 0.8), 0.23, 0.0),
    "lan": ("LAN • blue jack", (0.01, 0.09, 0.43), 0.35, 0.0),
    "gold": ("Gold • contacts", (0.59, 0.34, 0.06), 0.25, 0.8),
    "wan": ("Internet • yellow jack", (0.80, 0.47, 0.01), 0.35, 0.0),
    "nickel": ("Nickel • connector metal", (0.45, 0.50, 0.56), 0.30, 0.8),
    "inset": ("Piano black • inset surrounds", (0.0, 0.01, 0.01), 0.35, 0.0),
    "feet": ("Rubber • feet & cable", (0.0, 0.01, 0.01), 0.65, 0.0),
    "legend": ("Warm white • printed legends", (0.72, 0.76, 0.79), 0.5, 0.0),
}
parts = {}

def add(key, bm):
    parts.setdefault(key, []).append(bm)

def rr(w, d, r, n=10):
    """Rounded rectangle, counter-clockwise from +X, as (x, y)."""
    r = min(r, w / 2 - 1e-5, d / 2 - 1e-5)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, d / 2 - r, 0), (-w / 2 + r, d / 2 - r, 90), (-w / 2 + r, -d / 2 + r, 180), (w / 2 - r, -d / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts

def loft(rings, cap0, cap1):
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in ring] for ring in rings]
    N = len(rings[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(N):
            j = (i + 1) % N
            f = bm.faces.new([a[i], a[j], b[j], b[i]]); f.smooth = True
    for ring, want in ((vs[0], cap0), (vs[-1], cap1)):
        if want:
            f = bm.faces.new(ring); f.smooth = False
            for e in f.edges: e.smooth = False
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

# ── body: flared tower ──
def body_wd(z):
    t = min(max((z - ZB) / (H - ZB), 0.0), 1.0)
    f = t ** 1.6                      # the flare grows toward the top
    return W0 + (W1 - W0) * f, D0 + (D1 - D0) * f

def corner(w, d):
    return 0.2 * min(w, d)

rings = []
# groove: the body starts a little in from the plinth line
w, d = body_wd(ZB)
rings.append([(x, y, ZB + 0.0015) for x, y in rr(w - 0.004, d - 0.004, corner(w, d))])
rings.append([(x, y, ZB + 0.0035) for x, y in rr(w, d, corner(w, d))])
zs = [ZB + 0.0035 + (H - RT - ZB - 0.0035) * k / 24 for k in range(1, 25)]
for z in zs:
    w, d = body_wd(z)
    rings.append([(x, y, z) for x, y in rr(w, d, corner(w, d))])
w, d = body_wd(H)
for a in (20, 40, 60, 75, 87):
    ph = math.radians(a)
    ins = RT * (1 - math.cos(ph))
    rings.append([(x, y, H - RT + RT * math.sin(ph)) for x, y in rr(w - 2 * ins, d - 2 * ins, max(corner(w, d) - ins, 0.003))])
BODY = loft(rings, True, True)

# ── plinth ──
pr = 0.2 * min(PW, PD)
rings = []
for a in (0, 30, 60, 90):            # small rounding at the floor
    ph = math.radians(a)
    ins = 0.002 * (1 - math.sin(ph))
    rings.append([(x, y, FEET + 0.002 * (1 - math.cos(ph))) for x, y in rr(PW - 2 * ins, PD - 2 * ins, pr - ins)])
rings.append([(x, y, ZB) for x, y in rr(PW, PD, pr)])
rings.append([(x, y, ZB + 0.0016) for x, y in rr(PW - 0.004, PD - 0.004, pr - 0.002)])
add("rim", loft(rings, True, True))

# rubber feet
for sx in (-1, 1):
    for sy in (-1, 1):
        ring = [(sx * (PW / 2 - 0.012) + 0.005 * math.cos(2 * math.pi * k / 16),
                 sy * (PD / 2 - 0.012) + 0.005 * math.sin(2 * math.pi * k / 16)) for k in range(16)]
        add("feet", loft([[(x, y, FEET + 0.0005) for x, y in ring], [(x, y, 0.0) for x, y in ring]], False, True))

# ── vents: small diamonds laid on the faces ──
DS = 0.0021   # half-diagonal of one diamond
def diamond_on(face, u, z, s=DS, mat="vent"):
    """face: '+x', '-x', '+y' (back), 'top', 'p+x', 'p-x', 'p+y' (plinth faces). u runs across the face."""
    pts = [(0, s), (s * 0.8, 0), (0, -s), (-s * 0.8, 0)]
    def P(du, dv, out):
        if face in ("+x", "-x", "+y"):
            w, d = body_wd(z + dv)
            if face == "+x": return (w / 2 + out, u + du, z + dv)
            if face == "-x": return (-w / 2 - out, -(u + du), z + dv)
            return (u + du, d / 2 + out, z + dv)
        if face == "top": return (u + du, z + dv, H + out)
        if face == "p+x": return (PW / 2 + out, u + du, z + dv)
        if face == "p-x": return (-PW / 2 - out, -(u + du), z + dv)
        if face == "p+y": return (u + du, PD / 2 + out, z + dv)
    a = [P(du, dv, -0.0004) for du, dv in pts]
    b = [P(du, dv, 0.0003) for du, dv in pts]
    add(mat, loft([a, b], False, True))

STEP_U, STEP_Z = 0.0052, 0.0046
def field(face, u0, u1, z0, z1, keep=lambda u, z: True):
    k = 0
    z = z0
    while z <= z1:
        off = STEP_U / 2 if k % 2 else 0.0
        u = u0 + off
        while u <= u1:
            if keep(u, z): diamond_on(face, u, z)
            u += STEP_U
        z += STEP_Z; k += 1

# sides: a wave of holes near the top, deepest at the back, and a rising wedge low down
for side in ("+x", "-x"):
    def flat_half(z):
        w, d = body_wd(z); return d / 2 - corner(w, d) - 0.003
    top_hi, top_lo = H - RT - 0.004, H - 0.075
    def keep_top(u, z, side=side):
        lim = flat_half(z)
        if abs(u) > lim: return False
        t = (top_hi - z) / (top_hi - top_lo)            # 0 at the top row, 1 at the bottom row
        edge = lim - 2 * lim * (1 - t) * 0.85               # the edge sweeps diagonally toward the back
        return (u >= edge) if side == "+x" else (u <= -edge)
    field(side, -0.05, 0.05, top_lo, top_hi, keep_top)
    low_lo, low_hi = ZB + 0.008, ZB + 0.06
    def keep_low(u, z, side=side):
        lim = flat_half(z)
        if abs(u) > lim: return False
        t = (z - low_lo) / (low_hi - low_lo)
        edge = -lim + 2 * lim * t * 0.9
        return (u >= edge) if side == "+x" else (u <= -edge)
    field(side, -0.05, 0.05, low_lo, low_hi, keep_low)

# back: a band across the top
def keep_back(u, z):
    w, d = body_wd(z); return abs(u) < w / 2 - corner(w, d) - 0.003
field("+y", -0.05, 0.05, H - 0.052, H - RT - 0.004, keep_back)
# top: the whole face inside the rounded edge
field("top", -W1 / 2 + RT + 0.006, W1 / 2 - RT - 0.006, -D1 / 2 + RT + 0.006, D1 / 2 - RT - 0.006)
# plinth: all round except the front
for f_, half in (("p+x", PD / 2 - pr - 0.002), ("p-x", PD / 2 - pr - 0.002), ("p+y", PW / 2 - pr - 0.002)):
    field(f_, -half, half, FEET + 0.007, ZB - 0.005)

# ── front: status light bar on the groove, logo on the plinth ──
def front_box(x0, x1, z0, z1, mat, out=0.0008, y=None):
    y = -PD / 2 if y is None else y
    pts = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    a = [(x, y + 0.002, z) for x, z in pts]
    b = [(x, y - out, z) for x, z in pts]
    add(mat, loft([a, b], False, True))
# status light: in the groove, from just right of centre round the right-hand corner (+X is the
# viewer's right when facing the front) and a little way back along the right side
def light_path(off):
    r_ = pr + off
    cx, cy = PW / 2 - pr, -PD / 2 + pr
    pts = [(x, -PD / 2 - off) for x in [0.006 + (cx - 0.006) * k / 10 for k in range(10)]]
    pts += [(cx + r_ * math.cos(math.radians(a)), cy + r_ * math.sin(math.radians(a))) for a in range(270, 361, 6)]
    pts += [(PW / 2 + off, cy + 0.016 * k / 6) for k in range(1, 7)]
    return pts
zl0, zl1 = ZB - 0.0004, ZB + 0.0026
outer, inner = light_path(0.0004), light_path(-0.0018)
bm = bmesh.new()
rows = [[bm.verts.new((x, y, z)) for x, y in path] for path, z in ((inner, zl0), (outer, zl0), (outer, zl1), (inner, zl1))]
for ra, rb in zip(rows, rows[1:]):
    for j in range(len(outer) - 1):
        f = bm.faces.new([ra[j], ra[j + 1], rb[j + 1], rb[j]]); f.smooth = True
for j in (0, len(outer) - 1):
    bm.faces.new([rows[0][j], rows[1][j], rows[2][j], rows[3][j]])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
add("light", bm)

def text(s, x, y, z, size, mat, rot_z=0.0, depth=0.0006):
    cu = bpy.data.curves.new("t", "FONT"); cu.body = s
    cu.font = bpy.data.fonts.load("C:/Windows/Fonts/arial.ttf")
    cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.size = 1.0; cu.extrude = depth / size; cu.resolution_u = 3
    ob = bpy.data.objects.new("t", cu); bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
    me.transform(Matrix.Translation((x, y, z)) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "X") @ Matrix.Scale(size, 4))
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    for f in bm.faces: f.smooth = False
    add(mat, bm)

text("Spectrum", 0, -PD / 2 - 0.0003, (FEET + ZB) / 2 - 0.001, 0.0085, "logo")

# ── back: label, reset, WPS, four LAN jacks and the Internet jack in a column, power on the plinth ──
def back_at(z):
    return body_wd(z)[1] / 2

def back_box(x0, x1, z0, z1, mat, out=0.0005, sink=0.0):
    zc = (z0 + z1) / 2
    yb = back_at(zc)
    pts = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    a = [(x, yb - 0.002, z) for x, z in pts]
    b = [(x, yb + out - sink, z) for x, z in pts]
    add(mat, loft([a, b], False, True))

back_box(-0.030, -0.006, 0.1605, 0.1715, "legend", out=0.0003)                  # serial label
back_box(-0.003, 0.012, 0.1600, 0.1715, "legend", out=0.0003)                   # QR label
text("RESET", 0, back_at(0.1575) + 0.0004, 0.1575, 0.0032, "legend", rot_z=math.pi)
back_box(-0.0012, 0.0012, 0.1515, 0.1539, "vent", out=0.0004)                 # pinhole
text("WPS", 0, back_at(0.1465) + 0.0004, 0.1465, 0.0032, "legend", rot_z=math.pi)
ring = [(0.0035 * math.cos(2 * math.pi * k / 20), 0.1395 + 0.0035 * math.sin(2 * math.pi * k / 20)) for k in range(20)]
add("inset", loft([[(x, back_at(0.1395) - 0.002, z) for x, z in ring], [(x, back_at(0.1395) + 0.0002, z) for x, z in ring]], False, True))
text("ETHERNET", 0, back_at(0.1315) + 0.0004, 0.1315, 0.0030, "legend", rot_z=math.pi)

# RJ45 jacks turned on their side (latch notch toward the viewer's left as seen from behind, like the
# guide drawing): a coloured liner sunk into an opening cut through the shell, dark inside, gold contacts
JW, JH, WALL, DEEP = 0.0090, 0.0112, 0.0012, 0.009
cutters = []
def opening(w, h, notch=True):
    pts = [(w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    if notch:   # the latch slot: a narrower step on one side, centred
        pts += [(-w / 2, 0.0022), (-w / 2 - 0.0022, 0.0022), (-w / 2 - 0.0022, -0.0022), (-w / 2, -0.0022)]
    pts += [(-w / 2, -h / 2)]
    return pts
def jack(z0, mat):
    yb = back_at(z0)
    outer = [(x * (JW + 2 * WALL) / JW, z) for x, z in rr(JW + 2 * WALL, JH + 2 * WALL, 0.0006, 2)]
    cutters.append([(x, z0 + z) for x, z in outer])
    # in the back view +X is on the viewer's left, so flip x for the notch
    hole = [(-x, z0 + z) for x, z in opening(JW, JH)]
    rim = [(x, z0 + z) for x, z in outer]
    face = yb + 0.0001   # liner face flush with the shell
    # liner: rim face, then walls running down into the shell
    bm = bmesh.new()
    def ringv(pts, y): return [bm.verts.new((x, y, z)) for x, z in pts]
    r_out_b, r_out_f = ringv(rim, yb - DEEP), ringv(rim, face)
    for i in range(len(rim)):
        j = (i + 1) % len(rim)
        bm.faces.new([r_out_b[i], r_out_b[j], r_out_f[j], r_out_f[i]])
    add(mat, bm)
    # face: a frame between the rim and the hole, then the hole's walls running 4 mm down to a dark floor
    bm = bmesh.new()
    ro = [bm.verts.new((x, face, z)) for x, z in rim]
    hi = [bm.verts.new((x, face, z)) for x, z in hole]
    edges = [bm.edges.new((ro[i], ro[(i + 1) % len(ro)])) for i in range(len(ro))]
    edges += [bm.edges.new((hi[i], hi[(i + 1) % len(hi)])) for i in range(len(hi))]
    bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges)
    hd = [bm.verts.new((x, face - 0.004, z)) for x, z in hole]
    for i in range(len(hole)):
        j = (i + 1) % len(hole)
        bm.faces.new([hi[i], hi[j], hd[j], hd[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces: f.smooth = False
    add(mat, bm)
    add("vent", loft([[(x, face - 0.0045, z) for x, z in hole], [(x, face - 0.004, z) for x, z in hole]], False, True))
    for k in range(8):
        x = -0.0035 + k * 0.001
        add("gold", loft([[(x - 0.00025 + dx, face - 0.0025, z0 + JH / 2 - 0.0005 + dz) for dx, dz in ((0, 0), (0.0005, 0), (0.0005, -0.003), (0, -0.003))],
                          [(x - 0.00025 + dx, face - 0.0018, z0 + JH / 2 - 0.0005 + dz) for dx, dz in ((0, 0), (0.0005, 0), (0.0005, -0.003), (0, -0.003))]], False, True))

def back_poly_face(pts, y, mat):
    add(mat, loft([[(x, y - 0.0006, z) for x, z in pts], [(x, y, z) for x, z in pts]], False, True))

for k in range(4):
    z0 = 0.121 - k * 0.014
    jack(z0, "lan")
    text(str(k + 1), 0.0115, back_at(z0) + 0.0004, z0, 0.0026, "legend", rot_z=math.pi)
text("INTERNET", 0, back_at(0.067) + 0.0004, 0.067, 0.0028, "legend", rot_z=math.pi)
jack(0.0575, "wan")
# USB-A port, landscape, just below
text("USB", 0, back_at(0.0478) + 0.0004, 0.0478, 0.0026, "legend", rot_z=math.pi)
back_box(-0.0068, 0.0068, 0.0393, 0.0433, "inset", out=0.0001)
back_box(-0.0056, 0.0056, 0.0400, 0.0426, "vent", out=0.00015)
back_box(-0.0050, 0.0050, 0.0410, 0.0419, "nickel", out=0.0002)
# power jack on the plinth back
ring = [(0.0032 * math.cos(2 * math.pi * k / 20), 0.017 + 0.0032 * math.sin(2 * math.pi * k / 20)) for k in range(20)]
add("nickel", loft([[(x, PD / 2 - 0.002, z) for x, z in ring], [(x, PD / 2 + 0.0001, z) for x, z in ring]], False, True))
ring2 = [(0.0016 * math.cos(2 * math.pi * k / 16), 0.017 + 0.0016 * math.sin(2 * math.pi * k / 16)) for k in range(16)]
add("vent", loft([[(x, PD / 2 - 0.001, z) for x, z in ring2], [(x, PD / 2 + 0.0002, z) for x, z in ring2]], False, True))

# cut the jack openings through the back of the shell
me = bpy.data.meshes.new("body"); BODY.to_mesh(me); BODY.free()
body_ob = bpy.data.objects.new("body", me); bpy.context.scene.collection.objects.link(body_ob)
for pts in cutters:
    zc = sum(z for _, z in pts) / len(pts)
    yb = back_at(zc)
    cbm = loft([[(x, yb - DEEP, z) for x, z in pts], [(x, yb + 0.01, z) for x, z in pts]], True, True)
    cme = bpy.data.meshes.new("cut"); cbm.to_mesh(cme); cbm.free()
    cob = bpy.data.objects.new("cut", cme); bpy.context.scene.collection.objects.link(cob)
    mod = body_ob.modifiers.new("cut", "BOOLEAN"); mod.operation = "DIFFERENCE"; mod.object = cob; mod.solver = "EXACT"
    bpy.context.view_layer.objects.active = body_ob
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cob)
body_ob.data.set_sharp_from_angle(angle=math.radians(30))   # keep the cut edges from smearing the shading
bm = bmesh.new(); bm.from_mesh(body_ob.data); bpy.data.objects.remove(body_ob)
add("body", bm)

# ── export ──
objs = []
for key, bms in parts.items():
    bm = bmesh.new()
    for b in bms:
        me = bpy.data.meshes.new("tmp"); b.to_mesh(me); b.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new("wifi5 " + key); bm.to_mesh(me); bm.free()
    name, col, rough, metal = MATS[key]
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*col, 1); p.inputs["Roughness"].default_value = rough; p.inputs["Metallic"].default_value = metal
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); objs.append(ob)
for ob in bpy.context.scene.objects: ob.select_set(False)
for ob in objs: ob.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                          export_normals=True, export_texcoords=False, export_materials="EXPORT", export_cameras=False, export_lights=False)
print("wrote", OUT)
