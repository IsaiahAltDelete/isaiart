# Blender side of the /equipment labels: drapes a label PNG over a model's surface as a thin
# textured patch ("Label • <name>" object and material), so it follows curved shells.
#
# Run inside Blender (the Blender MCP exec()s this file); see apply_labels.py for the per-device
# placements. Coordinates are Blender's: up is +Z, the front faces -Y, the back +Y.

import bpy, bmesh, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PREFIX = "Label • "


def surface_tree(objs):
    verts, polys = [], []
    for o in objs:
        if o.type != "MESH" or o.name.startswith(PREFIX):
            continue
        me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        base = len(verts)
        mw = o.matrix_world
        verts += [mw @ v.co for v in me.vertices]
        polys += [[base + i for i in p.vertices] for p in me.polygons]
        o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys)


def label_material(name, png, rough=0.5, alpha=False, spec=0.5):
    """alpha: cut the label out by the PNG's alpha (arch and disc shapes, rounded corners, moulded or
    printed text). Alpha goes through a ROUND node so the glTF exporter writes alphaMode MASK, not BLEND.
    spec: the specular level; a matte black sticker below the 0.5 default stays darker than gloss round it."""
    mname = PREFIX + name
    ma = bpy.data.materials.get(mname) or bpy.data.materials.new(mname)
    ma.use_nodes = True
    nt = ma.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tex = nt.nodes.new("ShaderNodeTexImage")
    old = bpy.data.images.get(name)
    if old is not None:
        bpy.data.images.remove(old)
    img = bpy.data.images.load(png, check_existing=False)
    img.name = name
    tex.image = img
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Specular IOR Level"].default_value = spec
    if alpha:
        rnd = nt.nodes.new("ShaderNodeMath")
        rnd.operation = "ROUND"
        nt.links.new(tex.outputs["Alpha"], rnd.inputs[0])
        nt.links.new(rnd.outputs[0], bsdf.inputs["Alpha"])
        if hasattr(ma, "surface_render_method"):
            ma.surface_render_method = "DITHERED"
    return ma


def decal(col, name, png, center, normal, up, w, h, radius=0.0015, nx=36, ny=24, lift=0.00025,
          targets=None, reach=0.03, rough=0.5, alpha=False, tol=0.004, spec=0.5):
    """Lay the label `png` (w x h metres) on the surface of the meshes in `col`.
    center: a point near the surface; normal: the face's outward direction (toward the viewer);
    up: the label's up direction; targets: only these objects count as the surface (default: all).
    tol: hits further than this from the median depth are treated as misses (holes, stray parts)."""
    C, N, U = Vector(center), Vector(normal).normalized(), Vector(up)
    U = (U - N * U.dot(N)).normalized()
    Rt = U.cross(N)  # the viewer's right, looking at the face (forward -N cross up)
    objs = targets if targets is not None else [o for o in col.all_objects if o.type == "MESH"]
    tree = surface_tree(objs)
    r = min(radius, w / 2, h / 2)
    def clamp(s, t):
        # pull points in the corner squares onto the rounded corner
        cx, cy = w / 2 - r, h / 2 - r
        ax, ay = abs(s), abs(t)
        if r > 0 and ax > cx and ay > cy:
            dx, dy = ax - cx, ay - cy
            d = math.hypot(dx, dy)
            if d > r:
                ax, ay = cx + dx * r / d, cy + dy * r / d
        return math.copysign(ax, s), math.copysign(ay, t)
    # depth of the surface below the label plane at each grid point; rays that miss, or that drop
    # through a hole far below their neighbours, are filled in from the points around them
    pts, depth = {}, {}
    for j in range(ny + 1):
        for i in range(nx + 1):
            s, t = clamp((i / nx - 0.5) * w, (j / ny - 0.5) * h)
            p = C + Rt * s + U * t
            pts[i, j] = (p, s, t)
            hit = tree.ray_cast(p + N * reach, -N, 2 * reach)
            if hit[0] is not None:
                depth[i, j] = (p - hit[0]).dot(N)
    found = sorted(depth.values())
    miss = (nx + 1) * (ny + 1) - len(found)
    if found:
        med = found[len(found) // 2]
        for k in [k for k, d in depth.items() if abs(d - med) > tol]:
            del depth[k]; miss += 1
    for _ in range(nx + ny):
        todo = [k for k in pts if k not in depth]
        if not todo:
            break
        fill = {}
        for (i, j) in todo:
            near = [depth[n] for n in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)) if n in depth]
            if near:
                fill[i, j] = sum(near) / len(near)
        if not fill:
            for k in todo:
                fill[k] = 0.0
        depth.update(fill)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    grid = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            p, s, t = pts[i, j]
            v = bm.verts.new(p - N * depth[i, j] + N * lift)
            row.append((v, (s / w + 0.5, t / h + 0.5)))
        grid.append(row)
    ma = label_material(name, png, rough, alpha, spec)
    keep = None
    if alpha:
        # cut-out labels keep only the cells with something drawn in them
        import numpy as np
        img = next(n.image for n in ma.node_tree.nodes if n.type == "TEX_IMAGE")
        W, H = img.size
        px = np.empty(W * H * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        A = px.reshape(H, W, 4)[:, :, 3] > 0.5
        keep = set()
        for j in range(ny):
            for i in range(nx):
                us = [grid[jj][ii][1][0] for jj in (j, j + 1) for ii in (i, i + 1)]
                vs = [grid[jj][ii][1][1] for jj in (j, j + 1) for ii in (i, i + 1)]
                x0, x1 = max(0, int(min(us) * W) - 2), min(W, int(max(us) * W) + 3)
                y0, y1 = max(0, int(min(vs) * H) - 2), min(H, int(max(vs) * H) + 3)
                if A[y0:y1, x0:x1].any():
                    keep.add((i, j))
    for j in range(ny):
        for i in range(nx):
            if keep is not None and (i, j) not in keep:
                continue
            quad = [grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]]
            try:
                f = bm.faces.new([q[0] for q in quad])
            except ValueError:
                continue  # collapsed corner cell
            f.smooth = True
            for loop, q in zip(f.loops, quad):
                loop[uv].uv = q[1]
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    # face the patch toward the viewer
    for f in bm.faces:
        if f.normal.dot(N) < 0:
            f.normal_flip()
    for stale in (bpy.data.objects.get(PREFIX + name), bpy.data.meshes.get(PREFIX + name)):
        if stale is not None:
            (bpy.data.objects if isinstance(stale, bpy.types.Object) else bpy.data.meshes).remove(stale)
    me = bpy.data.meshes.new(PREFIX + name)
    bm.to_mesh(me); bm.free()
    me.materials.append(ma)
    ob = bpy.data.objects.new(PREFIX + name, me)
    col.objects.link(ob)
    # ink casts no shadow; a label lifted 0.25 mm off the case would otherwise shadow the case
    # under its own glyphs, in patches wherever the shadow map resolves it
    ob.visible_shadow = False
    return {"name": ob.name, "missed": miss, "verts": len(me.vertices)}


