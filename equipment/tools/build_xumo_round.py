# Builds the rounded Xumo Stream Box, XiOne-SC (B) / SCXI11BEI (Sercomm), for /equipment (models/xumo-round.glb).
#
#   blender -b --factory-startup -P equipment/tools/build_xumo_round.py -- <out.glb>
#   then: npx -y @gltf-transform/cli@4.1.1 optimize out.glb xumo-round.glb --compress meshopt --texture-compress false --palette false
#
# From retail and review photos of the box (isaiart-refs/xumo-box/round). No maker drawing was found; the size is
# estimated from the photos, scaled off the HDMI and Ethernet jacks: about 110 x 110 x 26 mm.
#  - A soft-touch graphite shell, square in plan with big corner radii, its top edge rounded over like a pillow.
#  - The back is a flat port panel set in under the shell's overhang, running between the rounded corners. On it,
#    seen from behind left to right: Ethernet in a thin yellow outline with the network icon beside it, HDMI in a
#    grey rim with "HDMI TV" over it, and the round 5 V power jack in a yellow ring. No other legends.
#  - Underneath: a flat inset pad it sits on, the dark rating label, the round reset button and, at the front edge,
#    the slot the power light shines from. The label carries no serials.
#  - "xumo" debossed on the top near the front; a pinhole low on the front near the right corner.
# Blender: up is +Z, the front faces -Y, the back +Y (glTF +Z / -Z after export, like the other models).

import bpy, bmesh, math, os, sys
from mathutils import Matrix

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGV[0] if ARGV else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models", "xumo-round.glb")

S = 0.110                 # plan size
RC = 0.022                # plan corner radius
H = 0.026                 # overall height
PAD = 0.0012              # the inset pad it stands on
ZB = PAD                  # underside of the shell
RT = 0.0095               # top round-over
RB = 0.0018               # bottom round-over
INSET = 0.0040            # the port panel sits this far in from the back of the plan
ZP = ZB + 0.0175          # top of the port panel (the shell overhangs it from here up)
YP = S / 2 - INSET        # the panel's plane

MATS = {
    "shell": ("Graphite • soft-touch shell", (0.018, 0.019, 0.021), 0.62, 0.0),
    "panel": ("Graphite • rear port panel", (0.010, 0.011, 0.012), 0.45, 0.0),
    "dark": ("Socket darkness", (0.0, 0.0, 0.0), 1.0, 0.0),
    "pad": ("Rubber • base pad", (0.008, 0.008, 0.009), 0.85, 0.0),
    "logo": ("Graphite • debossed xumo", (0.010, 0.011, 0.012), 0.5, 0.0),
    "yellow": ("Yellow • port outlines", (0.80, 0.62, 0.06), 0.4, 0.0),
    "rim": ("Grey • HDMI rim", (0.42, 0.44, 0.46), 0.35, 0.3),
    "nickel": ("Nickel • connector metal", (0.55, 0.57, 0.60), 0.28, 0.85),
    "gold": ("Gold • contacts", (0.59, 0.34, 0.06), 0.25, 0.8),
    "legend": ("Grey • printed legends", (0.55, 0.56, 0.58), 0.5, 0.0),
    "label": ("Dark grey • rating label", (0.030, 0.031, 0.034), 0.55, 0.0),
    "labelink": ("White • label print", (0.75, 0.76, 0.78), 0.5, 0.0),
    "button": ("Black • reset button", (0.006, 0.006, 0.007), 0.4, 0.0),
    "glow": ("White • power light pipe", (0.80, 0.82, 0.86), 0.3, 0.0),
}
parts = {}
def add(key, bm): parts.setdefault(key, []).append(bm)

def rr(w, h, r, n=8):
    r = min(r, w / 2 - 1e-6, h / 2 - 1e-6)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts
def circle(r, n=32):
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]

