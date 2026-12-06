"""Invincible WiFi battery (BBS8V1T): rebuilds the shell, the front and back panels and the blue base trim from
smooth curves, and seats the small parts (logo, LED, power jack, cable, legends) kept in backup_parts.glb on them.

Run inside Blender (Text editor or the MCP): writes equipment/models/backup.glb.

The shape, from Spectrum's product shots: a soft pillow, a rounded rectangle in plan (superellipse, n = 3) that
domes over at the top and tucks in a little at the foot onto a blue base plate. The plate (after photos of a BBS8V1T)
is the whole underside: moulded lettering, a channel with two keyholes for wall mounting, and a barcode label in it. The front carries an arched gloss-black
surround; inside it a matte face with the Spectrum word sits proud of a dark groove, and the blue LED bar sits in
the gloss band under it. The back has a shallower gloss panel with the power jack.
"""
import math
import os

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else \
    r"C:\Users\Dizzy\Documents\GitHub\isaiart\equipment\tools"
PARTS = os.path.join(HERE, "backup_parts.glb")
OUT = globals().get("OUT") or os.path.join(HERE, "..", "models", "backup.glb")
COL = "backup build"

# ── the shell ──
# the wide face is the front: a squat pebble, 0.74 as wide as it is tall, trim included (measured off the front render in Spectrum's WiFi 7 Router with
# Backup user guide, and a TV photo of it beside the router) and two thirds as deep as wide
A, B, NSE = 0.0503, 0.0400, 3.2        # half width (X, across the front), half depth (Y), plan squareness
Z_BOT, Z_FULL0 = 0.0045, 0.016         # the shell starts a little tucked in on the base plate and is full size by Z_FULL0
TUCK_E = 0.010                         # how gently the foot tucks in (photos of a BBS8V1T: only slightly)
Z_FULL1, Z_TOP = 0.092, 0.1360         # ...holds it to Z_FULL1, then domes over to Z_TOP
P_TOP, P_BOT = 2.6, 2.6                # profile squareness of the dome and the foot
N_RING = 128                           # points round the plan


def s_of(z):
    """the plan's scale at height z."""
    if z >= Z_FULL1:
        t = min((z - Z_FULL1) / (Z_TOP - Z_FULL1), 1.0)
        return max(1 - t ** P_TOP, 0.0) ** (1 / P_TOP)
    if z <= Z_FULL0:
        t = min((Z_FULL0 - z) / (Z_FULL0 - Z_BOT + TUCK_E), 1.0)
        return max(1 - t ** P_BOT, 0.0) ** (1 / P_BOT)
    return 1.0


def plan(s, n=N_RING):
    """a superellipse ring of scale s, starting at +X, counter-clockwise seen from above."""
    pts = []
    for i in range(n):
        th = 2 * math.pi * i / n
        c, sn = math.cos(th), math.sin(th)
        x = A * s * math.copysign(abs(c) ** (2 / NSE), c)
        y = B * s * math.copysign(abs(sn) ** (2 / NSE), sn)
        pts.append((x, y))
    return pts


def skin(u, z):
    """|y| of the shell's front or back face at lateral position u and height z (0 off the side)."""
    s = s_of(z)
    a, b = A * s, B * s
    if a <= 0 or abs(u) >= a:
        return 0.0
    return b * (1 - (abs(u) / a) ** NSE) ** (1 / NSE)


def shell():
    bm = bmesh.new()
    zs = []
    z = Z_BOT
    while z < Z_FULL0:
        zs.append(z); z += 0.0012
    z = Z_FULL0
    while z < Z_FULL1:
        zs.append(z); z += 0.004
    # the dome: even steps in angle, so the shoulder gets the rows
    for k in range(0, 28):
        t = k / 28
        zs.append(Z_FULL1 + (Z_TOP - Z_FULL1) * math.sin(t * math.pi / 2))
    rings = [[bm.verts.new((x, y, z)) for x, y in plan(s_of(z))] for z in zs]
    top = bm.verts.new((0, 0, Z_TOP))
    bot = bm.verts.new((0, 0, Z_BOT))
    n = N_RING
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((r0[i], r0[(i + 1) % n], r1[(i + 1) % n], r1[i]))
    for i in range(n):
        bm.faces.new((rings[-1][i], rings[-1][(i + 1) % n], top))
        bm.faces.new((rings[0][(i + 1) % n], rings[0][i], bot))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    return bm


