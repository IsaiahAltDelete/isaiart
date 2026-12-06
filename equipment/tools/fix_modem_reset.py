# Rebuilds the reset button on the DOCSIS 3.1 modem (models/modem.glb) at high resolution.
#
#   blender -b --factory-startup -P equipment/tools/fix_modem_reset.py -- <in.glb> <out.glb>
#   then: npx -y @gltf-transform/cli@4.1.1 optimize out.glb modem.glb --compress meshopt --texture-compress false --palette false
#
# The original button was low-poly: a lumpy red ring, a jagged two-arrow icon and blocky "Reset" lettering.
# Same design, rebuilt smooth: a round pocket in the back panel with a rolled rim, a glossy red ring set
# just below the panel, a slightly dished graphite cap carrying a clean refresh icon, and crisp lettering.
# Blender frame: up +Z, this face of the modem is -Y (outward is -Y).

import bpy, bmesh, math, sys
from mathutils import Vector, Matrix

ARGV = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = ARGV[0], ARGV[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)

CX, CZ = 0.0, 0.038      # centre of the button
S = -0.0784              # the panel's surface
DEEP = 0.0032            # pocket depth
N = 160                  # segments round

def r_of(c): return math.hypot(c.x - CX, c.z - CZ)

# ── take out the old button ──
def strip(obj_name, keep):
    o = bpy.data.objects[obj_name]
    bm = bmesh.new(); bm.from_mesh(o.data)
    M = o.matrix_world
    kill = [f for f in bm.faces if not keep(M @ f.calc_center_median())]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(o.data); bm.free(); o.data.update()
    return len(kill)

print("ring", bpy.data.objects["Reset • subtle surrounding red ring.001"].name)
red_mat = bpy.data.objects["Reset • subtle surrounding red ring.001"].data.materials[0]
bpy.data.objects.remove(bpy.data.objects["Reset • subtle surrounding red ring.001"])
inside = lambda c: r_of(c) < 0.0097 and S - 0.0002 < c.y < S + DEEP + 0.0004   # only the pocket, not the modem behind it
print("cavity", strip("Battery • auxiliary cavity.001", lambda c: not inside(c)))
print("lid", strip("Bottom inset lid.001", lambda c: not inside(c)))
print("fascia", strip("Front • continuous smoked fascia.001", lambda c: not (r_of(c) < 0.0096 and S + 0.0002 < c.y < S + DEEP + 0.0004)))
legend = bpy.data.objects["Cable • white dielectric insert.001"]
legend_mat = legend.data.materials[0]
print("legends", strip(legend.name, lambda c: not ((r_of(c) < 0.0075 and c.y < -0.0770) or
                                                   (abs(c.x) < 0.0035 and 0.0240 < c.z < 0.0272 and c.y < -0.0780))))
graphite = bpy.data.objects["Bottom inset lid.001"].data.materials[0]
black = bpy.data.objects["Battery • auxiliary cavity.001"].data.materials[0]

# ── helpers ──
def P(r, a, y):
    return Vector((CX + r * math.cos(a), y, CZ + r * math.sin(a)))

def lathe(profile, n=N, cap_center=None):
    """Revolve (r, y) points about the button axis; cap_center closes the inner end with a fan."""
    bm = bmesh.new()
    rings = [[bm.verts.new(P(r, 2 * math.pi * k / n, y)) for k in range(n)] for r, y in profile]
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            j = (k + 1) % n
            bm.faces.new([a[k], a[j], b[j], b[k]]).smooth = True
    if cap_center is not None:
        c = bm.verts.new(P(0, 0, cap_center))
        last = rings[-1]
        for k in range(n):
            bm.faces.new([last[k], last[(k + 1) % n], c]).smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def arc(r0, r1, steps, y_of_r):
    return [(r0 + (r1 - r0) * k / steps, y_of_r(r0 + (r1 - r0) * k / steps)) for k in range(steps + 1)]

def quarter(cr, cy, rad, a0, a1, steps=8):
    """Points on a circle in the (r, y) plane from angle a0 to a1 (degrees)."""
    return [(cr + rad * math.cos(math.radians(a0 + (a1 - a0) * k / steps)), cy + rad * math.sin(math.radians(a0 + (a1 - a0) * k / steps))) for k in range(steps + 1)]

made = []
def emit(name, bm, mat):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); made.append(ob)
    return ob

