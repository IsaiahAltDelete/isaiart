# Small geometry fixes made in the same pass as the labels (Blender side, via the Blender MCP).
#
# The tower routers' rear bay had its ports standing on posts in front of a floor 12 mm deep, with
# open slots round the label plate. These helpers rebuild that rear as one continuous dark panel:
#
#   Surface        the panel's shape: a sampled profile across the back plus a lean-back toward the
#                  bottom, y = P(x) + T(z)
#   panel()        the panel itself, `thickness` deep, with the port openings cut through it
#   seat()         turns and moves a port (frame, jack, contacts, rings) as one rigid part so its face
#                  lies in the panel, whatever it was before; running it twice changes nothing
#   conform()      lays thin printed or moulded marks (legends, colour bars, tactile ridges) onto the panel
#   delete_faces() strips old geometry the panel replaces
#
# Coordinates are Blender's: up +Z, the back faces +Y. Every function is safe to run again on a model
# it has already fixed (the GLB round-trips through this pass whenever labels are re-applied).

import bpy, bmesh, math
from mathutils import Vector, Matrix

ADDED = "added_by_labels"   # custom property on objects this pass creates (export() lets them through)
LABEL = "Label • "


class Surface:
    """y = P(x) + T(z). prof: (x, y) samples, mirrored to -x when mirror; linear in between, extended
    past the ends. T leans the panel back below z_k: slope `lean` (dy/dz), eased in over `ease`."""

    def __init__(self, prof, z_k=None, lean=0.0, ease=0.02, mirror=True):
        pts = list(prof) + ([(-x, y) for x, y in prof if x > 0] if mirror else [])
        self.pts = sorted(pts)
        self.z_k, self.lean, self.ease = z_k, lean, ease

    def P(self, x):
        p = self.pts
        if x <= p[0][0]:
            (x0, y0), (x1, y1) = p[0], p[1]
        elif x >= p[-1][0]:
            (x0, y0), (x1, y1) = p[-2], p[-1]
        else:
            for (x0, y0), (x1, y1) in zip(p, p[1:]):
                if x0 <= x <= x1:
                    break
        return y0 + (y1 - y0) * (x - x0) / (x1 - x0)

    def T(self, z):
        if self.z_k is None or z >= self.z_k:
            return 0.0
        d, b = self.z_k - z, self.ease
        return -self.lean * (d * d / (2 * b) if d < b else d - b / 2)

    def __call__(self, x, z):
        return self.P(x) + self.T(z)


def _meshes(col, objs=None, skip=()):
    for o in col.all_objects:
        if o.type != "MESH" or o.name.startswith(LABEL) or o.get(ADDED):
            continue
        if objs and not any(k in o.name for k in objs):
            continue
        if any(k in o.name for k in skip):
            continue
        yield o


def _inside(w, lo, hi):
    return lo[0] <= w.x <= hi[0] and lo[1] <= w.y <= hi[1] and lo[2] <= w.z <= hi[2]


def _mat(o, p):
    s = o.material_slots[p.material_index] if p.material_index < len(o.material_slots) else None
    return s.material.name if s and s.material else ""


def faces_in(col, lo, hi, objs=None, skip=(), mats=None, outside=(), min_span=None):
    """{object: [polygon index]} for faces lying wholly inside the world box lo..hi and wholly outside
    every box in `outside`. mats: only faces whose material name contains one of these.
    min_span: only faces at least this long in some axis (slivers)."""
    sel = {}
    for o in _meshes(col, objs, skip):
        mw = o.matrix_world
        W = [mw @ v.co for v in o.data.vertices]
        got = []
        for p in o.data.polygons:
            ws = [W[i] for i in p.vertices]
            if not all(_inside(w, lo, hi) for w in ws):
                continue
            if any(all(_inside(w, a, b) for w in ws) for a, b in outside):
                continue
            if mats and not any(k in _mat(o, p) for k in mats):
                continue
            if min_span and max(max(w[k] for w in ws) - min(w[k] for w in ws) for k in range(3)) < min_span:
                continue
            got.append(p.index)
        if got:
            sel[o] = got
    return sel


def delete_faces(sel):
    n = 0
    for o, polys in sel.items():
        bm = bmesh.new(); bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        kill = [bm.faces[i] for i in polys]
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bm.to_mesh(o.data); o.data.update(); bm.free()
        n += len(polys)
    return n


def _single_user(o):
    if o.data.users > 1:
        name = o.data.name
        o.data = o.data.copy()
        o.data.name = name  # the shared mesh keeps a suffixed copy; export only checks object names
    return o


def _move(sel, fn):
    """Apply fn(world point) -> world point to every vertex of the selected faces."""
    for o, polys in sel.items():
        _single_user(o)
        me, mw = o.data, o.matrix_world
        mi = mw.inverted()
        vs = {i for p in polys for i in me.polygons[p].vertices}
        for i in vs:
            me.vertices[i].co = mi @ fn(mw @ me.vertices[i].co)
        me.update()


def _front(sel, mats, facing=Vector((0, 1, 0))):
    """The front face of a port's frame or ring: the faces in `mats` parallel to its main facing
    direction and within 0.25 mm of the frontmost of them (a frame's recessed inner steps face the same
    way and are left out). Returns their area-weighted normal, centroid and x/z bounds."""
    faces = []
    for o, polys in sel.items():
        mw = o.matrix_world
        rot = mw.to_3x3().inverted().transposed()
        for pi in polys:
            p = o.data.polygons[pi]
            if any(k in _mat(o, p) for k in mats) and p.area > 0:
                faces.append(((rot @ p.normal).normalized(), mw @ p.center, p.area,
                              [mw @ o.data.vertices[i].co for i in p.vertices]))
    def mean_normal(fs):
        n = Vector()
        for nw, c, a, ws in fs:
            n += nw * a
        return n.normalized() if n.length else None
    n = mean_normal([f for f in faces if f[0].dot(facing) >= 0.9])
    if n is None:
        return None
    par = [f for f in faces if f[0].dot(n) >= 0.985]          # parallel to it, within 10 degrees
    dmax = max(f[1].dot(n) for f in par)
    front = [f for f in par if f[1].dot(n) >= dmax - 0.00025]
    n = mean_normal(front)
    a_sum = sum(f[2] for f in front)
    c = sum((f[1] * f[2] for f in front), Vector()) / a_sum
    xs = [w.x for f in front for w in f[3]]; zs = [w.z for f in front for w in f[3]]
    return n, c, (min(xs), max(xs)), (min(zs), max(zs))


def seat(col, surf, lo, hi, mats, lift=0.0, skip=(), objs=None):
    """Turn and move everything inside lo..hi as one part so the front faces in `mats` (the port's frame or
    ring) lie on the chord plane of `surf` across their footprint, `lift` in front of it."""
    sel = faces_in(col, lo, hi, objs=objs, skip=skip)
    f = _front(sel, mats)
    if f is None:
        return {"error": "no front faces", "box": (lo, hi)}
    n0, piv, (x0, x1), (z0, z1) = f
    pz, px = (z0 + z1) / 2, (x0 + x1) / 2
    b = (surf(x1, pz) - surf(x0, pz)) / (x1 - x0)
    c = (surf(px, z1) - surf(px, z0)) / (z1 - z0)
    n1 = Vector((-b, 1.0, -c)).normalized()
    R = n0.rotation_difference(n1).to_matrix().to_4x4()
    M = Matrix.Translation(piv) @ R @ Matrix.Translation(-piv)
    # the chord plane through the footprint's side edges, at the pivot
    target = (surf(x0, pz) + surf(x1, pz)) / 2 + b * (piv.x - px) + c * (piv.z - pz) + lift
    dy = target - piv.y
    M = Matrix.Translation((0, dy, 0)) @ M
    _move(sel, lambda w: M @ w)
    turn = math.degrees(n0.angle(n1))
    return {"faces": sum(len(v) for v in sel.values()), "turn_deg": round(turn, 2), "dy_mm": round(dy * 1000, 2),
            "footprint": [round(v, 4) for v in (x0, x1, z0, z1)]}