ZP_TOP = Z_BOT + 0.0004                # the blue base plate: the shell's foot sits down into its top
KEY_X = -0.006                         # the keyhole channel's centre (toward -X); it runs front to back


def trim():
    """the blue base plate: the whole underside, its edge a band under the shell's foot (photos of a BBS8V1T)."""
    bm = bmesh.new()
    sp = s_of(Z_BOT) - 0.006
    R, Rt = 0.0012, 0.0005
    prof = []                                    # (z, scale) from the floor up
    for k in range(7):
        th = (math.pi / 2) * k / 6
        prof.append((R * (1 - math.cos(th)), sp - (R / A) * (1 - math.sin(th))))
    for k in range(5):
        th = (math.pi / 2) * k / 4
        prof.append((ZP_TOP - Rt + Rt * math.sin(th), sp - (Rt / A) * (1 - math.cos(th))))
    rings = [[bm.verts.new((x, y, z)) for x, y in plan(s)] for z, s in prof]
    n = N_RING
    for r0, r1 in zip(rings, rings[1:]):
        for i in range(n):
            bm.faces.new((r0[i], r0[(i + 1) % n], r1[(i + 1) % n], r1[i]))
    c0 = bm.verts.new((0, 0, prof[0][0]))
    c1 = bm.verts.new((0, 0, prof[-1][0]))
    for i in range(n):
        bm.faces.new((rings[0][(i + 1) % n], rings[0][i], c0))
        bm.faces.new((rings[-1][i], rings[-1][(i + 1) % n], c1))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    return bm


def trim_cutters():
    """the keyhole channel across the plate's underside and the two keyholes at its ends."""
    def poly_prism(pts, z0, z1):
        bm = bmesh.new()
        lo = [bm.verts.new((x, y, z0)) for x, y in pts]
        hi = [bm.verts.new((x, y, z1)) for x, y in pts]
        n = len(pts)
        bm.faces.new(lo[::-1]); bm.faces.new(hi)
        for i in range(n):
            bm.faces.new((lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return bm

    def rrect(cx, cy, hx, hy, r, n=8):
        pts = []
        for qx, qy, a0 in ((hx - r, hy - r, 0), (-hx + r, hy - r, 90), (-hx + r, -hy + r, 180), (hx - r, -hy + r, 270)):
            for k in range(n + 1):
                a = math.radians(a0 + 90 * k / n)
                pts.append((cx + qx + r * math.cos(a), cy + qy + r * math.sin(a)))
        return pts
    out = [poly_prism(rrect(KEY_X, 0.0, 0.0130, 0.0300, 0.0045), -0.001, 0.0013)]
    for sy in (-1, 1):
        cy = sy * 0.0235
        head = [(KEY_X + 0.0042 * math.cos(2 * math.pi * k / 40), cy + 0.0042 * math.sin(2 * math.pi * k / 40)) for k in range(40)]
        out.append(poly_prism(head, 0.0005, 0.0038))
        slot = rrect(KEY_X, cy - sy * 0.0025, 0.0017, 0.0025, 0.0016, 6)
        out.append(poly_prism(slot, 0.0005, 0.0038))
    return out


# ── panel outlines, in (u, z): u across the face, z up ──
def arch(hw, z0, z1, r_top, r_bot, step=0.0004):
    """a rounded rectangle, counter-clockwise, with bigger corners at the top than the bottom."""
    pts = []

    def arc(cx, cz, r, a0, a1):
        n = max(4, int(abs(a1 - a0) * r / step))
        for k in range(n):
            a = a0 + (a1 - a0) * k / n
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))

    def line(p, q):
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / (step * 2)))
        for k in range(n):
            pts.append((p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n))
    line((-hw + r_bot, z0), (hw - r_bot, z0))
    arc(hw - r_bot, z0 + r_bot, r_bot, -math.pi / 2, 0)
    line((hw, z0 + r_bot), (hw, z1 - r_top))
    arc(hw - r_top, z1 - r_top, r_top, 0, math.pi / 2)
    line((hw - r_top, z1), (-hw + r_top, z1))
    arc(-hw + r_top, z1 - r_top, r_top, math.pi / 2, math.pi)
    line((-hw, z1 - r_top), (-hw, z0 + r_bot))
    arc(-hw + r_bot, z0 + r_bot, r_bot, math.pi, 3 * math.pi / 2)
    return pts