def loft(rings, cap0, cap1, smooth=True):
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in ring] for ring in rings]
    N = len(rings[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(N):
            j = (i + 1) % N
            try:
                f = bm.faces.new([a[i], a[j], b[j], b[i]]); f.smooth = smooth
            except ValueError: pass
    for ring, want in ((vs[0], cap0), (vs[-1], cap1)):
        if want:
            f = bm.faces.new(ring); f.smooth = False
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

# ── the shell: plan rings up the height. Below ZP every ring is clipped flat at the panel's plane, so the back
# gets one clean flat face; the ring at ZP and the one just above it make the underside of the overhang. ──
NC = 14
def plan(d):
    return rr(S - 2 * d, S - 2 * d, max(RC - d, 0.002), NC)
def clip(pts):
    return [(x, min(y, YP)) for x, y in pts]
prof = []                                   # (inset d, z, clipped?)
for a in (0, 30, 60, 90):                   # bottom round-over
    t = math.radians(a)
    prof.append((RB * (1 - math.sin(t)), ZB + RB * (1 - math.cos(t)), True))
prof.append((0.0, ZP, True))
prof.append((0.0, ZP + 0.00001, False))     # the overhang's underside, a ledge INSET deep
for a in range(0, 91, 10):                  # top round-over, into a slight crown
    t = math.radians(a)
    d = RT * (1 - math.cos(t))
    z = H - RT + RT * math.sin(t)
    prof.append((d, z, False))
rings = []
for d, z, c in prof:
    pts = plan(d)
    if c: pts = clip(pts)
    rings.append([(x, y, z) for x, y in pts])
shell = loft(rings, True, True)
bmesh.ops.dissolve_degenerate(shell, dist=3e-5, edges=shell.edges)      # the zero-height slivers beside the ledge
bmesh.ops.recalc_face_normals(shell, faces=shell.faces)
add("shell", shell)

# ── frames: flat features on the panel (seen from behind, u runs to the viewer's right = -x) ──
def on_back(u, v, o): return (-u, YP + o, v)
def on_bottom(u, v, o): return (u, v, ZB - o)
def on_top(u, v, o): return (u, v, H + o)
def prism(face, pts, o0, o1, mat, cap0=False, smooth=False):
    add(mat, loft([[face(u, v, o0) for u, v in pts], [face(u, v, o1) for u, v in pts]], cap0, True, smooth))
CUTS = []
def hole(face, pts, depth, mat):
    """A real opening: cut through the panel (below) and lined, open at the front, closed at the back."""
    CUTS.append([face(u, v, o) for u, v in pts] for o in (-depth + 0.0003, 0.002))
    add(mat, loft([[face(u, v, o) for u, v in pts] for o in (-depth, 0.0001)], True, False, False))
def ring2(face, outer, inner, o, mat):
    """A flat band between two outlines with the same point count."""
    add(mat, loft([[face(u, v, o) for u, v in inner], [face(u, v, o) for u, v in outer]], False, False, False))

# ── ports, measured off the straight-on rear photo (0.167 mm/px): centres from the middle, seen from behind ──
ZJ = ZB + 0.0068
# Ethernet: a dark mouth with the latch notch, gold contacts, a thin yellow outline
ue = -0.0080
mouth = [(0.0058, -0.0044), (0.0058, 0.0030), (0.0026, 0.0030), (0.0026, 0.0044), (-0.0026, 0.0044),
         (-0.0026, 0.0030), (-0.0058, 0.0030), (-0.0058, -0.0044)]
hole(on_back, [(ue + u, ZJ + v) for u, v in mouth], 0.0090, "dark")
for k in range(8):
    u = ue - 0.0040 + k * 0.00114
    prism(on_back, [(u - 0.00022, ZJ + 0.0002), (u + 0.00022, ZJ + 0.0002), (u + 0.00022, ZJ + 0.0028), (u - 0.00022, ZJ + 0.0028)], -0.0040, -0.0036, "gold")
ring2(on_back, [(ue + u, ZJ + v) for u, v in rr(0.0136, 0.0108, 0.0004, 2)], [(ue + u, ZJ + v) for u, v in rr(0.0122, 0.0094, 0.0003, 2)], 0.00006, "yellow")
# the network icon: three little squares in a tree, to the left of the jack
ui, zi = ue - 0.0098, ZJ - 0.0022
for du, dz in ((0.0, 0.0012), (-0.0011, -0.0004), (0.0011, -0.0004)):
    prism(on_back, [(ui + du + u, zi + dz + v) for u, v in rr(0.0008, 0.0008, 0.0001, 1)], 0.0, 0.00008, "legend")
prism(on_back, [(ui - 0.0011, zi + 0.0003), (ui + 0.0011, zi + 0.0003), (ui + 0.0011, zi + 0.00045), (ui - 0.0011, zi + 0.00045)], 0.0, 0.00008, "legend")
prism(on_back, [(ui - 0.00008, zi + 0.0003), (ui + 0.00008, zi + 0.0003), (ui + 0.00008, zi + 0.0008), (ui - 0.00008, zi + 0.0008)], 0.0, 0.00008, "legend")
# HDMI: the trapezoid shell in a grey rim, the tongue inside, "HDMI TV" over it
uh = 0.0141
def trap(w, h, c):
    return [(uh + w / 2, ZJ + h / 2), (uh - w / 2, ZJ + h / 2), (uh - w / 2, ZJ - h / 2 + c), (uh - w / 2 + c, ZJ - h / 2),
            (uh + w / 2 - c, ZJ - h / 2), (uh + w / 2, ZJ - h / 2 + c)]
ring2(on_back, trap(0.0164, 0.0068, 0.0021), trap(0.0146, 0.0052, 0.0016), 0.00006, "rim")
hole(on_back, trap(0.0146, 0.0052, 0.0016), 0.0070, "dark")
prism(on_back, [(uh - 0.0054, ZJ + 0.0002), (uh + 0.0054, ZJ + 0.0002), (uh + 0.0054, ZJ + 0.0012), (uh - 0.0054, ZJ + 0.0012)], -0.0050, -0.0016, "panel", cap0=True)
for k in range(19):
    u = uh - 0.0050 + k * 0.00055
    prism(on_back, [(u - 0.00012, ZJ + 0.00008), (u + 0.00012, ZJ + 0.00008), (u + 0.00012, ZJ + 0.0002), (u - 0.00012, ZJ + 0.0002)], -0.0050, -0.0016, "gold", cap0=True)
# Power: round barrel jack, yellow ring, the centre pin
up = 0.0305
ring2(on_back, [(up + u, ZJ + v) for u, v in circle(0.0036)], [(up + u, ZJ + v) for u, v in circle(0.0030)], 0.00006, "yellow")
hole(on_back, [(up + u, ZJ + v) for u, v in circle(0.0030)], 0.0060, "dark")
prism(on_back, [(up + u, ZJ + v) for u, v in circle(0.0007, 14)], -0.0060, -0.0016, "nickel", smooth=True)

# ── text ──
FONT = bpy.data.fonts.load("C:/Windows/Fonts/arialbd.ttf")
FONT_R = bpy.data.fonts.load("C:/Windows/Fonts/arial.ttf")
def text_mesh(s, font, depth, align="CENTER"):
    cu = bpy.data.curves.new("t", "FONT"); cu.body = s; cu.font = font
    cu.align_x = align; cu.align_y = "CENTER"; cu.size = 1.0; cu.extrude = depth; cu.resolution_u = 3
    ob = bpy.data.objects.new("t", cu); bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
    return me
def write(s, size, at, R, mat, font=None, thick=0.00012, align="CENTER", sx=1.0):
    me = text_mesh(s, font or FONT, thick / 2 / size, align)
    me.transform(Matrix.Translation(at) @ R @ Matrix.Diagonal((size * sx, size, size, 1)))
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    for f in bm.faces: f.smooth = False
    add(mat, bm)
R_BACK = Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "X")
write("HDMI", 0.0020, (-(uh - 0.0010), YP + 0.00006, ZJ + 0.0054), R_BACK, "legend", FONT, sx=1.35)
write("TV", 0.0012, (-(uh + 0.0045), YP + 0.00006, ZJ + 0.0056), R_BACK, "legend", FONT)

# top: "xumo" debossed near the front, reading from the front
write("xumo", 0.0085, (0.0, -S / 2 + 0.020, H - 0.00002), Matrix(), "logo", FONT, thick=0.00010, sx=1.05)

# front: the pinhole low near the right corner
def on_front(u, v, o): return (u, -S / 2 + 0.00004 - o, v)
prism(on_front, [(S / 2 - 0.026 + u, ZB + 0.0062 + v) for u, v in circle(0.00045, 12)], -0.0015, 0.0, "dark", cap0=True)

# ── underneath: the pad it stands on, the label, the reset button, the light slot at the front ──
add("pad", loft([[(x, y, z) for x, y in rr(0.084, 0.084, 0.012, 8)] for z in (0.0, ZB + 0.0002)], True, True, False))
prism(on_bottom, [(u, v + 0.004) for u, v in rr(0.056, 0.050, 0.004, 6)], 0.0012, 0.00135, "label")
write("XiOne-SC (B)", 0.0040, (0.0, 0.004 + 0.016, -0.00136), Matrix.Rotation(math.pi, 4, "Y"), "labelink", FONT_R)
write("tv.xumo.com/support", 0.0016, (0.0, 0.004 + 0.012, -0.00136), Matrix.Rotation(math.pi, 4, "Y"), "labelink", FONT_R)
for k in range(7):                               # small print as plain lines, no real numbers
    y = 0.004 + 0.006 - k * 0.0028
    w = 0.046 if k < 5 else 0.020
    prism(on_bottom, [(-0.023, y), (-0.023 + w, y), (-0.023 + w, y + 0.0007), (-0.023, y + 0.0007)], 0.00135, 0.00142, "labelink")
prism(on_bottom, [(u, -0.0285 + v) for u, v in circle(0.0028, 24)], -0.0002, 0.0016, "button", smooth=True)
prism(on_bottom, [(u, -S / 2 + 0.006 + v) for u, v in rr(0.0070, 0.0011, 0.0005, 3)], -0.0002, 0.00005, "glow")

# ── cut the port openings out of the shell (the panel is flat there, so the cut stays clean) ──
sme = bpy.data.meshes.new("shell"); sb = bmesh.new()
for b in parts.pop("shell"):
    m_ = bpy.data.meshes.new("t"); b.to_mesh(m_); b.free(); sb.from_mesh(m_); bpy.data.meshes.remove(m_)
sb.to_mesh(sme); sb.free()
sob = bpy.data.objects.new("shell", sme); bpy.context.scene.collection.objects.link(sob)
for k, rings_ in enumerate(CUTS):
    rings_ = list(rings_)
    cb = loft(rings_, True, True, False); cme = bpy.data.meshes.new("cut"); cb.to_mesh(cme); cb.free()
    cob = bpy.data.objects.new("cut", cme); bpy.context.scene.collection.objects.link(cob)
    mod = sob.modifiers.new("c%d" % k, "BOOLEAN"); mod.operation = "DIFFERENCE"; mod.object = cob; mod.solver = "EXACT"
    with bpy.context.temp_override(object=sob, active_object=sob):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cob); bpy.data.meshes.remove(cme)
sb = bmesh.new(); sb.from_mesh(sob.data); bpy.data.objects.remove(sob)
parts["shell"] = [sb]

# ── gather and export ──
objs = []
for key in MATS:
    if key not in parts: continue
    bm = bmesh.new()
    for b in parts[key]:
        me = bpy.data.meshes.new("tmp"); b.to_mesh(me); b.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new("xumo-round %s" % key); bm.to_mesh(me); bm.free()
    if key == "shell": me.set_sharp_from_angle(angle=math.radians(40))
    name, col, rough, metal = MATS[key]
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*col, 1); p.inputs["Roughness"].default_value = rough; p.inputs["Metallic"].default_value = metal
    if key == "dark": p.inputs["Specular IOR Level"].default_value = 0.0
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); objs.append(ob)
for ob in bpy.context.scene.objects: ob.select_set(False)
for ob in objs: ob.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_apply=True,
                          export_normals=True, export_texcoords=False, export_materials="EXPORT", export_cameras=False, export_lights=False)
print("wrote", OUT, len(objs))