def clear_labels(col):
    for o in list(col.all_objects):
        if o.name.startswith(PREFIX):
            bpy.data.objects.remove(o)


def _islands(bm):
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


def islands_in(col, lo, hi, mats=None, delete=False, objs=None, max_size=None):
    """Mesh islands lying wholly inside the world box lo..hi (optionally only those whose faces use a
    material whose name contains one of `mats`). objs: only objects whose name contains one of these.
    max_size: skip islands wider than this in any axis (keeps panel triangles, catches glyphs).
    Returns a summary; delete=True removes them."""
    lo, hi = Vector(lo), Vector(hi)
    found = []
    for o in list(col.all_objects):
        if o.type != "MESH" or o.name.startswith(PREFIX):
            continue
        if objs and not any(k in o.name for k in objs):
            continue
        mw = o.matrix_world
        bm = bmesh.new(); bm.from_mesh(o.data)
        kill = []
        for comp in _islands(bm):
            ws = [mw @ v.co for v in comp]
            if not all(lo.x <= w.x <= hi.x and lo.y <= w.y <= hi.y and lo.z <= w.z <= hi.z for w in ws):
                continue
            if max_size and any(max(w[k] for w in ws) - min(w[k] for w in ws) > max_size for k in range(3)):
                continue
            fs = {f for v in comp for f in v.link_faces}
            mnames = {o.material_slots[f.material_index].material.name for f in fs
                      if f.material_index < len(o.material_slots) and o.material_slots[f.material_index].material}
            if mats and not any(any(k in n for k in mats) for n in mnames):
                continue
            found.append((o.name, sorted(mnames), len(comp),
                          [round(min(w[k] for w in ws), 4) for k in range(3)], [round(max(w[k] for w in ws), 4) for k in range(3)]))
            kill += comp
        if delete and kill:
            bmesh.ops.delete(bm, geom=list(set(kill)), context="VERTS")
            bm.to_mesh(o.data); o.data.update()
        bm.free()
        if delete and len(o.data.vertices) == 0:
            bpy.data.objects.remove(o)
    return found


def probe(col, origin, direction, objs=None):
    """First surface hit from origin along direction: (point, normal, object-agnostic)."""
    objs = objs if objs is not None else [o for o in col.all_objects if o.type == "MESH"]
    tree = surface_tree(objs)
    hit = tree.ray_cast(Vector(origin), Vector(direction).normalized(), 1.0)
    return None if hit[0] is None else (tuple(round(c, 5) for c in hit[0]), tuple(round(c, 3) for c in hit[1]))
