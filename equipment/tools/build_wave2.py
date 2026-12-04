# Builds the Spectrum WiFi 5 "Wave 2" router (RAC2V1K / RAC2V1S / RAC2V1A) for /equipment.
#
#   F:/Blender/blender.exe -b --factory-startup -P equipment/tools/build_wave2.py -- <out.glb>
#
# Compress before it goes in equipment/models/wifi5.glb:
#   npx -y @gltf-transform/cli@4.1.1 optimize in.glb out.glb --compress meshopt --texture-compress false --palette false
#
# Shape from product photos (Spectrum user guide cover, retail and eBay listings, FCC ID H8N-RAC2V1K):
# a rounded-square tower that flares wider toward the top, standing on a separate plinth band with a
# groove above it. The blue status light is a short bar centred on the front at that groove, "Spectrum"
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
add("body", loft(rings, True, True))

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
w, d = body_wd(ZB)
front_box(-0.0085, 0.0085, ZB - 0.0006, ZB + 0.0022, "light", out=0.0006, y=-PD / 2)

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

back_box(-0.030, -0.006, 0.153, 0.167, "legend", out=0.0003)                  # serial label
back_box(-0.003, 0.012, 0.153, 0.168, "legend", out=0.0003)                   # QR label
text("RESET", 0, back_at(0.146) + 0.0004, 0.146, 0.0032, "legend", rot_z=math.pi)
back_box(-0.0012, 0.0012, 0.1405, 0.1429, "vent", out=0.0004)                 # pinhole
text("WPS", 0, back_at(0.134) + 0.0004, 0.134, 0.0032, "legend", rot_z=math.pi)
ring = [(0.0035 * math.cos(2 * math.pi * k / 20), 0.127 + 0.0035 * math.sin(2 * math.pi * k / 20)) for k in range(20)]
add("inset", loft([[(x, back_at(0.127) - 0.002, z) for x, z in ring], [(x, back_at(0.127) + 0.0012, z) for x, z in ring]], False, True))
text("ETHERNET", 0, back_at(0.1175) + 0.0004, 0.1175, 0.0030, "legend", rot_z=math.pi)
def jack(z0, mat):
    back_box(-0.0085, 0.0085, z0 - 0.0062, z0 + 0.0062, mat, out=0.0006)
    back_box(-0.0062, 0.0062, z0 - 0.0043, z0 + 0.0038, "vent", out=0.0008)
for k in range(4):
    jack(0.107 - k * 0.0145, "lan")
text("INTERNET", 0, back_at(0.0555) + 0.0004, 0.0555, 0.0028, "legend", rot_z=math.pi)
jack(0.0465, "wan")
# power jack on the plinth back
ring = [(0.0032 * math.cos(2 * math.pi * k / 20), 0.017 + 0.0032 * math.sin(2 * math.pi * k / 20)) for k in range(20)]
add("nickel", loft([[(x, PD / 2 - 0.002, z) for x, z in ring], [(x, PD / 2 + 0.0006, z) for x, z in ring]], False, True))
ring2 = [(0.0016 * math.cos(2 * math.pi * k / 16), 0.017 + 0.0016 * math.sin(2 * math.pi * k / 16)) for k in range(16)]
add("vent", loft([[(x, PD / 2 - 0.001, z) for x, z in ring2], [(x, PD / 2 + 0.0009, z) for x, z in ring2]], False, True))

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