def footprint(col, lo, hi, mats, skip=()):
    """x/z bounds of the faces in `mats` inside lo..hi (where a port's opening goes)."""
    xs, zs = [], []
    for o, polys in faces_in(col, lo, hi, mats=mats, skip=skip).items():
        mw = o.matrix_world
        for pi in polys:
            for i in o.data.polygons[pi].vertices:
                w = mw @ o.data.vertices[i].co
                xs.append(w.x); zs.append(w.z)
    return (min(xs), max(xs), min(zs), max(zs)) if xs else None


def _clusters(sel, gap):
    """Group the selected faces into pieces whose bounding boxes come within `gap` of each other."""
    items = []
    for o, polys in sel.items():
        mw = o.matrix_world
        for pi in polys:
            ws = [mw @ o.data.vertices[i].co for i in o.data.polygons[pi].vertices]
            items.append((o, pi, [min(w[k] for w in ws) for k in range(3)], [max(w[k] for w in ws) for k in range(3)]))
    parent = list(range(len(items)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    order = sorted(range(len(items)), key=lambda i: items[i][2][0])
    for a_i, a in enumerate(order):
        A = items[a]
        for b in order[a_i + 1:]:
            B = items[b]
            if B[2][0] > A[3][0] + gap:
                break
            if all(B[2][k] <= A[3][k] + gap and B[3][k] >= A[2][k] - gap for k in (1, 2)):
                parent[find(a)] = find(b)
    groups = {}
    for i, it in enumerate(items):
        groups.setdefault(find(i), {}).setdefault(it[0], []).append(it[1])
    return list(groups.values())


def _lsq_plane(pts):
    """Least-squares r = a + b x + c z through (x, z, r) points."""
    import numpy as np
    A = np.array([[1.0, x, z] for x, z, _ in pts]); r = np.array([r for _, _, r in pts])
    sol, *_ = np.linalg.lstsq(A, r, rcond=None)
    return sol


def conform(col, surf, lo, hi, lift, mats=None, objs=None, skip=(), outside=(), gap=0.0006):
    """Lay each thin piece (a legend line, a colour bar, a ridge) found inside lo..hi onto `surf`: the
    plane its front sits on (measured against the panel's profile) is mapped onto the panel, `lift` in
    front, keeping the piece's own relief."""
    sel = faces_in(col, lo, hi, objs=objs, skip=skip, mats=mats, outside=outside)
    out = []
    for piece in _clusters(sel, gap):
        pts = []
        for o, polys in piece.items():
            mw = o.matrix_world
            for i in {i for p in polys for i in o.data.polygons[p].vertices}:
                w = mw @ o.data.vertices[i].co
                pts.append((w.x, w.z, w.y - surf.P(w.x)))
        a, b, c = _lsq_plane(pts)
        front = [p for p in pts if p[2] >= a + b * p[0] + c * p[1] - 1e-7]
        if len(front) >= 3:
            a, b, c = _lsq_plane(front)
        top = max(p[2] - (a + b * p[0] + c * p[1]) for p in pts)
        def fn(w, a=a, b=b, c=c, top=top):
            carrier = surf.P(w.x) + a + b * w.x + c * w.z + top
            return Vector((w.x, w.y + surf(w.x, w.z) + lift - carrier, w.z))
        _move(piece, fn)
        xs = [p[0] for p in pts]; zs = [p[1] for p in pts]
        out.append([round(min(xs) * 1000, 1), round(max(xs) * 1000, 1), round(min(zs) * 1000, 1), round(max(zs) * 1000, 1)])
    return out


def _cutter(col, kind, a, b, y0=0.0, y1=0.07, segs=48):
    """A box (a = (x0, z0), b = (x1, z1)) or a cylinder (a = (cx, cz), b = radius) along Y."""
    bm = bmesh.new()
    if kind == "box":
        (x0, z0), (x1, z1) = a, b
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co = Vector((x0 if v.co.x < 0 else x1, y0 if v.co.y < 0 else y1, z0 if v.co.z < 0 else z1))
    else:
        (cx, cz), r = a, b
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=y1 - y0)
        for v in bm.verts:   # a quarter turn about X (a swap of y and z alone would turn it inside out)
            v.co = Vector((cx + v.co.x, (y0 + y1) / 2 + v.co.z, cz - v.co.y))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("cutter")
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new("cutter", me)
    col.objects.link(ob)
    return ob


def panel(col, name, surf, x0, x1, z0, z1, holes, material, thickness=0.0015, dx=0.0008, dz=0.002):
    """The panel: surf over x0..x1, z0..z1, `thickness` deep behind its face, smooth-shaded with sharp
    edges. holes: [("box", (x0, z0), (x1, z1)) | ("circle", (cx, cz), r)] cut right through it."""
    # this collection's old panel goes; another device's keeps its data under a parked name, so the
    # new one gets the exact name (the GLB node and mesh are called `name`)
    for o in list(bpy.data.objects):
        if o.name == name or o.name.startswith(name + "."):
            if o.name in col.all_objects:
                me_old = o.data
                bpy.data.objects.remove(o)
                if me_old.users == 0:
                    bpy.data.meshes.remove(me_old)
            elif o.name == name:
                o.name = name + "~old"
    stale = bpy.data.meshes.get(name)
    if stale is not None:
        stale.name = name + "~old"
    nx, nz = max(1, round((x1 - x0) / dx)), max(1, round((z1 - z0) / dz))
    bm = bmesh.new()
    grid = [[bm.verts.new((x0 + i * (x1 - x0) / nx, 0, z0 + j * (z1 - z0) / nz)) for i in range(nx + 1)] for j in range(nz + 1)]
    for row in grid:
        for v in row:
            v.co.y = surf(v.co.x, v.co.z)
    for j in range(nz):
        for i in range(nx):
            f = bm.faces.new((grid[j][i], grid[j + 1][i], grid[j + 1][i + 1], grid[j][i + 1]))
            f.normal_update()
            if f.normal.y < 0:   # face the viewer behind the device; solidify then grows inward
                f.normal_flip()
    me = _fresh_mesh(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(material)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    sol = ob.modifiers.new("solid", "SOLIDIFY")
    sol.thickness, sol.offset = thickness, -1.0
    cutters = []
    for kind, a, b in holes:
        c = _cutter(col, kind, a, b)
        cutters.append(c)
        m = ob.modifiers.new("hole", "BOOLEAN")
        m.operation, m.solver, m.object = "DIFFERENCE", "EXACT", c
    dg = bpy.context.evaluated_depsgraph_get()
    baked = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    old = ob.data
    ob.data = baked
    bpy.data.meshes.remove(old)
    baked.name = name
    for c in cutters:
        cm = c.data
        bpy.data.objects.remove(c)
        bpy.data.meshes.remove(cm)
    baked.shade_smooth()
    baked.set_sharp_from_angle(angle=math.radians(35))
    ob[ADDED] = 1
    return {"name": ob.name, "verts": len(baked.vertices), "faces": len(baked.polygons)}


# --- the Invincible tower (CBE1V1K router, SBE1V1K WiFi 7 router, EBE1V1K extender) ----------------

# the label plate's profile across the back at z 0.13 (measured on the router), its edges rolled off
# under the bay's glossy surround
TOWER_PROFILE = [(0.0, 0.0382), (0.003, 0.03811), (0.006, 0.0380), (0.009, 0.03789), (0.012, 0.03756),
                 (0.015, 0.03717), (0.018, 0.03677), (0.021, 0.03626), (0.024, 0.03553), (0.027, 0.03474),
                 (0.030, 0.03390), (0.0335, 0.03285)]
PANEL = "Rear • port panel"


def _probe_y(col, x, z, skip=()):
    """y of the first surface met looking from behind the device at (x, z), labels left out."""
    best = None
    for o in col.all_objects:
        if o.type != "MESH" or o.name.startswith(LABEL) or any(k in o.name for k in skip):
            continue
        mi = o.matrix_world.inverted()
        ok, loc, nor, idx = o.ray_cast(mi @ Vector((x, 0.2, z)), (mi.to_3x3() @ Vector((0, -1, 0))).normalized())
        if ok:
            y = (o.matrix_world @ loc).y
            best = y if best is None else max(best, y)
    return best


def _material(col, name):
    """The collection's own material called `name`, or `name.NNN` where the GLB itself carries a
    suffix (the extender's do). Other devices' imports may hold copies under the same names."""
    found = {}
    for o in col.all_objects:
        if o.get(ADDED) or o.name.startswith(LABEL):
            continue
        for s in getattr(o, "material_slots", []):
            m = s.material
            if m and (m.name == name or (m.name.startswith(name + ".") and m.name[len(name) + 1:].isdigit())):
                found[m.name] = m
    if not found:
        raise KeyError(f"no material {name!r} in {col.name}")
    return found.get(name) or found[sorted(found)[0]]


def tower_rear(col, ports, rounds, plate=dict(objs=["CBE1V1K"]), keep_plate=False,
               panel_mat="Socket & vent darkness", frame_mat="Piano black", rim_mat="Graphite • molded rims",
               lean=0.026, extra=(), marks=None, plate_bottom=None):
    """ports: [(x0, x1, z0, z1)] boxes round each RJ45 (frame outer bounds, with margin).
    rounds: [(cx, cz, r, lift)] power jack / reset button rings. extra: more conform() calls as dicts.
    plate: faces_in() filters for the label plate at the top of the bay. Without keep_plate the plate
    becomes part of the panel; with it (the extender's blue plate) the panel runs 0.4 mm behind it.
    The towers differ only in how far their back stands out, measured off the plate (or the panel,
    when this has run before) at x 0, z 0.13."""
    off = _probe_y(col, 0.0, 0.13, skip=("continuous",)) - TOWER_PROFILE[0][1]
    off = round(off * 10000) / 10000   # 0.1 mm steps: the same answer every run
    if keep_plate:
        off -= 0.0004
    surf = Surface([(x, y + off) for x, y in TOWER_PROFILE], z_k=0.116, lean=lean, ease=0.02)
    log = {"offset_mm": round(off * 1000, 2)}
    skip = ("continuous", PANEL)
    y0, y1 = 0.0262 + off, 0.046 + off   # in front of the bay floor
    if not keep_plate:
        # the old label plate (a single surface with slots round it) becomes part of the new panel
        log["plate"] = delete_faces(faces_in(col, (-0.0345, 0.030 + off, 0.1158), (0.0345, y1, 0.1625), **plate))
    # a stray sliver triangle running up from the reset ring
    log["slivers"] = delete_faces(faces_in(col, (-0.0345, y0, 0.02), (0.0345, y1, 0.117),
                                           objs=["tactile"], min_span=0.015))
    boxes = []
    seats = []
    for (x0, x1, z0, z1) in ports:
        lo, hi = (x0, y0, z0), (x1, y1, z1)
        boxes.append((lo, hi))
        seats.append(seat(col, surf, lo, hi, [frame_mat], lift=-0.0001, skip=skip))
    for (cx, cz, r, lift) in rounds:
        lo, hi = (cx - r, y0, cz - r), (cx + r, y1, cz + r)
        boxes.append((lo, hi))
        seats.append(seat(col, surf, lo, hi, [rim_mat], lift=lift, skip=skip))
    log["seats"] = seats
    # printed legends and numbers outside the rings (the reset arrows ride with the button); colour bars;
    # tactile ridges
    bay_lo, bay_hi = (-0.0345, y0, 0.0225), (0.0345, y1, 0.1158)
    if marks is not None:
        log["marks"] = bay_marks(col, surf, bay_lo, bay_hi, **marks)
    log["legends"] = conform(col, surf, bay_lo, bay_hi, 0.00012, mats=["Warm white"], skip=skip, outside=boxes)
    for e in extra:
        log.setdefault("extra", []).append(conform(col, surf, bay_lo, bay_hi, skip=skip, outside=boxes, **e))
    # openings: each frame's footprint plus a hairline, each ring's radius plus the same
    holes = []
    for (lo, hi) in boxes[:len(ports)]:
        fx0, fx1, fz0, fz1 = footprint(col, lo, hi, [frame_mat], skip=skip)
        holes.append(("box", (fx0 - 0.00015, fz0 - 0.00015), (fx1 + 0.00015, fz1 + 0.00015)))
    for (lo, hi) in boxes[len(ports):]:
        fx0, fx1, fz0, fz1 = footprint(col, lo, hi, [rim_mat], skip=skip)
        holes.append(("circle", ((fx0 + fx1) / 2, (fz0 + fz1) / 2), max(fx1 - fx0, fz1 - fz0) / 2 + 0.00015))
    log["holes"] = [(k, [round(v, 4) for v in a], [round(v, 4) for v in b] if isinstance(b, tuple) else round(b, 4))
                    for k, a, b in holes]
    log["panel"] = panel(col, PANEL, surf, -0.0333, 0.0333, 0.0235, 0.1610, holes, _material(col, panel_mat))
    if plate_bottom is not None:
        log["plate_drop"] = drop_plate(col, surf, plate_bottom)
    log["tuck"] = tuck_panel_bottom(col)
    return log


def tuck_panel_bottom(col, z_top=0.030, z_bot=0.0235, depth=0.0006):
    """The new panel's bottom edge ran within 0.05 mm of the bay surround's lower lip, so near the
    centre the two traded places along a wavy line (a lumpy bay outline). Its lowest 6.5 mm leans back
    up to 0.6 mm, so the lip's own rounded top edge is the outline everywhere."""
    o = bpy.data.objects.get(PANEL)
    if o is None or o.name not in col.all_objects:
        return "no panel"
    mw = o.matrix_world; mi = mw.inverted()
    n = 0
    for v in o.data.vertices:
        w = mw @ v.co
        if w.z < z_top:
            t = min(1.0, (z_top - w.z) / (z_top - z_bot))
            v.co = mi @ Vector((w.x, w.y - depth * t, w.z)); n += 1
    o.data.update()
    return n


def drop_plate(col, surf, bottom, objs=("keyed recessed jack",), mat="blue"):
    """The extender's blue label plate ended 18 mm above the Reset / Ethernet 1G legends, leaving a band
    of bare black bay the EBE1V1K drawing doesn't have (its plate stops just over the legends). The
    plate's lower half is moved down to `bottom`: the rounded bottom corners keep their shape, the
    straight sides stretch, and the moved points follow the panel's lean."""
    for o in col.all_objects:
        if o.type != "MESH" or not any(k in o.name for k in objs):
            continue
        mats = [sl.material.name if sl.material else "" for sl in o.material_slots]
        for fs, lo, hi in _face_islands(o):
            if hi[0] - lo[0] < 0.05 or lo[2] < 0.105 or mat not in mats[o.data.polygons[fs[0]].material_index]:
                continue
            mid, dz = (lo[2] + hi[2]) / 2, bottom - lo[2]
            mw = o.matrix_world; mi = mw.inverted()
            vs = {i for f in fs for i in o.data.polygons[f].vertices}
            n = 0
            for i in vs:
                w = mw @ o.data.vertices[i].co
                if w.z < mid:
                    z = w.z + dz
                    o.data.vertices[i].co = mi @ Vector((w.x, w.y + surf.T(z) - surf.T(w.z), z))
                    n += 1
            o.data.update()
            return {"was_mm": [round(lo[2] * 1000, 2), round(hi[2] * 1000, 2)], "bottom_mm": round(bottom * 1000, 2), "moved": n}
    return "no plate"


def _pieces(col, lo, hi, gap=0.0003, **kw):
    out = []
    for piece in _clusters(faces_in(col, lo, hi, **kw), gap):
        pts = [o.matrix_world @ o.data.vertices[i].co for o, polys in piece.items()
               for p in polys for i in o.data.polygons[p].vertices]
        out.append((piece, [min(w[k] for w in pts) for k in range(3)], [max(w[k] for w in pts) for k in range(3)]))
    return out


def _shift(piece, dx):
    _move(piece, lambda w, dx=dx: Vector((w.x + dx, w.y, w.z)))


def bay_marks(col, surf, lo, hi, numbers=("3", "2", "1"), left_number=None, ten_g_ridges=2, edge=0.0254,
              ridge_w=0.0034, bar_x=0.0296, cap=0.0017, above=0.0007, lift=0.00012,
              font="C:/Windows/Fonts/seguisb.ttf"):
    """The tactile marks round the ports, laid out as on the SBE1V1K photo and the EBE1V1K drawing: each
    jack's ridge capsules right beside its frame (0.8 mm off), its port number printed over the ridge,
    and one colour line outside the 10G jack's ridges (the model had two lines with the ridges across
    them, 3 mm out). numbers: the right column top to bottom; left_number: the 10G jack's, if it has
    one (the extender's 10G port is Ethernet 1). ten_g_ridges: 2 for an Internet port, 1 for Ethernet.
    Runs before tower_rear's conform calls, which then lay every moved piece onto the panel."""
    log = {}
    # every piece is found before anything moves or goes: deleting faces renumbers an object's polygons
    ridges = [r for r in _pieces(col, lo, hi, mats=["Slate gray"])
              if abs(r[1][0] + r[2][0]) / 2 > 0.026 and 0.0015 < r[2][0] - r[1][0] < 0.0055 and r[2][2] - r[1][2] < 0.0015]
    bars = sorted([r for r in _pieces(col, lo, hi, mats=["blue", "yellow"])
                   if r[1][0] > 0.025 and r[2][0] - r[1][0] < 0.001 and r[2][2] - r[1][2] > 0.008], key=lambda r: r[1][0])
    red = [r for r in _pieces(col, lo, hi, objs=["red tactile"]) if r[1][0] > 0.025]
    old = [r for r in _pieces(col, lo, hi, mats=["Warm white"])
           if abs(r[1][0] + r[2][0]) / 2 > 0.026 and r[2][0] - r[1][0] < 0.0013 and r[2][2] - r[1][2] < 0.0017]
    right = sorted([r for r in ridges if r[1][0] < 0], key=lambda r: -r[1][2])
    left = sorted([r for r in ridges if r[1][0] > 0], key=lambda r: -r[1][2])
    gone = []
    if ten_g_ridges == 1 and len(left) == 2:
        gone.append(left[0][0]); left = left[1:]
    placed = []
    for pc, a, b in right + left:
        # inner edge `edge` off the centre line, at most `ridge_w` long (the photo's capsules are about a
        # third of the jack's width)
        side = -1 if a[0] < 0 else 1
        inner = b[0] if side < 0 else a[0]
        k = min(1.0, ridge_w / (b[0] - a[0]))
        _move(pc, lambda w, inner=inner, side=side, k=k: Vector((side * edge + (w.x - inner) * k, w.y, w.z)))
        x0, x1 = sorted((side * edge, side * edge + side * (b[0] - a[0]) * k))
        placed.append((x0, x1, a[2], b[2], "R" if side < 0 else "L"))
    log["ridges"] = [[round(v * 1000, 1) for v in p[:4]] for p in placed]
    # one colour line outside the 10G jack's ridges, and the power stripe lined up under it
    gone += [pc for pc, a, b in bars[:-1]]
    bar_x = max([bar_x] + [p[1] + 0.0016 for p in placed if p[4] == "L"])   # clear of the ridges
    for pc, a, b in bars[-1:] + red:
        _shift(pc, bar_x - (a[0] + b[0]) / 2)
    log["bars"] = len(bars)
    # port numbers: the model's are deleted and set again, in one face, over each ridge
    mat = None
    for pc, a, b in old:
        o, polys = next(iter(pc.items()))
        mat = o.material_slots[o.data.polygons[polys[0]].material_index].material
        gone.append(pc)
    merged = {}
    for pc in gone:
        for o, polys in pc.items():
            merged.setdefault(o, []).extend(polys)
    delete_faces(merged)
    log["old_numbers"] = len(old)
    if mat is None:
        return log
    want = list(zip(numbers, [p for p in placed if p[4] == "R"]))
    if left_number:
        want += [(left_number, p) for p in placed if p[4] == "L"][:1]
    fnt = bpy.data.fonts.load(font, check_existing=True)
    bm = bmesh.new()
    for txt, (x0, x1, z0, z1, side) in want:
        cu = bpy.data.curves.new("port number", "FONT")
        cu.body, cu.font, cu.size = txt, fnt, cap / 0.7
        cu.align_x, cu.align_y = "CENTER", "BOTTOM_BASELINE"
        tmp = bpy.data.objects.new("port number", cu)
        col.objects.link(tmp)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        bpy.data.objects.remove(tmp); bpy.data.curves.remove(cu)
        cx, zb = (x0 + x1) / 2, z1 + above
        vmap = {}
        for v in me.vertices:
            # text x runs to the viewer's right, which on the back is -x; text y is up
            x, z = cx - v.co.x, zb + v.co.y
            vmap[v.index] = bm.verts.new((x, surf(x, z) + lift, z))
        for p in me.polygons:
            bm.faces.new([vmap[i] for i in p.vertices])
        bpy.data.meshes.remove(me)
    name = "Rear • port numbers"
    me = _fresh_mesh(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    ob[ADDED] = True
    log["numbers"] = [t for t, _ in want]
    return log


def _text_mesh(col, text, fnt, size):
    cu = bpy.data.curves.new("legend", "FONT")
    cu.body, cu.font, cu.size = text, fnt, size
    cu.align_x, cu.align_y = "CENTER", "BOTTOM_BASELINE"
    tmp = bpy.data.objects.new("legend", cu)
    col.objects.link(tmp)
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp); bpy.data.curves.remove(cu)
    return me


def relegend(col, rows, mats=("printed legends",), font="C:/Windows/Fonts/seguisb.ttf",
             lift=0.00012, name="Rear • legends"):
    """Set a device's printed legends again as flat text in one face. rows: [(text, lo, hi, cap)] with
    lo/hi a world box (m) round one printed word or line: its faces in `mats` are deleted, and `text`
    is set centred on the old print's x, on its baseline (its lowest point), with capitals `cap` tall
    (None keeps the old height; with lower case, ascenders stand a little taller). The text lies `lift` off the first surface behind it, looking from
    the back (+y). Runs after everything that moves the rear (tower_rear's conform calls)."""
    from mathutils.bvhtree import BVHTree
    found, mat = [], None
    for text, lo, hi, cap in rows:
        sel = faces_in(col, lo, hi, mats=list(mats))
        ws = [o.matrix_world @ o.data.vertices[i].co for o, polys in sel.items()
              for p in polys for i in o.data.polygons[p].vertices]
        if not ws:
            found.append(None)
            continue
        if mat is None:
            o, polys = next(iter(sel.items()))
            mat = o.material_slots[o.data.polygons[polys[0]].material_index].material
        x0, x1 = min(w.x for w in ws), max(w.x for w in ws)
        z0, z1 = min(w.z for w in ws), max(w.z for w in ws)
        found.append((sel, (x0 + x1) / 2, z0, cap or (z1 - z0)))
    # every word is measured before any is deleted: deleting renumbers an object's polygons
    merged = {}
    for f in found:
        if f:
            for o, polys in f[0].items():
                merged.setdefault(o, set()).update(polys)
    delete_faces({o: sorted(p) for o, p in merged.items()})
    if mat is None:
        return dict(rows=0)
    # the surface behind: everything but labels and the legends themselves
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for o in col.all_objects:
        if o.type != "MESH" or o.name.startswith(LABEL) or o.name == name:
            continue
        me = o.evaluated_get(dg).to_mesh(); base = len(verts); mw = o.matrix_world
        verts += [mw @ v.co for v in me.vertices]
        polys += [[base + i for i in p.vertices] for p in me.polygons
                  if not any(k in _mat(o, p) for k in mats)]
        o.evaluated_get(dg).to_mesh_clear()
    tree = BVHTree.FromPolygons(verts, polys)

    def surf(x, z):
        hit = tree.ray_cast(Vector((x, 0.2, z)), Vector((0, -1, 0)))
        return hit[0].y if hit[0] is not None else None

    fnt = bpy.data.fonts.load(font, check_existing=True)
    # Blender's text size is not the cap height: measure an H set at size 1
    me = _text_mesh(col, "H", fnt, 1.0)
    unit = max(v.co.y for v in me.vertices) - min(v.co.y for v in me.vertices)
    bpy.data.meshes.remove(me)
    bm = bmesh.new()
    log = []
    for (text, lo, hi, _), f in zip(rows, found):
        if not f:
            log.append([text, "not found"])
            continue
        _, cx, zb, cap = f
        me = _text_mesh(col, text, fnt, cap / unit)
        vmap, miss = {}, 0
        for v in me.vertices:
            # text x runs to the viewer's right, which on the back is -x; text y is up
            x, z = cx - v.co.x, zb + v.co.y
            y = surf(x, z)
            if y is None:
                y, miss = surf(cx, zb + cap / 2), miss + 1
            vmap[v.index] = bm.verts.new((x, y + lift, z))
        for p in me.polygons:
            bm.faces.new([vmap[i] for i in p.vertices])
        xs = [cx - v.co.x for v in me.vertices]
        zs = [zb + v.co.y for v in me.vertices]
        log.append([text, round(min(xs) * 1000, 2), round(max(xs) * 1000, 2), round(min(zs) * 1000, 2),
                    round(max(zs) * 1000, 2), miss])
        bpy.data.meshes.remove(me)
    me = _fresh_mesh(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    ob[ADDED] = True
    return dict(rows=log)


# --- the Spectrum D3.1 eMTA tower modem (ES2251) ---------------------------------------------------

# inner face of the perforated side sheet, |x| by height, and its front edge, |y| by height (measured):
# the sheet is 1.2 mm thick, upright above z 70 and flaring out into the feet below
SHEET_IN = [(0.0030, 0.03373), (0.0060, 0.03329), (0.0100, 0.03272), (0.0150, 0.03208), (0.0200, 0.03150),
            (0.0300, 0.03049), (0.0400, 0.02972), (0.0500, 0.02918), (0.0600, 0.02888), (0.0700, 0.02880),
            (0.2150, 0.02880)]
SHEET_EDGE = [(0.0030, 0.0848), (0.0060, 0.0847), (0.0100, 0.0845), (0.0150, 0.0842), (0.0200, 0.0839),
              (0.0300, 0.0834), (0.0400, 0.0829), (0.0500, 0.0828), (0.2150, 0.0828)]


def _lerp(pts, t):
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * (max(t, t0) - t0) / (t1 - t0)
    return pts[-1][1]


def _fresh_mesh(name):
    """A new mesh called exactly `name`: an orphaned one left by an earlier run is removed first, and a
    used one is renamed out of the way, so exports carry no .001 suffixes."""
    old = bpy.data.meshes.get(name)
    if old is not None:
        if old.users == 0:
            bpy.data.meshes.remove(old)
        else:
            old.name = name + "~old"
    return bpy.data.meshes.new(name)


def _shell_body(col, name, side, inner, pocket, graphite, black):
    """A solid side shell behind the perforated sheet: from |x| = inner out to `pocket` short of the sheet
    (that face is black, so the perforations read as vents), with 1 mm strips closing the gap round its
    front, back, top and bottom edges so the edge reads as one thick moulding."""
    old = bpy.data.objects.get(name)
    if old is not None:
        if old.name in col.all_objects:
            bpy.data.objects.remove(old)
        else:
            old.name = name + "~old"
    zs = [0.003 + 0.0025 * i for i in range(27)] + [0.075 + 0.01 * i for i in range(14)] + [0.215]
    zs = sorted(set(round(z, 5) for z in zs if z <= 0.215))
    bm = bmesh.new()
    G, B = 0, 1
    secs = []
    for z in zs:
        xo = _lerp(SHEET_IN, z)
        ye = _lerp(SHEET_EDGE, z)
        xi, xp = side * inner, side * (xo - pocket)
        xs = side * xo
        secs.append([bm.verts.new(v) for v in ((xi, -ye, z), (xp, -ye, z), (xp, ye, z), (xi, ye, z),
                                                (xs, -ye, z), (xs, ye, z))])
    def quad(a, b, c, d, mat, want):
        f = bm.faces.new((a, b, c, d))
        f.material_index = mat
        f.normal_update()
        if f.normal.dot(Vector(want)) < 0:
            f.normal_flip()
    for s0, s1 in zip(secs, secs[1:]):
        quad(s0[0], s0[1], s1[1], s1[0], G, (0, -1, 0))          # front edge
        quad(s0[2], s0[3], s1[3], s1[2], G, (0, 1, 0))           # back edge
        quad(s0[3], s0[0], s1[0], s1[3], G, (-side, 0, 0))       # inner face (behind the core)
        quad(s0[1], s0[2], s1[2], s1[1], B, (side, 0, 0))        # pocket floor behind the perforations
        quad(s0[1], s0[4], s1[4], s1[1], G, (0, -1, 0))          # front strip across the pocket
        quad(s0[2], s0[5], s1[5], s1[2], G, (0, 1, 0))           # back strip
    for s, up in ((secs[0], -1), (secs[-1], 1)):
        quad(s[0], s[1], s[2], s[3], G, (0, 0, up))              # bottom / top cap
        quad(s[1], s[4], s[5], s[2], G, (0, 0, up))              # strip across the pocket
    me = _fresh_mesh(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(graphite); me.materials.append(black)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    ob[ADDED] = 1
    return {"name": name, "faces": len(me.polygons)}


def _xspan(o):
    mw = o.matrix_world
    return max(abs((mw @ v.co).x) for v in o.data.vertices) if len(o.data.vertices) else 0.0


def jack_contacts(col, key="RJ45 • contact", mat="gold", width=0.00032, thick=0.00018, drop=0.0028,
                  front=0.0005, below=0.00035):
    """Rebuild a jack's contact wires as slanted gold fingers, `width` wide, running from just under the
    cavity's ceiling near the mouth down and back to the cavity floor, so they read as the row of
    stripes seen looking into an RJ45/RJ11. The existing contacts are flat 4-vertex slivers (one per
    wire); each gives the wire's x, and its row gives the depth. The object and mesh keep their names."""
    from mathutils.bvhtree import BVHTree
    objs = [o for o in col.all_objects if o.type == "MESH" and key in o.name
            and any(m and mat in m.name.lower() for m in o.data.materials)]
    if not objs:
        return None
    o = objs[0]
    mw, mi = o.matrix_world, o.matrix_world.inverted()
    bm = bmesh.new(); bm.from_mesh(o.data)
    wires = []
    for comp in _islands_bm(bm):
        ws = [mw @ v.co for v in comp]
        span = [max(w[k] for w in ws) - min(w[k] for w in ws) for k in range(3)]
        if span[0] > 0.0002:
            bm.free()
            return dict(skipped="already built")
        wires.append((sum(w.x for w in ws) / len(ws), min(w.y for w in ws), max(w.y for w in ws),
                      min(w.z for w in ws), max(w.z for w in ws)))
    bm.free()
    others = [x for x in col.all_objects if x.type == "MESH" and x is not o and not x.name.startswith(LABEL)]
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for x in others:
        me = x.evaluated_get(dg).to_mesh(); base = len(verts); xm = x.matrix_world
        verts += [xm @ v.co for v in me.vertices]; polys += [[base + i for i in p.vertices] for p in me.polygons]
        x.evaluated_get(dg).to_mesh_clear()
    tree = BVHTree.FromPolygons(verts, polys)
    bm = bmesh.new()
    rows = {}
    for x, y0, y1, z0, z1 in wires:
        hit = tree.ray_cast(Vector((x, (y0 + y1) / 2, z1)), Vector((0, 0, 1)), 0.01)
        ceil = hit[0].z if hit[0] is not None else z1 + 0.002
        rows.setdefault(round(z1, 3), ceil)
        F = Vector((0, y1 + front, ceil - below))      # mouth end, under the ceiling
        B = Vector((0, y0, ceil - below - drop))      # back end, down toward the floor
        d = (B - F).normalized()
        n = Vector((0, -d.z, d.y))                     # toward the viewer and down
        if n.y < 0:
            n = -n
        prof = [F, B, B + n * thick, F + n * thick]
        vs = [bm.verts.new(mi @ Vector((x + s * width / 2, p.y, p.z))) for s in (-1, 1) for p in prof]
        a, b = vs[:4], vs[4:]
        for f in ([a[3], a[2], a[1], a[0]], b, *[[a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]] for i in range(4)]):
            bm.faces.new(f)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    _single_user(o)
    bm.to_mesh(o.data); bm.free()
    o.data.update()
    return dict(wires=len(wires), rows={str(round(k * 1000, 1)): round(v * 1000, 2) for k, v in rows.items()})


def gold_finish(col, key="gold", color=(0.40, 0.26, 0.05), rough=0.6):
    """Gold plating that reads as gold: the model's was bright and glossy enough that the contact
    fingers' highlight clipped to white under the studio light."""
    done = []
    for m in {m for o in col.all_objects if o.type == "MESH" for m in o.data.materials if m}:
        if key in m.name.lower() and m.use_nodes:
            b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if b:
                b.inputs["Base Color"].default_value = (*color, 1.0)
                b.inputs["Roughness"].default_value = rough
                done.append(m.name)
    return done


def modem_rear_clean(col, face_y=None, radius=0.00048, height=0.00026, segs=20, rings=5):
    """Two leftovers on the ES2251's rear. Little 1 x 1.4 mm tabs stood 2.2 mm proud of the rear face
    along both side seams: deleted. The tactile dots beside each port were jagged triangle soup:
    each is replaced by a smooth dome at the same centre ("Rear • tactile dots", the dots' material)."""
    lid = ["Bottom inset lid"]
    tabs = {}
    for s in (-1, 1):
        lo = (min(s * 0.0230, s * 0.0247), 0.0765, 0.012)
        hi = (max(s * 0.0230, s * 0.0247), 0.0810, 0.210)
        for o, polys in faces_in(col, lo, hi, objs=lid).items():
            tabs.setdefault(o, []).extend(polys)
    n_tabs = delete_faces(tabs)
    if face_y is None:
        face_y = _probe_y(col, -0.0140, 0.1100, skip=())
    sel = faces_in(col, (-0.0175, face_y - 0.0003, 0.015), (-0.0100, face_y + 0.0006, 0.178), objs=lid)
    dots, mat = [], None
    for g in _clusters(sel, 0.00005):
        ws = []
        for o, polys in g.items():
            mw = o.matrix_world
            mat = mat or o.material_slots[o.data.polygons[polys[0]].material_index].material
            ws += [mw @ o.data.vertices[i].co for p in polys for i in o.data.polygons[p].vertices]
        if len(ws) < 12:
            continue
        cx = (min(w.x for w in ws) + max(w.x for w in ws)) / 2
        cz = (min(w.z for w in ws) + max(w.z for w in ws)) / 2
        dots.append((cx, cz))
    if not dots:
        return dict(tabs=n_tabs, dots=0)
    delete_faces(sel)
    bm = bmesh.new()
    for cx, cz in dots:
        top = bm.verts.new((cx, face_y + height, cz))
        prev = None
        ring_vs = []
        for r in range(1, rings + 1):
            a = (r / rings) * (math.pi / 2)
            rr, hh = radius * math.sin(a), height * math.cos(a)
            ring_vs.append([bm.verts.new((cx + rr * math.cos(2 * math.pi * k / segs), face_y + hh - 0.00004,
                                          cz + rr * math.sin(2 * math.pi * k / segs))) for k in range(segs)])
        for k in range(segs):
            bm.faces.new((top, ring_vs[0][(k + 1) % segs], ring_vs[0][k]))
        for a_, b_ in zip(ring_vs, ring_vs[1:]):
            for k in range(segs):
                bm.faces.new((a_[k], a_[(k + 1) % segs], b_[(k + 1) % segs], b_[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    name = "Rear • tactile dots"
    old = bpy.data.objects.get(name)
    if old is not None and name in col.objects:
        bpy.data.objects.remove(old)
    me = _fresh_mesh(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob[ADDED] = True
    col.objects.link(ob)
    return dict(tabs=n_tabs, dots=len(dots), face_y_mm=round(face_y * 1000, 2))


def _islands_bm(bm):
    seen, out = set(), []
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, comp = [v], []
        seen.add(v.index)
        while stack:
            a = stack.pop(); comp.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b.index not in seen:
                    seen.add(b.index); stack.append(b)
        out.append(comp)
    return out


def modem_body(col, core_w=0.0240, solid_w=0.02445, keep=0.0205, front_y=-0.0784, pocket=0.001):
    """The ES2251's body read as hollow: 1.2 mm perforated sheets for side shells, a see-through 3 mm gap
    each side of a narrower core, and a ladder of little blocks bridging it. Rebuilt as the reference
    has it: solid shells (book covers) with the core filling the space between them, a hairline seam,
    and the core's faces set ~4.4 mm inside the shell edges.
    core_w: half-width of the visible front and rear plates; solid_w: of the core's hidden body, lids and
    the shells' inner faces (they overlap by 0.05 mm, so nothing shows through). Parts nearer the middle
    than `keep` (LEDs, legends, ports) are untouched; the band between is drawn in."""
    log = {}
    shells = [o for o in col.all_objects if o.type == "MESH" and "perforated" in o.name]
    skipped = ("perforated", "rubber foot", "side logo", LABEL, "shell body")
    # 1. the ladder of 2.6 x 3.6 x 1.6 mm blocks in the gaps
    rungs = []
    for o in list(col.all_objects):
        if o.type != "MESH" or not o.name.startswith("Cube.") or not o.data.materials:
            continue
        if "edge moldings" not in o.data.materials[0].name:
            continue
        mw = o.matrix_world
        ws = [mw @ v.co for v in o.data.vertices]
        dims = [max(w[k] for w in ws) - min(w[k] for w in ws) for k in range(3)]
        if max(dims) < 0.005 and min(abs(w.x) for w in ws) > 0.025:
            rungs.append(o)
    for o in rungs:
        bpy.data.objects.remove(o)
    log["rungs"] = len(rungs)
    core = [o for o in col.all_objects if o.type == "MESH" and not any(k in o.name for k in skipped)
            and not o.get(ADDED)]
    # 2. draw the core in: the band from `keep` to each part's edge is compressed to end at its target
    narrowed = {}
    for o in core:
        xm = _xspan(o)
        plate = "fascia" in o.name or "connector plate" in o.name
        target = core_w if plate else solid_w
        if xm <= target + 1e-6:
            continue
        k = (target - keep) / (xm - keep)
        _single_user(o)
        mw, mi = o.matrix_world, o.matrix_world.inverted()
        for v in o.data.vertices:
            w = mw @ v.co
            if abs(w.x) > keep:
                w.x = math.copysign(keep + (abs(w.x) - keep) * k, w.x)
                v.co = mi @ w
        o.data.update()
        narrowed[o.name] = [round(xm * 1000, 2), round(target * 1000, 2)]
    log["narrowed"] = narrowed
    # 3. bring the core's front and back out to `front_y` (the fascia's face), symmetric
    fascia = next(o for o in core if "fascia" in o.name)
    mw = fascia.matrix_world
    dy = front_y - min((mw @ v.co).y for v in fascia.data.vertices)
    if abs(dy) > 1e-6:
        for o in core:
            _single_user(o)
            mw, mi = o.matrix_world, o.matrix_world.inverted()
            for v in o.data.vertices:
                w = mw @ v.co
                if abs(w.y) > 0.060:
                    w.y += -dy if w.y > 0 else dy
                    v.co = mi @ w
            o.data.update()
    log["push_mm"] = round(-dy * 1000, 2)
    # 3b. the rear: the lower connector plate stood 0.8 mm proud of the fascia's back face, and the
    # fascia ran down behind it. Trim the fascia to the plate's top edge and set the plate, with its
    # ports and legends, back so the two faces are flush.
    plate = next((o for o in core if "connector plate" in o.name), None)
    if plate is not None:
        def ys(o, zmax=None, zmin=None):
            mw = o.matrix_world
            return [(mw @ v.co).y for v in o.data.vertices
                    if (mw @ v.co).y > 0.07 and (zmax is None or (mw @ v.co).z < zmax)
                    and (zmin is None or (mw @ v.co).z > zmin)]
        mw = plate.matrix_world
        ztop = max((mw @ v.co).z for v in plate.data.vertices if (mw @ v.co).y > 0.07)
        proud = max(ys(plate)) - max(ys(fascia, zmin=ztop + 0.001))
        trim = 0
        _single_user(fascia)
        mw, mi = fascia.matrix_world, fascia.matrix_world.inverted()
        for v in fascia.data.vertices:
            w = mw @ v.co
            if w.y > 0.07 and w.z < ztop - 0.0001:
                w.z = ztop - 0.0001
                v.co = mi @ w
                trim += 1
        fascia.data.update()
        moved = 0
        if proud > 1e-5:
            for o in core:
                if o is fascia:
                    continue
                _single_user(o)
                mw, mi = o.matrix_world, o.matrix_world.inverted()
                hit = False
                for v in o.data.vertices:
                    w = mw @ v.co
                    if w.y > 0.07 and w.z < ztop + 0.0002:
                        w.y -= proud
                        v.co = mi @ w
                        hit = True
                if hit:
                    o.data.update()
                    moved += 1
        log["rear"] = dict(plate_top_mm=round(ztop * 1000, 2), proud_mm=round(proud * 1000, 2),
                           fascia_trimmed=trim, objects_set_back=moved)
    # 3c. the jacks' gold contacts were zero-thickness slivers seen edge-on from behind: rebuild them
    log["contacts"] = jack_contacts(col)
    log["gold"] = gold_finish(col)
    log["rear_clean"] = modem_rear_clean(col)
    log["rj45"] = rj45_keyway(col)
    log["seam"] = modem_seam(col)
    # 4. the solid shells
    graphite = shells[0].data.materials[0]
    black = _material(col, "Black • socket interiors")
    log["shells"] = [_shell_body(col, "Left • solid shell body", -1, solid_w - 0.00005, pocket, graphite, black),
                     _shell_body(col, "Right • solid shell body", 1, solid_w - 0.00005, pocket, graphite, black)]
    return log


def _face_islands(o):
    """Islands of an object's faces in world space, joined through coincident vertices (exported
    meshes split every vertex per face, so plain vertex connectivity sees each face alone).
    Returns [(face indices, (min xyz), (max xyz))]."""
    me, mw = o.data, o.matrix_world
    ws = [mw @ v.co for v in me.vertices]
    key = [(round(w.x, 6), round(w.y, 6), round(w.z, 6)) for w in ws]
    parent = {}
    def find(a):
        while parent.setdefault(a, a) != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for p in me.polygons:
        ks = [key[i] for i in p.vertices]
        for k in ks[1:]:
            ra, rb = find(ks[0]), find(k)
            if ra != rb:
                parent[ra] = rb
    groups = {}
    for p in me.polygons:
        groups.setdefault(find(key[p.vertices[0]]), []).append(p.index)
    out = []
    for fs in groups.values():
        pts = [ws[i] for f in fs for i in me.polygons[f].vertices]
        out.append((fs, tuple(min(q[k] for q in pts) for k in range(3)), tuple(max(q[k] for q in pts) for k in range(3))))
    return out


def _delete_faces(o, faces):
    bm = bmesh.new(); bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in faces], context="FACES")
    bm.to_mesh(o.data); o.data.update(); bm.free()


def rj45_keyway(col, rim_key="RJ45 • bottom rim", notch_w=0.0064, notch_h=0.00135, bevel=0.00015):
    """The ES2251's Ethernet jack read as a plain rectangle with a grey bar and a black block floating
    in its lower half, and a bevel on one inside edge only. Rebuilt as a real RJ45 front: the yellow
    frame with the latch keyway notched into the bottom of the opening, the same small chamfer all
    round, and the two loose parts gone (the socket's back wall stays behind the opening)."""
    rim = next((o for o in col.all_objects if o.type == "MESH" and rim_key in o.name), None)
    if rim is None:
        return "no rim"
    ws = [rim.matrix_world @ v.co for v in rim.data.vertices]
    x0, x1 = min(w.x for w in ws), max(w.x for w in ws)
    y0, y1 = min(w.y for w in ws), max(w.y for w in ws)
    z0, z1 = min(w.z for w in ws), max(w.z for w in ws)
    # the opening: the socket back wall behind the frame (the widest dark island inside it)
    wall = None
    for o in col.all_objects:
        if o.type != "MESH" or o is rim:
            continue
        for fs, lo, hi in _face_islands(o):
            if lo[0] > x0 and hi[0] < x1 and lo[2] > z0 and hi[2] < z1 and hi[1] < y0 + 0.0008 and hi[2] - lo[2] > 0.008:
                if wall is None or hi[0] - lo[0] > wall[1][0] - wall[0][0]:
                    wall = (lo, hi)
    if wall is None:
        return "no back wall"
    ox0, ox1, oz0, oz1 = wall[0][0], wall[1][0], wall[0][2], wall[1][2]
    if x1 - x0 > 0.02 or ox1 - ox0 < notch_w + 0.002:
        return "unexpected size"
    # loose parts in the lower part of the opening: short in z, in front of the back wall
    gone = []
    for o in list(col.all_objects):
        if o.type != "MESH" or o is rim or "contact" in o.name:
            continue
        kill = [f for fs, lo, hi in _face_islands(o)
                if lo[0] >= ox0 - 1e-4 and hi[0] <= ox1 + 1e-4 and lo[2] >= z0 - 1e-4 and hi[2] <= oz0 + 0.0045
                and lo[1] > wall[1][1] - 0.0002 and hi[1] <= y1 + 1e-4 and hi[2] - lo[2] < 0.003
                for f in fs]
        if kill:
            gone.append((o.name, len(kill)))
            _delete_faces(o, kill)
    # the frame: grid cells between the outer edge and the opening (main slot over the keyway notch)
    zk = oz0 + notch_h                                    # bottom of the main slot, top of the notch
    nx0, nx1 = (ox0 + ox1) / 2 - notch_w / 2, (ox0 + ox1) / 2 + notch_w / 2
    xs = [x0, ox0, nx0, nx1, ox1, x1]
    zs = [z0, oz0, zk, oz1, z1]
    def opening(cx, cz):
        return (ox0 < cx < ox1 and zk < cz < oz1) or (nx0 < cx < nx1 and oz0 < cz < zk)
    bm = bmesh.new()
    vid = {}
    def V(i, j):
        if (i, j) not in vid:
            vid[i, j] = bm.verts.new((xs[i], y1, zs[j]))
        return vid[i, j]
    for i in range(len(xs) - 1):
        for j in range(len(zs) - 1):
            if not opening((xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2):
                bm.faces.new([V(i, j), V(i + 1, j), V(i + 1, j + 1), V(i, j + 1)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.y < 0:
            f.normal_flip()
    front = [e for e in bm.edges if e.is_boundary]
    ext = bmesh.ops.extrude_edge_only(bm, edges=front)
    for v in [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]:
        v.co.y = y0
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # flat front cells sharing interior edges: dissolve them so the chamfer runs only round the edges
    bmesh.ops.dissolve_limit(bm, angle_limit=0.01, verts=bm.verts, edges=bm.edges)
    edges = [e for e in bm.edges if all(abs(v.co.y - y1) < 1e-7 for v in e.verts) and len(e.link_faces) == 2]
    if bevel:
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=1, affect="EDGES", profile=0.5)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    inv = rim.matrix_world.inverted()
    for v in bm.verts:
        v.co = inv @ v.co
    mats = [s.material for s in rim.material_slots]
    me = _fresh_mesh(rim.data.name)
    bm.to_mesh(me); bm.free()
    for m in mats[:1]:
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = False
    old = rim.data
    rim.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return {"opening_mm": [round(v * 1000, 2) for v in (ox0, ox1, oz0, oz1)], "keyway_mm": [round(nx0 * 1000, 2), round(nx1 * 1000, 2), round(zk * 1000, 2)],
            "removed": gone, "faces": len(me.polygons)}


def modem_seam(col, face_y=0.0782, groove=0.0001):
    """The black strip across the back where the connector plate meets the upper panel stood 1.25 mm
    proud of both (a lit lip from above, a dark wedge past the shells from the side). Set back so its
    face sits just behind the rear face: one continuous plate with a hairline seam."""
    moved = []
    for o in col.all_objects:
        if o.type != "MESH" or o.name.startswith("Label"):
            continue
        for fs, lo, hi in _face_islands(o):
            if hi[0] - lo[0] > 0.04 and hi[2] - lo[2] < 0.002 and hi[1] > face_y + 0.0002 and lo[1] > face_y - 0.001:
                dy = face_y - groove - hi[1]
                inv = o.matrix_world.inverted_safe().to_3x3()
                d = inv @ Vector((0, dy, 0))
                vs = {i for f in fs for i in o.data.polygons[f].vertices}
                for i in vs:
                    o.data.vertices[i].co += d
                o.data.update()
                moved.append((o.name, len(fs), round(dy * 1000, 2)))
    # The guide's rear drawing is one black plate; the connector plate carried a lighter satin than the
    # smoked panel above it, so the join still read as a line. Give it the panel's finish.
    plate = next((o for o in col.all_objects if o.name.startswith("Rear lower connector plate")), None)
    fascia = next((o for o in col.all_objects if o.name.startswith("Front • continuous smoked fascia")), None)
    if plate and fascia and fascia.material_slots and fascia.material_slots[0].material:
        for s in plate.material_slots:
            s.material = fascia.material_slots[0].material
        moved.append((plate.name, "finish", fascia.material_slots[0].material.name))
    return moved