def grow(pts, d):
    """offset a closed counter-clockwise outline outward by d along each point's bisector."""
    out = []
    n = len(pts)
    for i in range(n):
        a, p, b = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        n1 = Vector(((p - a).y, -(p - a).x)).normalized()
        n2 = Vector(((b - p).y, -(b - p).x)).normalized()
        m = (n1 + n2).normalized()
        s = max(m.dot(n1), 0.4)
        q = p + m * (d / s)
        out.append((q.x, q.y))
    return out


# the front panel is a squircle about 70% of the face: a gloss-black frame round a matte face, deeper at the foot,
# where the LED bar sits in it under the face (as in the guide's front render)
FRONT_O = arch(0.0361, 0.0125, 0.1210, 0.0300, 0.0230)     # the gloss frame's outer edge
FRONT_I = arch(0.0314, 0.0240, 0.1165, 0.0255, 0.0200)     # the matte face inside it
# the back: a gloss-black frame round a matte gray panel carrying braille, the Power legend and the jack
BACK_O = arch(0.0327, 0.0150, 0.1170, 0.0280, 0.0220)
BACK_I = arch(0.0290, 0.0185, 0.1135, 0.0245, 0.0190)
D_GLOSS, D_GROOVE, D_FACE, D_BACK = 0.0012, 0.0022, 0.0005, 0.0015
LED_Z = 0.0182                                          # the LED bar sits in the frame's foot, under the face
D_PANEL = D_BACK - 0.0006                               # the back's gray panel stands this far below the skin
JACK_R, JACK_Z, JACK_D = 0.0056, 0.0860, 0.0075          # power jack opening: radius, height, depth under the skin
LIP_R = 0.0008                                          # the surround's edge rolls over on this radius


def to3(side, u, z, w):
    """(u across, z up, w out of the face) to world. side -1 is the front (-Y), +1 the back."""
    return (u if side < 0 else -u, side * w, z)