# the pocket: a rolled lip from the panel into a straight wall, down to a flat floor
RW = 0.0088            # the wall; the rolled lip meets the panel's hole at r 9.4 mm
lip = quarter(RW + 0.0006, S + 0.0006, 0.0006, 270, 180, 10)       # from the panel, rolling in and down
pocket = [(RW + 0.0016, S)] + lip + [(RW, S + DEEP), (RW - 0.0004, S + DEEP)]
emit("Reset • pocket", lathe(pocket, cap_center=S + DEEP), black)

# the red ring: a rounded band set just under the panel
R0, R1 = 0.0075, 0.0084
ring_top = S + 0.00035
band = [(R1, S + DEEP - 0.0004)] + quarter(R1 - 0.0003, ring_top + 0.0003, 0.0003, 0, -90, 6) \
     + quarter(R0 + 0.0003, ring_top + 0.0003, 0.0003, -90, -180, 6) + [(R0, S + DEEP - 0.0004)]
emit("Reset • red ring", lathe(band), red_mat)

# the cap: rounded edge, a very slight dish
RC = 0.0070
cap_y = S + 0.0009
edge = quarter(RC - 0.0006, cap_y + 0.0006, 0.0006, 0, -90, 8)
dish = [(r, cap_y + 0.00018 * (1 - (r / (RC - 0.0006)) ** 2)) for r in [(RC - 0.0006) * (1 - k / 10) for k in range(1, 10)]]
cap = [(RC, S + DEEP - 0.0003)] + edge + dish
emit("Reset • button cap", lathe(cap, cap_center=cap_y + 0.00018), graphite)

# ── the refresh icon: two arcs with arrowheads, printed on the cap ──
def cap_surface_y(r):
    return cap_y + 0.00018 * (1 - min(1, (r / (RC - 0.0006))) ** 2) - 0.00004

bm = bmesh.new()
RA, WA = 0.0031, 0.00052
def strip_arc(a0, a1, steps=40):
    inner, outer = [], []
    for k in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * k / steps)
        inner.append(bm.verts.new(P(RA - WA / 2, a, cap_surface_y(RA - WA / 2))))
        outer.append(bm.verts.new(P(RA + WA / 2, a, cap_surface_y(RA + WA / 2))))
    for k in range(steps):
        bm.faces.new([inner[k], inner[k + 1], outer[k + 1], outer[k]])
def head(a_deg, direction):
    """Arrowhead at angle a_deg on the arc, pointing along the arc in `direction` (+1 counter-clockwise)."""
    a = math.radians(a_deg)
    c = P(RA, a, 0); c.y = 0
    t = Vector((-math.sin(a), 0, math.cos(a))) * direction     # tangent
    n = Vector((math.cos(a), 0, math.sin(a)))                  # radial
    L, Wh = 0.0014, 0.0011
    pts = [c + t * L, c + n * Wh - t * 0.0001, c - n * Wh - t * 0.0001]
    vs = [bm.verts.new(Vector((p.x, cap_surface_y(r_of(p)), p.z))) for p in pts]
    bm.faces.new(vs)
# two arcs, 180 degrees apart; each runs clockwise to its arrowhead, which points on round counter-clockwise
strip_arc(18, 128); head(128, +1)
strip_arc(198, 308); head(308, +1)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:
    if f.normal.y > 0: f.normal_flip()
emit("Reset • icon", bm, legend_mat)

# ── "Reset" under the pocket, crisp ──
FONT = bpy.data.fonts.load("C:/Windows/Fonts/arial.ttf", check_existing=True)
cu = bpy.data.curves.new("t", "FONT"); cu.body = "Reset"; cu.font = FONT
cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.size = 1.0; cu.resolution_u = 12; cu.extrude = 0.0
ob = bpy.data.objects.new("t", cu); bpy.context.scene.collection.objects.link(ob)
me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
bpy.data.objects.remove(ob)
xs = [v.co.x for v in me.vertices]
size = 0.0047 / (max(xs) - min(xs))
# text's XY onto world (x, z), facing -y
R = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0))).to_4x4()
me.transform(Matrix.Translation((CX, S - 0.00008, 0.0256)) @ R @ Matrix.Scale(size, 4))
bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:
    if f.normal.y > 0: f.normal_flip()
emit("Reset • legend", bm, legend_mat)

# ── export everything ──
bpy.ops.object.select_all(action="DESELECT")
for o in bpy.context.scene.objects:
    if o.type == "MESH": o.select_set(True)
bpy.context.view_layer.objects.active = made[0]
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_cameras=False, export_lights=False,
                          export_apply=True, export_image_format="AUTO")
print("wrote", OUT)