def prism(side, outline, rolled):
    """the outline pushed straight into the shell, with its lip rolled over on LIP_R near the skin (a router bit)."""
    rings = [[(u, z, 0.0) for u, z in outline]]
    if rolled:
        for k in range(9):
            th = (math.pi / 2) * k / 8
            o, dep = LIP_R * (1 - math.cos(th)), LIP_R * (1 - math.sin(th))
            rings.append([(u, z, skin(u, z) - dep) for u, z in grow(outline, o)])
        far = grow(outline, LIP_R + 0.0004)
        rings.append([(u, z, skin(u, z) + 0.0006) for u, z in far])
        rings.append([(u, z, 0.2) for u, z in far])
    else:
        rings.append([(u, z, 0.2) for u, z in outline])
    bm = bmesh.new()
    vr = [[bm.verts.new(to3(side, u, z, w)) for u, z, w in r] for r in rings]
    n = len(outline)
    for r0, r1 in zip(vr, vr[1:]):
        for i in range(n):
            bm.faces.new((r0[i], r0[(i + 1) % n], r1[(i + 1) % n], r1[i]))
    bm.faces.new(vr[0][::-1]); bm.faces.new(vr[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def slab(side, outline, d_front, d_back, nu=48, nz=72):
    """everything between the skin offset in by d_front and by d_back, over the outline's box."""
    us = [p[0] for p in outline]; zs = [p[1] for p in outline]
    u0, u1, z0, z1 = min(us) - 0.003, max(us) + 0.003, min(zs) - 0.003, max(zs) + 0.003
    bm = bmesh.new()

    def sheet(d):
        return [[bm.verts.new(to3(side, u0 + (u1 - u0) * i / nu, z0 + (z1 - z0) * j / nz,
                                  (skin(u0 + (u1 - u0) * i / nu, z0 + (z1 - z0) * j / nz) - d) if d is not None else 0.2))
                 for j in range(nz + 1)] for i in range(nu + 1)]
    f, b = sheet(d_front), sheet(d_back)
    for g in (f, b):
        for i in range(nu):
            for j in range(nz):
                bm.faces.new((g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]))
    rim = [(i, 0) for i in range(nu)] + [(nu, j) for j in range(nz)] + \
          [(i, nz) for i in range(nu, 0, -1)] + [(0, j) for j in range(nz, 0, -1)]
    for (i, j), (k, l) in zip(rim, rim[1:] + rim[:1]):
        bm.faces.new((f[i][j], f[k][l], b[k][l], b[i][j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# ── scene ──
def link(ob):
    bpy.data.collections[COL].objects.link(ob)
    return ob


def to_ob(bm, name, mat):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    return link(bpy.data.objects.new(name, me))


def build():
    old = bpy.data.collections.get(COL)
    if old:
        for o in list(old.objects):
            bpy.data.objects.remove(o)
    else:
        old = bpy.data.collections.new(COL); bpy.context.scene.collection.children.link(old)
    vl = bpy.context.view_layer
    vl.active_layer_collection = vl.layer_collection.children[COL]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=PARTS)
    parts = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    mats = {}
    for o in parts:
        for m in o.data.materials:
            mats[m.name.split(".")[0]] = m

    def mat(name, col, rough, metal=0.0):
        if name in mats:
            return mats[name]
        m = bpy.data.materials.new(name); m.use_nodes = True
        p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        p.inputs["Base Color"].default_value = (*col, 1); p.inputs["Roughness"].default_value = rough
        p.inputs["Metallic"].default_value = metal
        mats[name] = m
        return m
    body_m = mat("Graphite • fine textured ABS", (0.012, 0.012, 0.013), 0.48)
    gloss_m = mat("Piano black • inset surrounds", (0.004, 0.004, 0.005), 0.10)
    dark_m = mat("Socket & vent darkness", (0.0, 0.0, 0.0), 0.65)
    face_m = mat("Graphite • matte face", (0.010, 0.010, 0.011), 0.62)
    panel_m = mat("Gray • matte back panel", (0.095, 0.10, 0.11), 0.7)
    ring_m = mat("Red • power jack ring", (0.75, 0.10, 0.09), 0.4)
    trim_m = mat("Spectrum blue • base trim", (0.012, 0.115, 0.60), 0.55)       # moulded blue plastic, not a light
    tp = next(n for n in trim_m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    tp.inputs["Base Color"].default_value = (0.012, 0.115, 0.60, 1); tp.inputs["Roughness"].default_value = 0.55
    tp.inputs["Emission Strength"].default_value = 0.0
    for m in (body_m, gloss_m, dark_m, face_m):
        if m.name not in [x.name for x in bpy.data.materials]:
            pass

    body = to_ob(shell(), "backup shell", body_m)
    for m in (gloss_m, dark_m, face_m, panel_m):
        body.data.materials.append(m)

    def cut(bm_a, bm_b, m, op="DIFFERENCE"):
        """(prism ∩ slab) applied to the body with op, its faces taking material m."""
        a = to_ob(bm_a, "cut", m); b = to_ob(bm_b, "cut box", m)
        mod = a.modifiers.new("box", "BOOLEAN"); mod.operation = "INTERSECT"; mod.object = b; mod.solver = "EXACT"
        mod = body.modifiers.new("cut", "BOOLEAN"); mod.operation = op; mod.object = a
        mod.solver = "EXACT"; mod.material_mode = "TRANSFER"
        for o in (a, b):
            o.hide_set(True); o.hide_render = True
        return a, b
    junk = []
    junk += cut(prism(-1, FRONT_O, True), slab(-1, FRONT_O, D_GLOSS, None), gloss_m)
    junk += cut(prism(-1, grow(FRONT_I, 0.0004), False), slab(-1, FRONT_I, D_GROOVE, None), dark_m)
    junk += cut(prism(-1, FRONT_I, False), slab(-1, FRONT_I, D_FACE, D_GROOVE + 0.0002), face_m, "UNION")
    junk += cut(prism(1, BACK_O, True), slab(1, BACK_O, D_BACK, None), gloss_m)
    junk += cut(prism(1, BACK_I, False), slab(1, BACK_I, D_PANEL, D_BACK + 0.0002), panel_m, "UNION")
    # the power jack's opening, inside its red ring: the kept socket, pin and lip sit down in it
    jack = [(JACK_R * math.cos(2 * math.pi * k / 64), JACK_Z + JACK_R * math.sin(2 * math.pi * k / 64)) for k in range(64)]
    junk += cut(prism(1, jack, False), slab(1, jack, JACK_D, None, 24, 24), dark_m)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(body.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    body.modifiers.clear()
    body.data = me
    for o in junk:
        bpy.data.objects.remove(o)
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(35))
    plate = to_ob(trim(), "backup trim", trim_m)
    for c in trim_cutters():
        cob = to_ob(c, "cut keyhole", trim_m)
        mod = plate.modifiers.new("key", "BOOLEAN"); mod.operation = "DIFFERENCE"; mod.object = cob; mod.solver = "EXACT"
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(plate.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        plate.modifiers.clear(); plate.data = me
        bpy.data.objects.remove(cob)
    for p in plate.data.polygons:
        p.use_smooth = True
    plate.data.set_sharp_from_angle(angle=math.radians(40))

    # seat the kept parts (they were made for the old, deeper shell, 56 mm front to back)
    OLD_B = 0.056
    for o in parts:
        name = o.data.materials[0].name
        if name.startswith(("Spectrum • black", "Warm white")):     # the old underside label and lettering
            bm = bmesh.new(); bm.from_mesh(o.data)
            mw = o.matrix_world
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if (mw @ v.co).z < 0.004], context="VERTS")
            bm.to_mesh(o.data); bm.free()
        mw = o.matrix_world; inv = mw.inverted()
        for v in o.data.vertices:
            w = mw @ v.co
            if name.startswith("Spectrum • black") and w.y < -0.04:          # the word: onto the matte face
                w.y += (OLD_B - 0.0016) - (skin(w.x, w.z) - D_FACE) - 0.0009   # standing 1.2 mm proud
            elif name.startswith("Blue • status"):                           # the LED bar: onto the shell below
                w.z += LED_Z - 0.0205
                w.y = -(skin(w.x, w.z) - D_GLOSS + 0.0003) + (w.y + 0.0525)   # just proud of the frame's floor
            elif w.y > 0.03 and w.z > 0.003:                                   # jack, cable, legends: the back
                w.y -= OLD_B - B
                if name.startswith("Warm white"):                             # the legends sit on the panel floor
                    w.y = skin(-w.x, w.z) - D_PANEL + 0.00008
            elif name.startswith(("Rubber", "Power red", "Nickel")):         # the rest of the cable follows
                w.y -= OLD_B - B
            v.co = inv @ w
    braille(panel_m)
    jack_ring(ring_m)
    underside(plate)
    return body


def underside(plate):
    """the moulded lettering on the base plate and the barcode label in the keyhole channel (tools/labels)."""
    import json, sys
    labels = os.path.join(HERE, "labels")
    if labels not in sys.path:
        sys.path.insert(0, labels)
    if "decal" in sys.modules:
        del sys.modules["decal"]
    import decal as D
    man = json.load(open(os.path.join(labels, "png", "labels.json"), encoding="utf-8"))
    col = bpy.data.collections[COL]
    for name, c, alpha in (("backup-bottom", (0.0, 0.0, 0.0), True), ("backup-label", (KEY_X, 0.0, 0.0013), False)):
        m = man[name]
        w = m["w"] / 1000
        D.decal(col, name, os.path.join(labels, "png", name + ".png"), c, (0, 0, -1), (1, 0, 0), w, w * m["h"] / m["w"],
                radius=0.0, nx=40 if alpha else 8, ny=52 if alpha else 4, lift=0.00008, reach=0.004, rough=0.55,
                alpha=alpha, tol=0.0008, spec=0.5, targets=[plate])


# "Power" in braille (capital sign, p, o, w, e, r), raised dots on the gray panel above its legend
BRAILLE = ((6,), (1, 2, 3, 4), (1, 3, 5), (2, 4, 5, 6), (1, 5), (1, 2, 3, 5))
BR_Z, BR_PITCH, BR_DOT, BR_R = 0.1055, 0.0068, 0.0026, 0.00078


def jack_ring(m, r0=JACK_R + 0.0004, r1=JACK_R + 0.0016, n=64):
    """the red ring printed round the power jack, a hair proud of the gray panel."""
    bm = bmesh.new()
    ring = []
    for r in (r0, r1):
        for lift in (0.00005, 0.00025):
            ring.append([bm.verts.new(to3(1, r * math.cos(2 * math.pi * k / n),
                                          JACK_Z + r * math.sin(2 * math.pi * k / n),
                                          skin(r * math.cos(2 * math.pi * k / n), JACK_Z + r * math.sin(2 * math.pi * k / n)) - D_PANEL + lift))
                         for k in range(n)])
    (ib, it), (ob, ot) = ring[:2], ring[2:]
    for a, b in ((it, ot), (ob, ib), (ot, ob), (ib, it)):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    to_ob(bm, "backup jack ring", m)


def braille(m):
    bm = bmesh.new()
    u0 = -BR_PITCH * (len(BRAILLE) - 1) / 2 - BR_DOT / 2
    for c, dots in enumerate(BRAILLE):
        for d in dots:
            col, row = (d - 1) // 3, (d - 1) % 3
            u = u0 + c * BR_PITCH + col * BR_DOT
            z = BR_Z - row * BR_DOT
            w = skin(u, z) - D_PANEL - 0.0003
            geom = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=BR_R)
            vs = geom["verts"]
            bmesh.ops.scale(bm, vec=(1, 0.75, 1), verts=vs)
            bmesh.ops.translate(bm, vec=Vector(to3(1, u, z, w)), verts=vs)
    for f in bm.faces:
        f.smooth = True
    to_ob(bm, "backup braille", m)


def export(path=OUT):
    bpy.ops.object.select_all(action="DESELECT")
    objs = [o for o in bpy.data.collections[COL].objects if o.type == "MESH" and not o.hide_render]
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=os.path.abspath(path), export_format="GLB", use_selection=True,
                              export_apply=True, export_draco_mesh_compression_enable=True,
                              export_draco_mesh_compression_level=10, export_draco_position_quantization=16,
                              export_draco_normal_quantization=12, export_draco_texcoord_quantization=12)
    print("wrote", os.path.abspath(path))


if __name__ == "__main__" or globals().get("RUN", True):
    build()
    export()
