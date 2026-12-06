# Builds the remote-control models for /equipment.
#
#   F:/Blender/blender.exe -b --factory-startup -P equipment/tools/build_remotes.py -- <out_dir> [ids...]
#
# Writes <out_dir>/<id>.glb (uncompressed). Compress each before it goes in equipment/models:
#   npx -y @gltf-transform/cli@4.1.1 optimize in.glb out.glb --compress meshopt --texture-compress false --palette false
#
# Layouts are traced from Spectrum's "Select a Remote" lineup image, scaled up 3x per remote:
# every X / Y below is a pixel in that 3x crop (Y down), so it can be checked against the image.
# The page loads models Y-up with the keys facing +Z; Blender's -Y becomes glTF +Z on export.

import bpy, bmesh, math, os, sys
from mathutils import Matrix, Vector

ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGV[0] if ARGV else os.path.join(os.path.dirname(__file__), "out")
ONLY = set(ARGV[1:])

FONT_DIR = "C:/Windows/Fonts/"
FONTS = {k: bpy.data.fonts.load(FONT_DIR + f) for k, f in
         (("bold", "arialbd.ttf"), ("reg", "arial.ttf"), ("black", "ariblk.ttf"))}

L = 2.2      # remote length in model units (all six stand about the same height in the lineup)
T = 0.23     # body thickness
R = 0.06     # body edge radius
KH = 0.02    # key height: about 2 mm of travel above the face, scaled to the 2.2-unit body


def edge_profile(corners, rho, n=3):
    """(inset, drop) rings for a faceted edge round the key face: a polyline of corners from the
    face edge (drop 0) to the side wall (inset 0), each inner crease softened over up to rho,
    then straight down the wall to R like the round-over."""
    pts = list(corners) + [(0.0, R)]
    out = [pts[0]]
    for p, c, q in zip(pts, pts[1:], pts[2:]):
        d0 = (c[0] - p[0], c[1] - p[1]); l0 = math.hypot(*d0)
        d1 = (q[0] - c[0], q[1] - c[1]); l1 = math.hypot(*d1)
        r0, r1 = min(rho, l0 / 2), min(rho, l1 / 2)
        a = (c[0] - d0[0] / l0 * r0, c[1] - d0[1] / l0 * r0); b = (c[0] + d1[0] / l1 * r1, c[1] + d1[1] / l1 * r1)
        out += [((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * c[0] + t * t * b[0],
                 (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * c[1] + t * t * b[1]) for t in (k / n for k in range(n + 1))]
    return out + [pts[-1]]

# name, linear base colour, roughness, metallic. Names follow the existing models' "Colour • what it is" style.
MATS = {
    "graphite": ("Graphite • fine textured ABS", (0.011, 0.011, 0.012), 0.46, 0.0),
    "charcoal": ("Charcoal gray • textured ABS", (0.017, 0.018, 0.02), 0.48, 0.0),
    "slate": ("Slate gray • textured ABS", (0.075, 0.075, 0.078), 0.5, 0.0),
    "rcbody": ("Medium gray • textured ABS", (0.082, 0.08, 0.08), 0.5, 0.0),
    "rcwell": ("Dark gray • key wells", (0.045, 0.045, 0.047), 0.42, 0.0),
    "door": ("Battery door • matte ABS", (0.036, 0.036, 0.039), 0.62, 0.0),
    "rcdoor": ("Battery door • matte gray ABS", (0.11, 0.108, 0.108), 0.62, 0.0),
    "silver": ("Satin silver • painted ABS", (0.6, 0.61, 0.63), 0.3, 0.9),
    "silverface": ("Pale silver • molded face", (0.56, 0.57, 0.59), 0.34, 0.8),
    "inset": ("Piano black • inset surrounds", (0.004, 0.005, 0.006), 0.3, 0.0),
    "blackkey": ("Rubber • black keys", (0.008, 0.008, 0.009), 0.55, 0.0),
    "srkey": ("Rubber • charcoal keys", (0.026, 0.028, 0.031), 0.55, 0.0),
    "graykey": ("Rubber • gray keys", (0.045, 0.047, 0.05), 0.5, 0.0),
    "lightkey": ("Rubber • light gray keys", (0.55, 0.56, 0.57), 0.5, 0.0),
    "whitekey": ("Rubber • white keys", (0.78, 0.78, 0.77), 0.5, 0.0),
    "legend": ("Warm white • printed legends", (0.72, 0.76, 0.79), 0.5, 0.0),
    "ink": ("Ink black • printed legends", (0.004, 0.004, 0.005), 0.5, 0.0),
    "blue": ("Spectrum blue • key accents", (0.0, 0.12, 0.52), 0.35, 0.0),
    "sky": ("Sky blue • menu key", (0.0, 0.33, 0.80), 0.3, 0.0),
    "ring": ("Spectrum blue • OK ring", (0.0, 0.22, 0.75), 0.3, 0.0),
    "red": ("Power red", (0.55, 0.012, 0.02), 0.4, 0.0),
    "yellow": ("Yellow • A key", (0.75, 0.55, 0.02), 0.45, 0.0),
    "green": ("Green • D and On Demand keys", (0.07, 0.36, 0.04), 0.45, 0.0),
    "teal": ("Charter teal • printed logo", (0.02, 0.17, 0.24), 0.45, 0.0),
    "lime": ("Charter green • printed logo", (0.18, 0.45, 0.06), 0.45, 0.0),
    "logogray": ("Light gray • printed logo", (0.42, 0.43, 0.44), 0.5, 0.0),
    "irwin": ("Smoked IR window • gloss", (0.004, 0.004, 0.005), 0.1, 0.0),
    "grip": ("Graphite • quilted grip pad", (0.016, 0.016, 0.018), 0.72, 0.0),
    "petal": ("Graphite • grip pad recess", (0.008, 0.008, 0.009), 0.6, 0.0),
    "raised": ("Graphite • raised back logo", (0.018, 0.018, 0.02), 0.32, 0.0),
    "sticker": ("Black foil • back sticker", (0.006, 0.006, 0.007), 0.22, 0.3),
    "xumogray": ("Charcoal gray • satin ABS", (0.034, 0.035, 0.038), 0.38, 0.0),
    "xumokey": ("Near-black • gloss keys", (0.009, 0.009, 0.01), 0.28, 0.0),
    "xumoink": ("Black • printed wordmark", (0.002, 0.002, 0.002), 0.3, 0.0),
    "lbbody": ("White • gloss ABS", (0.74, 0.74, 0.72), 0.32, 0.0),
    "lbkey": ("Rubber • dark gray keys", (0.035, 0.036, 0.038), 0.5, 0.0),
    "xgreen": ("Lime • home ring", (0.22, 0.62, 0.04), 0.35, 0.0),
}
_matcache = {}
def material(key):
    if key in _matcache: return _matcache[key]
    name, col, rough, metal = MATS[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*col, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    _matcache[key] = m
    return m

# ───────────────────────── 2D shapes (local px, Y down, centred) ─────────────────────────

def ellipse(w, h, n=40):
    return [(w / 2 * math.cos(2 * math.pi * i / n), h / 2 * math.sin(2 * math.pi * i / n)) for i in range(n)]

def round_poly(pts, r, n=4):
    """Round every corner of a polygon by cutting r back along both edges and filling with a curve."""
    out = []
    N = len(pts)
    for i in range(N):
        p0, p1, p2 = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % N])
        a, b = p0 - p1, p2 - p1
        ra = min(r, a.length * 0.45); rb = min(r, b.length * 0.45); rr = min(ra, rb)
        if rr < 1e-6 or a.length < 1e-9 or b.length < 1e-9:
            out.append(tuple(p1)); continue
        s, e = p1 + a.normalized() * rr, p1 + b.normalized() * rr
        for k in range(n + 1):
            t = k / n
            q = s * (1 - t) ** 2 + p1 * 2 * t * (1 - t) + e * t * t
            out.append((q.x, q.y))
    return out

def rrect(w, h, r=None, n=5):
    r = min(w, h) * 0.22 if r is None else min(r, w / 2 - 1e-3, h / 2 - 1e-3)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts

def arch(w, h, top=0.0, bot=0.0, r=None):
    """A rounded rectangle whose top and/or bottom edge bows outward by top / bot px, like the
    CLIKR-5 VOL and CH rockers."""
    out = []
    for u, v in rrect(w, h, r, 6):
        f = max(0.0, 1 - (2 * u / w) ** 2) * min(abs(v) / (h / 2), 1.0)
        out.append((u, v - top * f if v < 0 else v + bot * f))
    return out

def pill(w, h, n=12):
    r = min(w, h) / 2
    a, b = (w / 2 - r, 0) if w >= h else (0, h / 2 - r)
    pts = []
    for cx, cy, a0 in ((a, b, -90 if w >= h else 0), (-a, -b, 90 if w >= h else 180)):
        for k in range(n + 1):
            t = math.radians(a0 + 180 * k / n)
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return dedupe(pts)

def tri(w, h, r=4):
    return round_poly([(0, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], r)

def sector(r1, r2, a0, a1, r=6, n=14):
    pts = [(r2 * math.cos(math.radians(a0 + (a1 - a0) * k / n)), r2 * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]
    pts += [(r1 * math.cos(math.radians(a1 - (a1 - a0) * k / n)), r1 * math.sin(math.radians(a1 - (a1 - a0) * k / n))) for k in range(n + 1)]
    return round_poly(pts, r, 3)

def rew_shape(w, h):
    # two overlapping arrowheads pointing left, as one outline
    s = w / 75
    x = lambda v: v * s
    k = h / 2
    pts = [(x(-40), 0), (x(0), -k), (x(0), -k * 0.22), (x(35), -k), (x(35), k), (x(0), k * 0.22), (x(0), k)]
    return round_poly(pts, 3)

def ff_shape(w, h):
    return [(-x, y) for x, y in reversed(rew_shape(w, h))]

def play_shape(w, h):
    return round_poly([(-w * 0.42, -h / 2), (w * 0.58, 0), (-w * 0.42, h / 2)], 4)

def shape(kind, w, h):
    if kind == "circle": return ellipse(w, w)
    if kind == "oval": return ellipse(w, h)
    if kind == "pill": return pill(w, h)
    if kind == "rrect": return rrect(w, h)
    if kind == "rect": return rrect(w, h, min(w, h) * 0.1)
    if kind == "tri": return tri(w, h)
    if kind == "diamond": return [((x - y) / math.sqrt(2), (x + y) / math.sqrt(2)) for x, y in rrect(w, h, min(w, h) * 0.18)]
    if kind == "rew": return rew_shape(w, h)
    if kind == "ff": return ff_shape(w, h)
    if kind == "play": return play_shape(w, h)
    raise ValueError(kind)

def offset_poly(pts, d):
    """Move every vertex of a polygon inward by d (mitred, clamped)."""
    N = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % N][1] - pts[(i + 1) % N][0] * pts[i][1] for i in range(N))
    sgn = 1 if area > 0 else -1
    out = []
    for i in range(N):
        p0, p1, p2 = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % N])
        def inward(a, b):
            e = (b - a)
            if e.length < 1e-12: return None
            e.normalize()
            return Vector((-e.y, e.x)) * sgn
        n1, n2 = inward(p0, p1), inward(p1, p2)
        n1 = n1 or n2; n2 = n2 or n1
        m = (n1 + n2)
        if m.length < 1e-9: m = n1
        m.normalize()
        k = d / max(0.35, m.dot(n1))
        q = p1 + m * k
        out.append((q.x, q.y))
    return out

def densify(pts, step):
    """Add points along each edge of a closed polygon so no edge is longer than step."""
    out = []
    n = len(pts)
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        k = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
        out += [(x0 + (x1 - x0) * j / k, y0 + (y1 - y0) * j / k) for j in range(k)]
    return out

def min_corner_radius(pts):
    """Smallest circumradius over consecutive vertex triples: the tightest bend in the outline."""
    best = float("inf")
    n = len(pts)
    for i in range(n):
        a, b, c = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        ab, bc, ca = (b - a).length, (c - b).length, (a - c).length
        cross = abs((b - a).x * (c - a).y - (b - a).y * (c - a).x)
        if cross < 1e-12: continue
        best = min(best, ab * bc * ca / (2 * cross))
    return best

def dedupe(pts, eps=1e-7):
    out = []
    for p in pts:
        if not out or (Vector(p) - Vector(out[-1])).length > eps: out.append(p)
    while len(out) > 2 and (Vector(out[0]) - Vector(out[-1])).length <= eps: out.pop()
    return out

# ───────────────────────── mesh building ─────────────────────────

def loft(rings, cap_first, cap_last, smooth=True, smooth_last=False):
    """rings: lists of (x, y, z) with the same count. Quads between them, ngon caps at the ends."""
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in ring] for ring in rings]
    N = len(rings[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(N):
            j = (i + 1) % N
            quad = [a[i], a[j], b[j], b[i]]
            if len({id(v) for v in quad}) < 3: continue
            try:
                f = bm.faces.new(quad); f.smooth = smooth
            except ValueError:
                pass
    caps = []
    for ring, want, sm in ((vs[0], cap_first, False), (vs[-1], cap_last, smooth_last)):
        if want:
            try:
                f = bm.faces.new(ring); f.smooth = sm
                if not sm: caps.append(f)
            except ValueError:
                pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in caps:
        if f.is_valid:
            for e in f.edges: e.smooth = False
    return bm


class Remote:
    def __init__(self, rid, top, bottom, cx, prof, cap_top, cap_bot, body):
        self.id, self.top, self.bottom, self.cx = rid, top, bottom, cx
        self.prof, self.cap_top, self.cap_bot = prof, cap_top, cap_bot
        self.s = L / (bottom - top)
        self.cy = (top + bottom) / 2
        self.front = -T / 2
        self.parts = {}
        self.body_mat = body

    # crop px -> world (x, z)
    def W(self, X, Y):
        return ((X - self.cx) * self.s, (self.cy - Y) * self.s)

    def hw(self, Y):
        p = self.prof
        if Y <= p[0][0]: return p[0][1]
        for (y0, w0), (y1, w1) in zip(p, p[1:]):
            if Y <= y1:
                t = (Y - y0) / (y1 - y0)
                t = (1 - math.cos(math.pi * t)) / 2
                return w0 + (w1 - w0) * t
        return p[-1][1]

    def width(self, Y, dpx=0.0):
        """Half width of the body outline at crop row Y, inset by dpx."""
        top, bot = self.top + dpx, self.bottom - dpx
        h = self.hw(Y) - dpx
        f = 1.0
        for dist, (C, p) in ((Y - top, self.cap_top), (bot - Y, self.cap_bot)):
            C = max(C - dpx, 1e-3)
            if dist < C:
                u = 1 - max(dist, 0) / C
                f *= max(0.0, 1 - u ** p) ** (1 / p)
        return max(h * f, 0.0)

    def outline(self, dpx, M=120, ymax=None):
        top, bot = self.top + dpx, self.bottom - dpx
        ys = [top + (bot - top) * (1 - math.cos(math.pi * k / M)) / 2 for k in range(M + 1)]
        w = lambda Y: self.width(Y, dpx)
        right = [(self.cx + w(Y), Y) for Y in ys]
        left = [(self.cx - w(Y), Y) for Y in reversed(ys[1:-1])]
        pts = right + left
        if ymax is not None:
            pts = [p for p in pts if p[1] <= ymax]
            i = max(k for k, p in enumerate(pts) if p[0] >= self.cx)
            pts = pts[:i + 1] + [(self.cx + w(ymax), ymax), (self.cx - w(ymax), ymax)] + pts[i + 1:]
        return pts

    def add(self, key, bm):
        me = bpy.data.meshes.new("tmp")
        bm.to_mesh(me); bm.free()
        dst = self.parts.setdefault(key, bmesh.new())
        dst.from_mesh(me)
        bpy.data.meshes.remove(me)

    # ── body ──
    def depth(self, Y):
        """Thickness down the centre line at crop row Y (world units)."""
        p = self.dprof
        if Y <= p[0][0]: return p[0][1]
        if getattr(self, "depth_spline", False):
            return self._pchip(Y)
        for (y0, d0), (y1, d1) in zip(p, p[1:]):
            if Y <= y1:
                t = (1 - math.cos(math.pi * (Y - y0) / (y1 - y0))) / 2
                return d0 + (d1 - d0) * t
        return p[-1][1]

    def _pchip(self, Y):
        """Monotone cubic through the depth profile: flat only at its peaks and valleys. The cosine ease
        above is flat at every control row, which terraces a densely sampled profile into ripples."""
        p = self.dprof
        if getattr(self, "_pchip_for", None) is not p:
            xs = [a for a, _ in p]; ys = [b for _, b in p]
            h = [x1 - x0 for x0, x1 in zip(xs, xs[1:])]
            d = [(y1 - y0) / hh for y0, y1, hh in zip(ys, ys[1:], h)]
            m = [d[0]] + [0.0] * (len(p) - 2) + [d[-1]]
            for i in range(1, len(p) - 1):
                if d[i - 1] * d[i] > 0:
                    w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
                    m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
            self._pchip_for, self._pchip_m = p, m
        m = self._pchip_m
        if Y >= p[-1][0]: return p[-1][1]
        for i, ((y0, d0), (y1, d1)) in enumerate(zip(p, p[1:])):
            if Y <= y1:
                hh = y1 - y0; t = (Y - y0) / hh
                return ((2 * t ** 3 - 3 * t ** 2 + 1) * d0 + (t ** 3 - 2 * t ** 2 + t) * hh * m[i]
                        + (-2 * t ** 3 + 3 * t ** 2) * d1 + (t ** 3 - t ** 2) * hh * m[i + 1])
        return p[-1][1]

    def bump(self, X, Y):
        """Extra back height from raised battery spines, blended in with smoothsteps."""
        def ss(t):
            t = min(max(t, 0.0), 1.0)
            return t * t * (3 - 2 * t)
        h = 0.0
        for b in self.bumps:
            hw, y0, y1, H, sw = b[:5]
            xo = b[5] if len(b) > 5 else 0.0
            crown = b[6] if len(b) > 6 else 0.0
            u = min(abs(X - self.cx - xo) / (hw + sw / 2), 1.0)
            H = H * (1 + crown * (1 - u * u))
            # overlapping bumps (a boss flowing into a spine) take the higher of the two, not the sum
            h = max(h, H * ss((hw + sw / 2 - abs(X - self.cx - xo)) / sw) * ss((Y - y0 + sw / 2) / sw) * ss((y1 - Y + sw / 2) / sw))
        k = getattr(self, "field_k", 0.0)
        for fld in getattr(self, "fields", ()):
            v = fld(X, Y)
            # field_k: a smooth max, so overlapping pads meet in a fillet rather than a sharp crease;
            # the fillet never lifts bare shell (it is capped by the lower of the two heights)
            d = abs(h - v)
            h = max(h, v) + (min(k * (1 - d / k) ** 2 / 4, h, v) if k and d < k else 0.0)
        # creases: narrow grooves across the pads, (row, half width px, share of the height cut away at
        # the sides, share cut on the centre line): deep from behind, only a slight notch in profile
        for Yc, hw_, cut, mid in getattr(self, "creases", ()):
            u = (Y - Yc) / hw_
            if abs(u) < 1:
                f = min(abs(X - self.cx) / 110, 1.0) ** 2
                h *= 1 - (mid + (cut - mid) * f) * (1 - u * u) ** 2
        return h

    def body(self, dprof, E=0.55, back=None, split=None, Re=60, window=None, bumps=(), bevel=None):
        """Flat key face with a rounded front edge, straight side walls, and a back that domes
        from E x depth at the edge to the full depth down the centre line.
        dprof: [(crop row, centre thickness)], read off side photos or published depth.
        back: material of the back shell when it differs from the top (the two-tone Charter remotes);
        split: where that shell starts, as a fraction of the depth.
        window: (crop row, material) - a smoked IR window wrapping the top end down to that row.
        bevel: (corners, soften) for edge_profile - a faceted edge round the key face instead of the round-over."""
        self.dprof, self.E, self.bumps = dprof, E, list(bumps)
        fmax = max([f.H for f in getattr(self, "fields", ())] or [0])
        self.front = -(max(d for _, d in dprof) + max([b[3] for b in bumps] + [fmax] or [0])) / 2
        f0, D = self.front, self.depth
        base = self.outline(0, M=getattr(self, "M", 120))
        groups = []          # (material, [rings])
        cur = [self.body_mat, []]
        tags, flat = {}, []
        def push(ring, tag=None):
            cur[1].append(ring); flat.append(ring)
            if tag: tags[tag] = len(flat) - 1
        for inset, dz in (edge_profile(*bevel) if bevel else
                          [(R * (1 - math.sin(math.radians(a))), R * (1 - math.cos(math.radians(a)))) for a in range(0, 91, 15)]):
            pts = self.outline(inset / self.s, M=getattr(self, "M", 120))
            push([(x, f0 + dz, z) for x, z in (self.W(*q) for q in pts)])
        if back and split:
            ring = [(x, f0 + split * D(Y), z) for (X, Y), (x, z) in zip(base, (self.W(*q) for q in base))]
            push(ring)
            groups.append(cur); cur = [back, [ring]]
        span = self.bottom - self.top
        # rings step in across the width; the first few follow the rounded edge closely
        step = getattr(self, "cs_step", 0.04)
        cs = [math.cos(math.radians(a)) for a in (0, 12, 24, 36)] + [0.78 - step * k for k in range(round(0.76 / step) + 1)] + [0.0]
        D_end = getattr(self, "end_remap", None)
        ss = lambda t: 0.0 if t <= 0 else 1.0 if t >= 1 else t * t * (3 - 2 * t)
        for k, c in enumerate(cs):
            e = Re * (1 - c)
            ring = []
            for X, Y in base:
                if D_end:
                    # pull the rings in only near the two ends, so rows stay straight across the
                    # middle of the back (a fine feature across the pads otherwise aliases along them)
                    Yc = Y + e * (1 - ss((Y - self.top) / D_end)) - e * (1 - ss((self.bottom - Y) / D_end))
                else:
                    Yc = self.top + e + (Y - self.top) * (span - 2 * e) / span
                Xc = self.cx + (X - self.cx) * c
                x, z = self.W(Xc, Yc)
                ring.append((x, f0 + D(Yc) * (E + (1 - E) * math.sqrt(1 - c * c)) + self.bump(Xc, Yc), z))
            push(ring, "back%d" % k)
        groups.append(cur)
        for gi, (mat, rings) in enumerate(groups):
            # the last ring sits on the centre line, so the back closes without a cap
            self.add(mat, loft(rings, gi == 0, False))
        if window:
            Ycut, mat = window[:2]
            r0 = window[2] if len(window) > 2 else 4      # first ring: 0 also covers the key face
            r1 = window[3] if len(window) > 3 else 2      # last back ring it reaches
            inside = [Y < Ycut for X, Y in base]
            n = len(base)
            start = next(i for i in range(n) if inside[i] and not inside[i - 1])
            idx = []
            i = start
            while inside[i]:
                idx.append(i); i = (i + 1) % n
                if i == start: break
            # rings from just round the front edge to part way up the back dome
            sel = flat[r0:tags["back%d" % r1] + 1]
            zc = self.W(self.cx, Ycut + 120)[1]
            strips = []
            for k, ring in enumerate(sel):
                pts = []
                lift = 0.0016 * max(0.0, 1 - (r0 + k) / 4)   # rings on or near the face stand off it
                for i in idx:
                    x, y, z = ring[i]
                    v = Vector((x, z - zc)); v = v.normalized() * 0.0016 if v.length > 1e-9 else v
                    pts.append((x + v.x, y - lift, z + v.y))
                strips.append(pts)
            bm = bmesh.new()
            vs = [[bm.verts.new(p) for p in row] for row in strips]
            for ra, rb in zip(vs, vs[1:]):
                for j in range(len(idx) - 1):
                    f = bm.faces.new([ra[j], ra[j + 1], rb[j + 1], rb[j]]); f.smooth = True
            if r0 == 0:
                # the flat of the key face above the cut, closing the band between its two sides
                row = strips[0]
                bm.faces.new([bm.verts.new(p) for p in row])
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            self.add(mat, bm)

    def backY(self, X, Y):
        """Height of the domed back at crop (X, Y), away from the very ends."""
        w = max(self.width(Y), 1e-3)
        f = min(abs(X - self.cx) / w, 1.0)
        return self.front + self.depth(Y) * (self.E + (1 - self.E) * math.sqrt(max(0.0, 1 - f * f))) + self.bump(X, Y)

    def plate(self, dpx, mat, h=0.005, ymax=None):
        """A raised face plate that follows the body outline, inset by dpx."""
        pts = [self.W(X, Y) for X, Y in self.outline(dpx, ymax=ymax)]
        self.prism(pts, self.front, h, h * 0.6, mat, embed=R)

    # ── back details: everything sits on the back surface (or on a hump top) ──
    def back_poly(self, pts_px, mat, h=0.0012, surf=None, sink=0.003, fine=False):
        """A thin patch, outline in crop px, draped over the back so it follows the dome."""
        surf = surf or self.backY
        P = dedupe(densify(pts_px, 10))
        cx = sum(p[0] for p in P) / len(P); cy = sum(p[1] for p in P) / len(P)
        rings = []
        def ring(sc, dy):
            out = []
            for X, Y in P:
                Xs, Ys = cx + (X - cx) * sc, cy + (Y - cy) * sc
                x, z = self.W(Xs, Ys)
                out.append((x, surf(Xs, Ys) + dy, z))
            return out
        rings.append(ring(1.0, -sink))
        scales = [1 - k / 12 for k in range(12)] + [0.03] if fine else (1.0, 0.8, 0.6, 0.4, 0.2, 0.05)
        for sc in scales:
            rings.append(ring(sc, h))
        self.add(mat, loft(rings, False, True, smooth=True))

    def back_skin(self, pts_px, mat, h=0.0012, sink=0.0015, surf=None, band=15.0, ring_step=1.5, grid=3.5,
                  edge_step=3.0, fine=(), fine_step=1.0):
        """A thin patch like back_poly, meshed for a surface with sharp features under it (a pad's rolled
        shoulder, a seam or crease cut across it). back_poly's rings shrink toward the centroid, so its
        inner triangles run long and thin, cut chords under any dip they span and print a fan of streaks
        pointing at the centre. Here: rings every ring_step px through the `band` px inside the outline,
        then a square grid `grid` px apart, with rows fine_step apart across each (Yc, half) band in
        `fine`, joined by a constrained Delaunay triangulation."""
        from mathutils.geometry import delaunay_2d_cdt
        surf = surf or self.backY
        P = dedupe(densify(pts_px, edge_step))
        pts = list(P)
        d = ring_step
        while d <= band + 1e-6:
            pts += offset_poly(P, d)
            d += ring_step
        core = offset_poly(P, band + 0.6 * grid)
        xs = [p[0] for p in core]; ys = [p[1] for p in core]
        Y = min(ys)
        while Y <= max(ys):
            X = min(xs)
            while X <= max(xs):
                if inside((X, Y), core): pts.append((X, Y))
                X += grid
            Y += fine_step if any(abs(Y - c) < w for c, w in fine) else grid
        V, _, F, orig, _, _ = delaunay_2d_cdt([Vector(p) for p in pts], [], [list(range(len(P)))], 1, 1e-4, True)
        at = {}
        for j, ids in enumerate(orig):
            for i in ids: at[i] = j
        bm = bmesh.new()
        def put(v, dy):
            x, z = self.W(v.x, v.y)
            return bm.verts.new((x, surf(v.x, v.y) + dy, z))
        top = [put(v, h) for v in V]
        for f in F:
            try: bm.faces.new([top[i] for i in f]).smooth = True
            except ValueError: pass
        rim = [top[at[i]] for i in range(len(P))]
        foot = [put(V[at[i]], -sink) for i in range(len(P))]
        for i in range(len(P)):
            j = (i + 1) % len(P)
            try: bm.faces.new([rim[i], rim[j], foot[j], foot[i]]).smooth = True
            except ValueError: pass
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if sum(f.normal.y * f.calc_area() for f in bm.faces) < 0:   # the skin faces out of the back (+y)
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        self.add(mat, bm)

    def back_line(self, p0, p1, wpx, mat="inset", **kw):
        (X0, Y0), (X1, Y1) = p0, p1
        L_ = math.hypot(X1 - X0, Y1 - Y0)
        a = math.degrees(math.atan2(Y1 - Y0, X1 - X0))
        c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
        pts = [(u * c - v * s_ + (X0 + X1) / 2, u * s_ + v * c + (Y0 + Y1) / 2) for u, v in rrect(L_, wpx, wpx * 0.45, 2)]
        self.back_poly(pts, mat, **kw)

    def back_path(self, path_px, wpx, mat="inset", h=0.0015, sink=0.003, surf=None, closed=False, step=5):
        """One continuous seam ribbon along a path, sampled finely so it never breaks into dashes."""
        surf = surf or self.backY
        P = []
        n = len(path_px)
        for i in range(n if closed else n - 1):
            (x0, y0), (x1, y1) = path_px[i], path_px[(i + 1) % n]
            k = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
            P += [(x0 + (x1 - x0) * j / k, y0 + (y1 - y0) * j / k) for j in range(k)]
        if not closed: P.append(path_px[-1])
        P = dedupe(P) if closed else P
        m = len(P)
        rows = [[], [], [], []]
        for i in range(m):
            a = P[i - 1] if (closed or i > 0) else P[i]
            b = P[(i + 1) % m] if (closed or i < m - 1) else P[i]
            tx, ty = b[0] - a[0], b[1] - a[1]
            l = math.hypot(tx, ty) or 1.0
            nx, ny = -ty / l * wpx / 2, tx / l * wpx / 2
            for row, (sx, dy) in zip(rows, ((1, -sink), (1, h), (-1, h), (-1, -sink))):
                X, Y = P[i][0] + sx * nx, P[i][1] + sx * ny
                x, z = self.W(X, Y)
                row.append((x, surf(X, Y) + dy, z))
        bm = bmesh.new()
        vs = [[bm.verts.new(p) for p in row] for row in rows]
        for ra, rb in zip(vs, vs[1:]):
            for j in range(m if closed else m - 1):
                f = bm.faces.new([ra[j], ra[(j + 1) % m], rb[(j + 1) % m], rb[j]]); f.smooth = True
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        self.add(mat, bm)

    def back_loop(self, pts_px, wpx, mat="inset", **kw):
        """A seam groove drawn round a closed outline."""
        self.back_path(pts_px, wpx, mat, closed=True, **kw)

    def back_text(self, s, X, Y, cap, mat, font="bold", surf=None, h=0.0012, left=False):
        """left: X is where the line starts as read from behind (it runs toward smaller crop X), for small print."""
        surf = surf or self.backY
        # one flat plane at the highest point under the whole word, so no glyph sinks into a lobe or curve
        half = len(max(s.splitlines(), key=len)) * cap * 0.33
        cx = X - half if left else X
        yb = max(surf(cx + half * k / 6, Y + dy) for k in range(-6, 7) for dy in (-cap * 0.5, 0, cap * 0.5))
        cu = bpy.data.curves.new("t", "FONT")
        cu.body = s; cu.font = FONTS[font]
        cu.align_x = "LEFT" if left else "CENTER"; cu.align_y = "CENTER"
        size = cap * self.s / 0.716
        cu.size = 1.0; cu.resolution_u = 3
        e = 0.004
        cu.extrude = e / size
        ob = bpy.data.objects.new("t", cu)
        bpy.context.scene.collection.objects.link(ob)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
        x, z = self.W(X, Y)
        # read from behind: turn the front-facing text half way round the vertical axis
        m = (Matrix.Translation((x, yb + h - e, z)) @ Matrix.Rotation(math.pi, 4, "Z")
             @ Matrix.Rotation(math.radians(90), 4, "X") @ Matrix.Scale(size, 4))
        me.transform(m)
        bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
        for f in bm.faces: f.smooth = False
        self.add(mat, bm)

    def hump(self, pts_px, Dtop, mat=None, b=0.03):
        """A raised battery spine on the back, flat on top at Dtop from the key face."""
        pts = [self.W(*p) for p in dedupe(densify(pts_px, 12))]
        y0 = self.front + 0.4 * min(self.depth(Y) for _, Y in pts_px) * self.E
        self.prism(pts, y0, Dtop - (y0 - self.front), b, mat or self.body_mat, embed=0, up=1)
        top = self.front + Dtop
        return lambda X, Y: top

    # ── generic prism: outline in world (x, z), base at y0, rising toward -Y ──
    def prism(self, pts, y0, H, b, mat, smooth=True, embed=0.02, up=-1):
        """up=-1 rises toward the key face side (-Y); up=1 rises off the back."""
        pts = dedupe(pts)
        # the top rounding steps inward by b; past the tightest corner radius the top face folds over itself
        b = min(b, 0.9 * min_corner_radius(pts))
        rings = [[(x, y0 - up * embed, z) for x, z in pts]]
        rings.append([(x, y0 + up * (H - b), z) for x, z in pts])
        if b > 0:
            for a in (30, 60, 90):
                ph = math.radians(a)
                ins = offset_poly(pts, b * (1 - math.cos(ph)))
                rings.append([(x, y0 + up * ((H - b) + b * math.sin(ph)), z) for x, z in ins])
        else:
            rings.append([(x, y0 + up * H, z) for x, z in pts])
        self.add(mat, loft(rings, False, True, smooth=smooth))
        return y0 + up * H

    def place(self, pts, X, Y, rot=0):
        c, s_ = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        return [self.W(X + u * c - v * s_, Y + u * s_ + v * c) for u, v in pts]

    def flat(self, pts_px, X, Y, rot, y0, mat, h=0.0018):
        self.prism(self.place(pts_px, X, Y, rot), y0, h, 0, mat, smooth=False, embed=0.0004)

    # ── keys ──
    def key(self, kind, X, Y, w, h=None, mat="blackkey", rot=0, H=KH, label=None, lmat="legend", cap=None,
            icon=None, isz=None, imat=None, font="bold", lrot=None, y0=None, outline=None, pts=None):
        h = w if h is None else h
        y0 = self.front if y0 is None else y0
        if mat == "blackkey":
            mat = getattr(self, "keymat", mat)
        base = pts if pts is not None else shape(kind, w, h)
        if outline:  # white rim under a darker key, like the Big Button remotes
            omat, opx = outline
            self.prism(self.place(offset_poly(base, -opx), X, Y, rot), y0, H * 0.85, 0.006, omat)
        top = self.prism(self.place(base, X, Y, rot), y0, H, min(0.009, H * 0.35), mat)
        if label:
            self.text(label, X, Y, cap or h * 0.3, lmat, rot if lrot is None else lrot, top, font)
        if icon:
            self.icon(icon, X, Y, isz or min(w, h) * 0.55, top, imat or lmat, rot)
        return top

    def arcs(self, X, Y, r1, r2, mat, gap=5, H=KH, icons=None, imat="legend", isz=26, spans=None, outline=None):
        spans = spans or {"up": (-135, -45), "right": (-45, 45), "down": (45, 135), "left": (135, 225)}
        tops = {}
        for name, (a0, a1) in spans.items():
            pts = sector(r1, r2, a0 + gap, a1 - gap)
            tops[name] = self.key(None, X, Y, 1, mat=mat, H=H, pts=pts, outline=outline)
            if icons:
                am = math.radians((a0 + a1) / 2)
                rm = (r1 + r2) / 2
                self.icon(icons[name], X + rm * math.cos(am), Y + rm * math.sin(am), isz, tops[name], imat)
        return tops

    # ── text ──
    def text(self, s, X, Y, cap, mat, rot=0, y0=None, font="bold", ext=0.0012, offset=0.0, thick=None):
        y0 = self.front if y0 is None else y0
        cu = bpy.data.curves.new("t", "FONT")
        cu.body = s
        cu.font = FONTS[font]
        cu.align_x = "CENTER"; cu.align_y = "CENTER"
        size = cap * self.s / 0.716
        cu.size = 1.0
        cu.space_line = 0.95
        cu.resolution_u = 3
        e = (thick / 2) if thick else ext
        cu.extrude = e / size
        cu.offset = offset
        cu.fill_mode = "BOTH"
        ob = bpy.data.objects.new("t", cu)
        bpy.context.scene.collection.objects.link(ob)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
        x, z = self.W(X, Y)
        m = (Matrix.Translation((x, y0 - e + 0.0004, z)) @ Matrix.Rotation(math.radians(rot), 4, "Y")
             @ Matrix.Rotation(math.radians(90), 4, "X") @ Matrix.Scale(size, 4))
        me.transform(m)
        bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
        for f in bm.faces: f.smooth = False
        self.add(mat, bm)

    # ── strokes and icons ──
    def stroke(self, path, width, y0, mat, h=0.0018, closed=False):
        """A flat ribbon along a path of crop px points."""
        P = [Vector(p) for p in path]
        left, right = [], []
        n = len(P)
        for i in range(n):
            if closed:
                a, b = P[i - 1], P[(i + 1) % n]
            else:
                a, b = P[max(i - 1, 0)], P[min(i + 1, n - 1)]
            t = (b - a).normalized()
            nrm = Vector((-t.y, t.x)) * (width / 2)
            left.append(P[i] + nrm); right.append(P[i] - nrm)
        if closed:
            A = [(x, y0 + 0.0004, z) for x, z in (self.W(*p) for p in left)]
            B = [(x, y0 + 0.0004, z) for x, z in (self.W(*p) for p in right)]
            A2 = [(x, y0 - h, z) for x, z in (self.W(*p) for p in left)]
            B2 = [(x, y0 - h, z) for x, z in (self.W(*p) for p in right)]
            self.add(mat, loft([A, A2, B2, B], False, False, smooth=False))
            return
        poly = [self.W(*p) for p in left] + [self.W(*p) for p in reversed(right)]
        self.prism(poly, y0, h, 0, mat, smooth=False, embed=0.0004)

    def arcpath(self, X, Y, r, a0, a1, n=24):
        return [(X + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), Y + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]

    def icon(self, kind, X, Y, sz, y0, mat, rot=0):
        f = lambda pts, x=X, y=Y: self.flat(pts, x, y, rot, y0, mat)
        u = sz
        if kind == "power":
            self.stroke(self.arcpath(X, Y + u * 0.05, u * 0.34, -55, 235), u * 0.11, y0, mat)
            self.stroke([(X, Y - u * 0.45), (X, Y - u * 0.02)], u * 0.11, y0, mat)
        elif kind == "input":
            self.stroke(self.arcpath(X, Y, u * 0.36, 0, 360, 32)[:-1], u * 0.1, y0, mat, closed=True)
            f(ellipse(u * 0.25, u * 0.25, 20))
        elif kind == "play": f(play_shape(u * 0.7, u * 0.8))
        elif kind == "ff": f(ff_shape(u * 0.95, u * 0.62))
        elif kind == "rew": f(rew_shape(u * 0.95, u * 0.62))
        elif kind == "stop": f(rrect(u * 0.55, u * 0.55, u * 0.06))
        elif kind == "pause":
            f(rrect(u * 0.16, u * 0.6, u * 0.03), X - u * 0.15); f(rrect(u * 0.16, u * 0.6, u * 0.03), X + u * 0.15)
        elif kind == "rec": f(ellipse(u * 0.55, u * 0.55, 28))
        elif kind == "dot": f(ellipse(u * 0.4, u * 0.4, 24))
        elif kind == "ringred":
            self.stroke(self.arcpath(X, Y, u * 0.33, 0, 360, 32)[:-1], u * 0.16, y0, mat, closed=True)
        elif kind in ("up", "down", "left", "right"):
            a = {"up": 0, "right": 90, "down": 180, "left": 270}[kind]
            self.flat(tri(u * 0.7, u * 0.55, 2), X, Y, rot + a, y0, mat)
        elif kind in ("cup", "cdown", "cleft", "cright"):
            a = {"cup": 0, "cright": 90, "cdown": 180, "cleft": 270}[kind] + rot
            c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
            pts = [(-0.38, 0.18), (0, -0.2), (0.38, 0.18)]
            self.stroke([(X + (px * c - py * s_) * u, Y + (px * s_ + py * c) * u) for px, py in pts], u * 0.1, y0, mat)
        elif kind in ("dleft", "dright"):
            sg = -1 if kind == "dleft" else 1
            for off in (-0.16, 0.16):
                self.stroke([(X + (off - 0.12 * sg) * u, Y - 0.3 * u), (X + (off + 0.12 * sg) * u, Y), (X + (off - 0.12 * sg) * u, Y + 0.3 * u)], u * 0.09, y0, mat)
        elif kind == "plus":
            f(rrect(u * 0.62, u * 0.13, 1)); f(rrect(u * 0.13, u * 0.62, 1))
        elif kind == "minus": f(rrect(u * 0.62, u * 0.13, 1))
        elif kind == "search":
            self.stroke(self.arcpath(X - u * 0.07, Y - u * 0.07, u * 0.22, 0, 360, 28)[:-1], u * 0.1, y0, mat, closed=True)
            self.stroke([(X + u * 0.09, Y + u * 0.09), (X + u * 0.3, Y + u * 0.3)], u * 0.12, y0, mat)
        elif kind == "menu3":
            for dy in (-0.2, 0, 0.2): f(rrect(u * 0.5, u * 0.09, 1), X - u * 0.08, Y + dy * u)
            self.flat(tri(u * 0.28, u * 0.2, 1), X + u * 0.3, Y, 90, y0, mat)
        elif kind == "lines3":
            for dy in (-0.2, 0, 0.2): f(rrect(u * 0.56, u * 0.09, 1), X, Y + dy * u)
        elif kind == "opts":
            self.flat(tri(u * 0.26, u * 0.22, 1), X - u * 0.32, Y, 0, y0, mat)
            f(ellipse(u * 0.22, u * 0.22, 16))
            f(rrect(u * 0.2, u * 0.2, 1), X + u * 0.32)
        elif kind == "last":
            self.stroke(self.arcpath(X, Y, u * 0.42, 0, 360, 32)[:-1], u * 0.07, y0, mat, closed=True)
            self.stroke([(X - u * 0.12, Y), (X + u * 0.22, Y)], u * 0.1, y0, mat)
            self.flat(tri(u * 0.26, u * 0.22, 1), X - u * 0.18, Y, 270, y0, mat)
        elif kind == "mute":
            f(rrect(u * 0.14, u * 0.24, 1), X - u * 0.2)
            f(round_poly([(-0.13 * u, -0.08 * u), (0.12 * u, -0.28 * u), (0.12 * u, 0.28 * u), (-0.13 * u, 0.08 * u)], 1), X - u * 0.02)
            self.stroke([(X - u * 0.32, Y - u * 0.32), (X + u * 0.3, Y + u * 0.32)], u * 0.07, y0, mat)
        elif kind == "replay":
            self.stroke(self.arcpath(X, Y, u * 0.28, -60, 230), u * 0.09, y0, mat)
            self.flat(tri(u * 0.26, u * 0.22, 1), X - u * 0.2, Y - u * 0.22, -20, y0, mat)
        elif kind == "sun":
            f(ellipse(u * 0.3, u * 0.3, 18))
            for k in range(8):
                a = math.radians(45 * k)
                self.stroke([(X + math.cos(a) * u * 0.26, Y + math.sin(a) * u * 0.26), (X + math.cos(a) * u * 0.42, Y + math.sin(a) * u * 0.42)], u * 0.07, y0, mat)
        elif kind == "playpause":
            self.flat(play_shape(u * 0.32, u * 0.42), X - u * 0.17, Y, 0, y0, mat)
            f(rrect(u * 0.09, u * 0.4, 1), X + u * 0.12); f(rrect(u * 0.09, u * 0.4, 1), X + u * 0.26)
        elif kind == "dots3":
            for dx in (-0.28, 0, 0.28): f(ellipse(u * 0.17, u * 0.17, 16), X + dx * u)
        elif kind == "mic":
            f(rrect(u * 0.26, u * 0.46, u * 0.13), X, Y - u * 0.12)
            self.stroke(self.arcpath(X, Y - u * 0.06, u * 0.24, 0, 180, 16), u * 0.07, y0, mat)
            self.stroke([(X, Y + u * 0.18), (X, Y + u * 0.36)], u * 0.07, y0, mat)
            f(rrect(u * 0.28, u * 0.07, 1), X, Y + u * 0.37)
        elif kind == "home":
            f(round_poly([(0, -0.38 * u), (0.38 * u, -0.04 * u), (0.27 * u, -0.04 * u), (0.27 * u, 0.32 * u),
                          (0.08 * u, 0.32 * u), (0.08 * u, 0.1 * u), (-0.08 * u, 0.1 * u), (-0.08 * u, 0.32 * u),
                          (-0.27 * u, 0.32 * u), (-0.27 * u, -0.04 * u), (-0.38 * u, -0.04 * u)], 1.5))
        elif kind == "inputbox":
            self.stroke([(X - u * 0.08, Y - u * 0.16), (X - u * 0.08, Y - u * 0.3), (X + u * 0.38, Y - u * 0.3),
                         (X + u * 0.38, Y + u * 0.3), (X - u * 0.08, Y + u * 0.3), (X - u * 0.08, Y + u * 0.16)], u * 0.08, y0, mat)
            self.stroke([(X - u * 0.4, Y), (X + u * 0.12, Y)], u * 0.08, y0, mat)
            self.stroke([(X - u * 0.04, Y - u * 0.15), (X + u * 0.13, Y), (X - u * 0.04, Y + u * 0.15)], u * 0.08, y0, mat)
        elif kind == "uturn":
            arc = self.arcpath(X + u * 0.1, Y + u * 0.04, u * 0.19, -90, 90, 14)
            self.stroke([(X - u * 0.22, Y - u * 0.15)] + arc + [(X - u * 0.12, Y + u * 0.23)], u * 0.09, y0, mat)
            self.flat(tri(u * 0.3, u * 0.24, 1), X - u * 0.3, Y - u * 0.15, 270, y0, mat)
        elif kind == "larrow":
            self.stroke([(X - u * 0.3, Y), (X + u * 0.32, Y)], u * 0.09, y0, mat)
            self.stroke([(X - u * 0.04, Y - u * 0.26), (X - u * 0.3, Y), (X - u * 0.04, Y + u * 0.26)], u * 0.09, y0, mat)
        elif kind == "gear":
            self.stroke(self.arcpath(X, Y, u * 0.2, 0, 360, 28)[:-1], u * 0.15, y0, mat, closed=True)
            for k in range(8):
                a = 45 * k
                c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
                self.flat(rrect(u * 0.15, u * 0.15, 1), X + c * u * 0.32, Y + s_ * u * 0.32, a, y0, mat)
        elif kind in ("spk", "volup", "voldn", "mutex", "spkwave"):
            o = 0 if kind == "spk" else -0.12 * u
            f(rrect(u * 0.18, u * 0.26, 1), X - u * 0.21 + o)
            f(round_poly([(-0.13 * u, -0.08 * u), (0.12 * u, -0.28 * u), (0.12 * u, 0.28 * u), (-0.13 * u, 0.08 * u)], 1), X - u * 0.02 + o)
            if kind == "volup":
                f(rrect(u * 0.26, u * 0.07, 1), X + u * 0.28); f(rrect(u * 0.07, u * 0.26, 1), X + u * 0.28)
            elif kind == "voldn":
                f(rrect(u * 0.26, u * 0.07, 1), X + u * 0.28)
            elif kind == "mutex":
                self.stroke([(X + u * 0.16, Y - u * 0.13), (X + u * 0.4, Y + u * 0.13)], u * 0.07, y0, mat)
                self.stroke([(X + u * 0.16, Y + u * 0.13), (X + u * 0.4, Y - u * 0.13)], u * 0.07, y0, mat)
            elif kind == "spkwave":
                for rr in (0.16, 0.3):
                    self.stroke(self.arcpath(X + o, Y, u * rr, -45, 45, 10), u * 0.06, y0, mat)
        elif kind == "access":
            f(ellipse(u * 0.15, u * 0.15, 14), X, Y - u * 0.34)
            self.stroke([(X - u * 0.34, Y - u * 0.17), (X, Y - u * 0.11), (X + u * 0.34, Y - u * 0.17)], u * 0.08, y0, mat)
            self.stroke([(X, Y - u * 0.13), (X, Y + u * 0.08)], u * 0.11, y0, mat)
            self.stroke([(X - u * 0.2, Y + u * 0.4), (X, Y + u * 0.06), (X + u * 0.2, Y + u * 0.4)], u * 0.08, y0, mat)
        else:
            raise ValueError(kind)

    # ── logos ──
    def glyph_box(self, s, cap, font="bold"):
        """Bounds in crop px of centred text, relative to its anchor: (x0, x1, y_top, y_bot) per vertex list."""
        cu = bpy.data.curves.new("t", "FONT"); cu.body = s; cu.font = FONTS[font]
        cu.align_x = "CENTER"; cu.align_y = "CENTER"; cu.size = 1.0; cu.resolution_u = 2
        ob = bpy.data.objects.new("t", cu); bpy.context.scene.collection.objects.link(ob)
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        k = (cap * self.s / 0.716) / self.s
        pts = [(v.co.x * k, -v.co.y * k) for v in me.vertices]
        bpy.data.objects.remove(ob); bpy.data.curves.remove(cu); bpy.data.meshes.remove(me)
        return pts

    def spectrum(self, X, Y, cap, mat="legend", arrow="blue"):
        # Wordmark arrow: a small gap after the "m", about 0.6 x-height tall, centred on the x-height.
        self.text("Spectrum", X, Y, cap, mat, 0, None, "bold")
        pts = self.glyph_box("Spectrum", cap)
        x1 = max(p[0] for p in pts)
        m = [p for p in pts if p[0] > x1 - cap * 0.55]
        top, bot = min(p[1] for p in m), max(p[1] for p in m)
        xh = bot - top
        h = xh * 0.6
        w = h * 0.8
        self.flat(tri(h, w, 1), X + x1 + xh * 0.16 + w / 2, Y + (top + bot) / 2, 90, self.front, arrow)

    def charter(self, X, Y, cap, mat="teal", mark="lime", y0=None):
        y0 = self.front if y0 is None else y0
        self.text("Charter", X + cap * 0.55, Y, cap, mat, 0, y0, "reg")
        # the mark (Spectrum's lineup image): a slanted screen outline, open at its upper left, with two
        # wavy lines streaming through it from the left
        x0 = X + cap * 0.55 + min(p[0] for p in self.glyph_box("Charter", cap, "reg"))
        mx = x0 - cap * 0.72
        P = lambda u, v: (mx + u * cap, Y + v * cap)
        frame = [P(-0.22, -0.47), P(0.46, -0.52), P(0.06, 0.52), P(-0.40, 0.42), P(-0.31, -0.02)]
        self.stroke(frame, cap * 0.15, y0, mat)
        for dv in (-0.08, 0.1):
            wave = [P(-0.82 + 1.25 * k / 12, dv + 0.05 * math.sin(k / 12 * 2 * math.pi)) for k in range(13)]
            self.stroke(wave, cap * 0.09, y0 - 0.0003, mark)

    def twc(self, X, Y, u, mat="legend"):
        # Time Warner Cable's eye-and-spiral mark
        pts = []
        turns = 1.55
        for k in range(70):
            t = k / 69
            a = math.radians(-90 + 360 * turns * t)
            r = u * (0.06 + 0.3 * t)
            pts.append((X + r * math.cos(a), Y + r * math.sin(a)))
        self.stroke(pts, u * 0.07, self.front, mat)
        self.stroke(self.arcpath(X + u * 0.05, Y - u * 0.05, u * 0.52, 140, 330, 30), u * 0.08, self.front, mat)

    # ── export ──
    def export(self, path):
        col = bpy.data.collections.new(self.id)
        bpy.context.scene.collection.children.link(col)
        objs = []
        for key, bm in self.parts.items():
            me = bpy.data.meshes.new(f"{self.id} {key}")
            bm.to_mesh(me); bm.free()
            me.materials.append(material(key))
            ob = bpy.data.objects.new(MATS[key][0], me)
            col.objects.link(ob)
            objs.append(ob)
        for ob in bpy.context.scene.objects: ob.select_set(False)
        for ob in objs: ob.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
                                  export_apply=True, export_normals=True, export_texcoords=False,
                                  export_materials="EXPORT", export_cameras=False, export_lights=False)
        for ob in objs: bpy.data.objects.remove(ob)
        bpy.data.collections.remove(col)


# ───────────────────────── the six remotes ─────────────────────────

def rot_pts(pts, deg, X=0, Y=0):
    c, s_ = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [(X + u * c - v * s_, Y + u * s_ + v * c) for u, v in pts]

def door_outline(r, y0, y1, inset, rad=30, round_bottom=False):
    """A battery door outline that follows the body sides, inset by `inset` px."""
    ys = [y0 + (y1 - y0) * k / 16 for k in range(17)]
    right = [(r.cx + r.width(Y) - inset, Y) for Y in ys]
    left = [(r.cx - r.width(Y) + inset, Y) for Y in reversed(ys)]
    return round_poly(right + left, rad, 4)

def inside(pt, poly):
    x, y = pt; c = False
    n = len(poly)
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0): c = not c
    return c


class PadField:
    """A raised pad on the back, outline in crop px: H(Y) high on its plateau, with a rolled shoulder
    `edge` px wide (a pad no wider than 2 x edge has a round section). Precomputed on a grid so the body, its patches and its grooves can sample it fast."""
    def __init__(self, poly, H, edge, step=2.0):
        import numpy as np
        P = np.array(poly, dtype=float)
        x0, y0 = P[:, 0].min() - edge - 4, P[:, 1].min() - edge - 4
        x1, y1 = P[:, 0].max() + edge + 4, P[:, 1].max() + edge + 4
        gx = np.arange(x0, x1 + step, step); gy = np.arange(y0, y1 + step, step)
        GX, GY = np.meshgrid(gx, gy)
        pts = np.stack([GX.ravel(), GY.ravel()], 1)
        d2 = np.full(len(pts), np.inf); ins = np.zeros(len(pts), bool)
        for a, b in zip(P, np.roll(P, -1, 0)):
            ab = b - a; l2 = float(ab @ ab) or 1e-12
            t = np.clip(((pts - a) @ ab) / l2, 0.0, 1.0)
            d2 = np.minimum(d2, ((pts - (a + t[:, None] * ab)) ** 2).sum(1))
            if a[1] != b[1]:
                cross = (a[1] > pts[:, 1]) != (b[1] > pts[:, 1])
                xint = a[0] + (pts[:, 1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
                ins ^= cross & (pts[:, 0] < xint)
        d = np.sqrt(d2) * np.where(ins, 1.0, -1.0)
        # a rolled rubber shoulder: level with the shell at the outline and with the plateau `edge` in
        t = np.clip(d / edge, 0.0, 1.0)
        shoulder = t * t * (3 - 2 * t)
        Hrow = np.array([H(y) for y in gy])
        g = (shoulder.reshape(GX.shape) * Hrow[:, None])
        self.g = g.tolist(); self.x0, self.y0, self.step = x0, y0, step
        self.nx, self.ny = len(gx), len(gy)
        self.H = float(g.max())
        self.poly = [tuple(p) for p in poly]

    def __call__(self, X, Y):
        fx = (X - self.x0) / self.step; fy = (Y - self.y0) / self.step
        if fx < 0 or fy < 0 or fx >= self.nx - 1 or fy >= self.ny - 1:
            return 0.0
        i, j = int(fx), int(fy); u, v = fx - i, fy - j
        g0, g1 = self.g[j], self.g[j + 1]
        return (g0[i] * (1 - u) + g0[i + 1] * u) * (1 - v) + (g1[i] * (1 - u) + g1[i + 1] * u) * v


def mono_cubic(pts):
    """Monotone (Fritsch-Carlson) cubic through (x, y) points: C1, flat only at peaks and valleys,
    so a dense set of control rows gives a smooth curve, not the scallops a per-segment ease makes."""
    xs = [a for a, _ in pts]; ys = [b for _, b in pts]
    h = [x1 - x0 for x0, x1 in zip(xs, xs[1:])]
    d = [(y1 - y0) / hh for y0, y1, hh in zip(ys, ys[1:], h)]
    m = [d[0]] + [0.0] * (len(pts) - 2) + [d[-1]]
    for i in range(1, len(pts) - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    def f(x):
        if x <= xs[0]: return ys[0]
        if x >= xs[-1]: return ys[-1]
        for i in range(len(h)):
            if x <= xs[i + 1]:
                t = (x - xs[i]) / h[i]
                return ((2 * t ** 3 - 3 * t ** 2 + 1) * ys[i] + (t ** 3 - 2 * t ** 2 + t) * h[i] * m[i]
                        + (-2 * t ** 3 + 3 * t ** 2) * ys[i + 1] + (t ** 3 - t ** 2) * h[i] * m[i + 1])
    return f


def lobe_poly(ctrl, r_top, r_bot, cx=227, n=160):
    """Symmetric pad outline: half width through (Y, hw) control rows on a monotone cubic, both ends
    rounded off by elliptical caps r_top / r_bot px long."""
    y_top, y_bot = ctrl[0][0], ctrl[-1][0]
    spline = mono_cubic(ctrl)
    def hw(Y):
        w = spline(Y)
        for dist, rc in ((Y - y_top, r_top), (y_bot - Y, r_bot)):
            if dist < rc:
                w *= math.sqrt(max(0.0, 1 - ((rc - dist) / rc) ** 2))
        return w
    ys = [y_top + (y_bot - y_top) * (1 - math.cos(math.pi * k / n)) / 2 for k in range(n + 1)]
    right = [(cx + hw(Y), Y) for Y in ys]
    left = [(cx - hw(Y), Y) for Y in reversed(ys[1:-1])]
    return dedupe(right + left)


def vesica(c, ang, Lp, wp, n=8):
    """A pointed lens (one petal) from c, Lp long along angle `ang` (degrees), wp wide at its middle."""
    a, sg = Lp / 2, wp / 2
    Rr = (a * a + sg * sg) / (2 * sg)
    d, th = Rr - sg, math.asin(a / Rr)
    ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    vx, vy = -uy, ux
    mx, my = c[0] + ux * a, c[1] + uy * a
    pts = []
    for side, ts in ((1, [-th + 2 * th * k / n for k in range(n + 1)]), (-1, [th - 2 * th * k / n for k in range(1, n)])):
        for t in ts:
            u, v = Rr * math.sin(t), side * (Rr * math.cos(t) - d)
            pts.append((mx + u * ux + v * vx, my + u * uy + v * vy))
    return pts


def flowers(r, poly, pitch, Lp, wp, surf, margin, origin=(227, 0), skip=None, groove=3.4):
    """Discrete four-petal flowers (petals on the diagonals) on a square grid `pitch` px apart, with
    plain rubber between them, as moulded on the SR-002's grip pads. Each petal is a shallow dark
    recess with a groove round it; petals that would cross the pad's shoulder are left out."""
    shrunk = offset_poly(poly, margin)
    xs = [p[0] for p in shrunk]; ys = [p[1] for p in shrunk]
    ox, oy = origin
    n = 0
    for j in range(int((min(ys) - oy) // pitch) - 1, int((max(ys) - oy) // pitch) + 2):
        for i in range(int((min(xs) - ox) // pitch) - 1, int((max(xs) - ox) // pitch) + 2):
            C = (ox + i * pitch, oy + j * pitch)
            keep = {}
            for ang in (45, 135, 225, 315):
                ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
                pet = vesica((C[0] + ux * 1.6, C[1] + uy * 1.6), ang, Lp, wp)
                if all(inside(p, shrunk) for p in pet) and not (skip and any(skip(p) for p in pet)):
                    keep[ang] = pet
            # a flower cut by the pad's flank keeps its inner pair ("<" or ">"); a lone petal, or an
            # upper or lower pair, would read as a stray mark or a second door chevron
            if len(keep) < 2 or (len(keep) == 2 and set(keep) not in ({135, 225}, {45, 315})):
                continue
            for pet in keep.values():
                r.back_poly(pet, "petal", h=0.00025, sink=0.001, surf=surf)
                r.back_path(pet, groove, "inset", h=0.0005, sink=0.0012, surf=surf, closed=True, step=3)
                n += 1
    return n


def sr002():
    r = Remote("remote-sr002", 47, 1505, 227, [(47, 185), (1505, 185)], (75, 2.4), (90, 2.2), "graphite")
    # Back, measured off the owner's flat-on back photo (user_photo_6) and side photo (user_photo_7),
    # as shares of the length (Y = 47 + share x 1458) and of the body width (370 px). One moulded grip
    # spine in three parts split by narrow creases:
    #  - the top lobe, a broad domed paddle: tip at 9 %, 53 % wide at 16 %, 66 % at 20 %, 74 % at its
    #    widest near 27 %; its rounded bottom rolls down into the crease at 31 %
    #  - a round-section rib across 32.5-34.5 %, about half the width (the waist pinches in), tucked against
    #  - the lower lobe: bottle shoulders 71 % wide at 38-41 % with large corner radii, narrowing to
    #    half the width by 50 %, holding it to 86 %, then a full round end at 92 %
    # The three overlap into one spine; the two creases are cut across it (r.creases) rather than left
    # as bare shell, so the profile only notches there, as the side photo's does.
    # (half widths are to the outline; the rolled shoulder puts the visible edge about 8 px inside)
    top_lobe = lobe_poly([(178, 62), (215, 80), (250, 96), (280, 110), (310, 121), (339, 130), (375, 139),
                          (412, 144), (440, 145), (465, 142), (490, 136), (528, 124)], 70, 30)
    bar = round_poly([(227 - 92, 514), (227 + 92, 514), (227 + 92, 556), (227 - 92, 556)], 18, 6)
    # the rib's height runs on under both neighbours (hidden there by the taller lobes), with a round
    # crown peaking mid-rib and fully rounded ends, so from behind it is a rolled bar and in profile the
    # rib and the lower lobe's lip rise as one bump from the valley at 31 % to the crest at 35 %, with
    # only the photo's hairline kink at the crease; shoulders meeting edge to edge would sag into notches
    bar_field = round_poly([(227 - 92, 502), (227 + 92, 502), (227 + 92, 580), (227 - 92, 580)], 30, 8)
    low_lobe = lobe_poly([(541, 126), (585, 137), (615, 139), (645, 136), (680, 126), (720, 112), (760, 104),
                          (800, 101), (951, 100), (1150, 100), (1260, 99), (1300, 98), (1390, 98)], 60, 98)
    ease = lambda t: 0.0 if t <= 0 else 1.0 if t >= 1 else t * t * (3 - 2 * t)
    SEAM = 887
    # heights: the top lobe swells from its tip and rolls down at its bottom; the rib is a round
    # knuckle; the lower lobe starts at full height, is split at the battery door's seam, and melts
    # down toward its end so the profile tapers like the photo's instead of stepping
    split = lambda Y: 1 - 0.6 * max(0.0, 1 - ((Y - SEAM) / 11) ** 2) ** 2
    r.fields = [PadField(top_lobe, lambda Y: 0.004 + 0.022 * ease((Y - 178) / 110) - 0.004 * ease((Y - 440) / 90), 16),
                PadField(bar_field, lambda Y: 0.020 + 0.004 * max(0.0, 1 - ((Y - 540) / 24) ** 2), 30),
                PadField(low_lobe, lambda Y: 0.022 * (1 - ease((Y - 1300) / 140)) * split(Y), 16)]
    r.field_k = 0.0035
    # the creases either side of the rib cut deep toward the flanks, where they read from behind, and
    # barely on the centre line above; the one under the rib is a narrow undercut right across, a hairline
    # kink in profile like the photo's at 34.5 %
    r.creases = [(519, 8, 0.5, 0.04), (552, 3, 0.6, 0.05)]
    r.end_remap = 260
    r.M, r.cs_step = 640, 0.014
    r.keymat = "srkey"
    r.depth_spline = True
    # shell thickness down the centre line, fitted so body + pad follows the owner's side profile
    # (as a share of the thickest point, 0.321): a canoe-like top end (0.22 at 0 %, 0.47 at 2 %), the
    # upper hump at 0.97 near 15 %, a 0.86 valley above the rib, the rib and the lower lobe's rolled
    # top as one 0.93 knuckle at 34-35 %, a 0.83 valley at 42 %, the plateau from 50 % to 86 %, then a
    # stern that tapers 0.79 at 94 % and 0.60 at 98 %
    # (smoothed: the photo-traced ripples read as lumps on the page, so the profile is one rise, a long
    # gently climbing plateau and a tapered stern)
    r.body([(47, 0.07), (90, 0.17), (170, 0.235), (300, 0.255), (600, 0.262), (1000, 0.27),
            (1300, 0.266), (1420, 0.245), (1476, 0.195), (1505, 0.12)], E=0.5, window=(140, "irwin"))
    for pad in (top_lobe, bar, low_lobe):
        r.back_skin(offset_poly(pad, 2), "grip", h=0.0012, sink=0.0015,
                    fine=[(SEAM, 15), (519, 8), (552, 7)])
    lens = [(227 + 0.8 * r.width(Y), Y) for Y in range(78, 134, 4)] + [(227 - 0.8 * r.width(Y), Y) for Y in range(130, 74, -4)]
    r.back_poly(lens, "irwin", h=0.0008)
    # discrete four-petal flowers on the two lobes (none on the rib); the door's chevron interrupts
    # them just below the seam, and the seam itself splits the pad
    # (the grip skin stands 1.2 thou proud, enough to clear the body's facets on the shoulders)
    lift = lambda X, Y: r.backY(X, Y) + 0.0012
    vbox = lambda p: 200 <= p[0] <= 254 and 898 <= p[1] <= 950
    seam = lambda p: abs(p[1] - SEAM) < 4.5
    r.flower_count = sum(flowers(r, pad, 67, 39, 15, lift, 19, origin=(227, SEAM - 33.5),
                                 skip=lambda p: vbox(p) or seam(p)) for pad in (top_lobe, low_lobe))
    r.back_path([(209, 913), (227, 934), (245, 913)], 6, "inset", h=0.0008, sink=0.0012, surf=lift, step=2)
    r.back_path([(227 - 186, SEAM), (227 + 186, SEAM)], 5)
    for t, x in (("TV", 106), ("INPUT", 226), ("ALL", 346)): r.text(t, x, 113, 9, "legend")
    for t, x in (("VOL", 106), ("SEARCH", 226), ("CH | PG", 346)): r.text(t, x, 215, 9, "legend")
    r.key("circle", 106, 160, 72, icon="power", isz=46)
    r.key("circle", 226, 152, 48, icon="input", isz=30)
    r.key("circle", 346, 160, 72, icon="power", isz=46)
    # VOL and CH: one continuous rocker bar each, with two shallow grooves across it
    # the middle of each rocker is printed MUTE / LAST, not an icon
    for x, icons in ((106, ("plus", "MUTE", "minus")), (346, ("cup", "LAST", "cdown"))):
        top = r.key("rrect", x, 361, 68, 264)
        for y in (316, 406):
            r.stroke([(x - 30, y), (x + 30, y)], 3, top + 0.0006, "inset", h=0.0008)
        for y, ic in zip((272, 361, 450), icons):
            if ic.isupper():
                r.text(ic, x, y, 13, "legend", 0, top)
            else:
                r.icon(ic, x, y, 36, top, "legend")
    r.key("circle", 226, 262, 72, icon="search", isz=42)
    r.key("circle", 226, 362, 72, label="DVR", cap=14)
    r.key("circle", 226, 460, 72, icon="playpause", isz=40)
    for t, x, y in (("GUIDE", 106, 566), ("INFO", 346, 566), ("BACK", 106, 800), ("EXIT", 346, 800)):
        r.key("circle", x, y, 74, label=t, cap=12)
    # D-pad: a rounded diamond with a blue rim, four rocker zones and a raised OK
    r.key("diamond", 226, 682, 214, mat="ring", H=0.018)
    top = r.key("diamond", 226, 682, 202, H=0.03)
    for a in (45, 135, 225, 315):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        r.stroke([(226 + c * 55, 682 + s * 55), (226 + c * 136, 682 + s * 136)], 3, top, "inset", h=0.001)
    r.key("circle", 226, 682, 100, H=0.046, label="OK", cap=18)
    r.icon("cup", 226, 600, 38, top, "legend"); r.icon("cdown", 226, 765, 38, top, "legend")
    r.icon("dleft", 140, 682, 40, top, "ring"); r.icon("dright", 312, 682, 40, top, "ring")
    r.key("rect", 110, 903, 80, 50, icon="opts", isz=44)
    r.text("OPTIONS", 110, 944, 8, "legend")
    r.key("circle", 226, 903, 94, mat="inset", H=0.012)
    r.key("circle", 226, 903, 84, mat="sky", icon="lines3", isz=50)
    r.text("MENU", 226, 964, 8, "legend")
    r.key("rect", 343, 903, 80, 50, label="REC", lmat="red", cap=12)
    subs = {"2": "ABC", "3": "DEF", "4": "GHI", "5": "JKL", "6": "MNO", "7": "PQRS", "8": "TUV", "9": "WXYZ"}
    for i, n in enumerate("123456789"):
        x, y = (106, 226, 346)[i % 3], (1018, 1112, 1206)[i // 3]
        r.key("circle", x, y, 72, label=n, cap=24)
        if n in subs: r.text(subs[n], x, y + 48, 8, "legend")
    r.key("circle", 226, 1300, 72, label="0", cap=24)
    r.stroke([(217, 1343), (217, 1350), (235, 1350), (235, 1343)], 2.4, r.front, "legend")   # the space bracket under 0
    # the wordmark is molded gloss-on-matte, not printed white
    r.spectrum(218, 1410, 34, mat="raised", arrow="raised")
    return r


def silver():
    r = Remote("remote-1060bc", 45, 1510, 234, [(45, 206), (300, 206), (700, 195), (900, 184), (1300, 186), (1510, 190)],
               (95, 2.4), (120, 2.2), "silver")
    # depth from the C4000 listing (8 x 2.2 x 1.4 in) at the deepest point, which is the raised
    # battery spine running from a quarter of the way down to the bottom end (back photos)
    r.body([(45, 0.22), (300, 0.235), (700, 0.255), (1000, 0.265), (1300, 0.26), (1510, 0.235)],
           E=0.55, back="charcoal", split=0.42, window=(115, "irwin"),
           bumps=[(100, 250, 400, 0.045, 160), (88, 300, 1470, 0.04, 120)])   # domed oval boss flowing into the spine
    r.plate(16, "silverface", 0.006)
    # battery door 45 % of the width over 49-91 % of the length; the lower third tapers to a rounded
    # shield point, with the latch at 87 % in a round recess
    door = [(234 + x, 1070 + y) for x, y in round_poly(
        [(-86, -305), (86, -305), (86, 100), (60, 210), (0, 305), (-60, 210), (-86, 100)], 26, 4)]
    r.back_poly(door, "door", h=0.0009, sink=0.002, fine=True)
    r.back_loop(door, 4)
    r.back_poly([(234 + x, 1320 + y) for x, y in ellipse(58, 58, 28)], "inset", h=0.0014)
    r.back_poly([(234 + x, 1320 + y) for x, y in rrect(34, 20, 6)], "charcoal", h=0.0035)
    # white print across the flat top of the back
    r.back_text("Made in China", 234, 108, 20, "legend", font="reg")
    F = r.front - 0.006
    K = dict(y0=F)
    r.text("SYSTEM", 112, 82, 8, "ink", -8, F)          # printed above the ON/OFF key, as on the remote
    r.key("pill", 114, 108, 92, 38, mat="whitekey", rot=-8, label="ON/OFF", lmat="red", cap=13, **K)
    r.key("pill", 234, 88, 80, 30, mat="graykey", label="SET UP", cap=9, **K)
    r.key("pill", 354, 108, 92, 38, mat="red", rot=8, label="POWER", cap=13, **K)
    for t, x, y in (("AUX", 92, 178), ("DVD", 185, 152), ("TV", 283, 152), ("CBL", 376, 178)):
        r.key("circle", x, y, 50, mat="whitekey", label=t, lmat="ink", cap=11, **K)
    r.key("pill", 234, 207, 86, 28, mat="blue", label="MENU", cap=9, **K)
    r.key("pill", 132, 248, 94, 34, mat="blue", rot=-40, label="GUIDE", cap=9, **K)
    r.key("pill", 336, 248, 94, 34, mat="blue", rot=40, label="INFO", cap=9, **K)
    for name, (a0, a1) in {"up": (-128, -52), "right": (-38, 38), "down": (52, 128), "left": (142, 218)}.items():
        top = r.key(None, 234, 342, 1, mat="graykey", pts=sector(52, 98, a0, a1), y0=F)
        am = math.radians((a0 + a1) / 2)
        r.icon(name, 234 + 75 * math.cos(am), 342 + 75 * math.sin(am), 36, top, "legend")
    r.key("oval", 234, 345, 96, 66, mat="blue", H=0.036, label="OK\nSELECT", cap=11, **K)
    r.key("pill", 88, 340, 36, 92, mat="blue", label="PAGE +", lrot=-90, cap=8, **K)
    r.key("pill", 380, 340, 36, 92, mat="blue", label="PAGE –", lrot=90, cap=8, **K)
    r.key("circle", 104, 413, 46, mat="blue", label="EXIT", cap=8, **K)
    r.key("circle", 365, 413, 46, mat="blue", label="LAST", cap=8, **K)
    r.key("tri", 150, 465, 44, 38, mat="yellow", label="A", lmat="ink", cap=11, **K)
    r.key("rect", 207, 488, 36, 36, mat="blue", label="B", cap=11, **K)
    r.key("circle", 262, 488, 40, mat="red", label="C", cap=11, **K)
    r.key("diamond", 320, 460, 32, mat="green", label="D", cap=11, **K)
    for x, t in ((110, "VOL"), (355, "CH")):
        top = r.key("pill", x, 578, 56, 132, mat="graykey", label=t, cap=9, **K)
        r.icon("plus", x, 540, 26, top, "legend"); r.icon("minus", x, 616, 26, top, "legend")
    r.key("rrect", 180, 558, 62, 40, mat="blue", icon="minus", isz=30, **K)
    r.key("rrect", 285, 558, 62, 40, mat="blue", icon="plus", isz=30, **K)
    r.text("DAY", 232, 560, 8, "ink", 0, F)
    r.key("pill", 232, 628, 122, 50, mat="green", label="ON DEMAND", cap=12, **K)
    r.key("pill", 130, 684, 86, 32, mat="graykey", label="MUTE", cap=9, **K)
    r.key("pill", 337, 684, 86, 32, mat="graykey", label="FAV", cap=9, **K)
    r.key("rrect", 130, 734, 86, 40, icon="replay", isz=36, **K)
    r.key("pill", 232, 730, 98, 46, mat="green", label="MY DVR", cap=13, **K)
    r.key("rrect", 337, 734, 86, 40, label="LIVE", cap=9, **K)
    for t, x in (("REW", 130), ("PLAY", 232), ("FWD", 337)): r.text(t, x, 775, 8, "ink", 0, F)
    r.key("rrect", 130, 804, 84, 40, icon="rew", isz=40, **K)
    r.key("rrect", 232, 804, 104, 40, icon="play", isz=40, **K)
    r.key("rrect", 337, 804, 84, 40, icon="ff", isz=40, **K)
    for t, x in (("STOP", 130), ("PAUSE", 232), ("REC", 337)): r.text(t, x, 845, 8, "ink", 0, F)
    r.key("rect", 130, 878, 50, 50, icon="stop", isz=40, **K)
    r.key("rect", 232, 878, 50, 50, icon="pause", isz=40, **K)
    r.key("circle", 337, 878, 54, mat="red", icon="rec", isz=40, **K)
    r.stroke([(96, 915), (372, 915)], 3, F, "silver")
    labels = ["1", "2 abc", "3 def", "4 ghi", "5 jkl", "6 mno", "7 pqrs", "8 tuv", "9 wxyz", "INPUT", "0 _", "#"]
    for i, t in enumerate(labels):
        r.key("pill", (130, 232, 330)[i % 3], (943, 1007, 1072, 1137)[i // 3], 82, 34, mat="graykey", label=t, cap=11, **K)
    r.text("SHIFT", 130, 1110, 8, "ink", 0, F); r.text("ASPECT", 330, 1110, 8, "ink", 0, F)
    r.stroke([(96, 1165), (372, 1165)], 3, F, "silver")
    r.text("PICTURE-IN-PICTURE", 234, 1180, 7, "ink", 0, F)
    r.stroke([(96, 1180), (150, 1180)], 2, F, "ink"); r.stroke([(318, 1180), (372, 1180)], 2, F, "ink")
    for t, x in (("ON-OFF", 112), ("SWAP", 185), ("MOVE", 267)):
        r.key("circle", x, 1212, 42, label=t, cap=6, **K)
    r.key("circle", 348, 1212, 42, icon="plus", isz=28, **K)
    r.key("circle", 115, 1277, 46, **K)
    r.text("VIDEO", 115, 1244, 7, "ink", 0, F); r.text("SOURCE", 115, 1308, 7, "ink", 0, F)
    r.key("circle", 348, 1277, 42, icon="minus", isz=28, **K)
    r.text("PIP CH", 348, 1245, 7, "ink", 0, F)
    r.stroke([(96, 1312), (372, 1312)], 3, F, "silver")
    r.charter(262, 1407, 40, y0=F)
    return r


def clikr5():
    r = Remote("remote-clikr5", 40, 1505, 212, [(40, 181), (700, 184), (1505, 181)], (181, 2), (181, 2), "charcoal")
    # thin flat body with a raised battery spine down the back (photos; no published depth)
    # back: a narrow perforated spine (55 % of the width) down the upper half, then a wider, taller
    # stadium-shaped battery bulge (70 %) from 48 to 97 %, so the side profile steps out
    # flat key face: a thin stepped ledge just inside the edge, then a narrow chamfer down to straight sides (photos)
    r.body([(40, 0.13), (1505, 0.14)], E=0.75, bumps=[(96, 130, 1440, 0.075, 90), (110, 900, 1440, 0.095, 500)],
           bevel=([(0.03, 0.0), (0.03, 0.0025), (0.019, 0.0025), (0.0, 0.021)], 0.004))
    top = None
    for row in range(18):
        for col in range(7):
            X = 212 + (col - 3) * 20 + (10 if row % 2 else 0)
            if col == 6 and row % 2: continue
            r.back_poly([(X + x, 250 + row * 20 + y) for x, y in ellipse(7, 7, 10)], "inset", surf=top, h=0.0006)
    # battery door: a rounded tab 45 % wide over 52-90 %, latch in its upper third, recessed label panel below
    r.back_poly([(212 + x, 1080 + y) for x, y in rrect(164, 556, 70)], "door", surf=top, h=0.0009, sink=0.002, fine=True)
    r.back_loop([(212 + x, 1080 + y) for x, y in rrect(164, 556, 70)], 4, surf=top)
    r.back_poly([(212 + x, 948 + y) for x, y in rrect(60, 30, 10)], "charcoal", surf=top, h=0.0035)
    r.back_path([(194, 982), (212, 996), (230, 982)], 5, "charcoal", h=0.0025)
    r.back_poly([(212 + x, 1150 + y) for x, y in rrect(140, 280, 16)], "inset", surf=top, h=0.0014)
    r.text("System", 132, 100, 9, "legend"); r.text("Power", 290, 100, 9, "legend")
    r.key("rrect", 132, 132, 70, 32, mat="lightkey", label="ON/OFF", lmat="red", cap=10)
    r.key("rrect", 290, 132, 70, 32, mat="lightkey", icon="power", imat="red", isz=26)
    r.key("pill", 212, 197, 276, 52, mat="inset", H=0.01)
    for t, x in (("AUX", 100), ("DVD", 156), ("VCR", 212), ("TV", 268), ("CBL", 324)):
        r.key("circle", x, 197, 36, mat="lightkey", label=t, lmat="ink", cap=8)
    for t, x, y, a in (("GUIDE", 116, 262, -12), ("MENU", 180, 252, -4), ("INFO", 244, 252, 4), ("EXIT", 308, 262, 12)):
        r.key("rrect", x, y, 58, 28, mat="blue", rot=a, label=t, cap=8)
    r.key("circle", 212, 390, 186, mat="inset", H=0.01)
    r.arcs(212, 390, 42, 86, "blackkey", gap=6, icons={"up": "up", "down": "down", "left": "left", "right": "right"}, isz=20)
    r.key("circle", 212, 390, 72, H=0.036, label="OK/SEL", cap=8)
    r.key("pill", 100, 370, 40, 94, label="SETTINGS", lrot=-90, cap=7)
    top = r.key("pill", 325, 370, 40, 94, label="PAGE", lrot=90, cap=7)
    r.icon("plus", 325, 336, 18, top, "legend"); r.icon("minus", 325, 404, 18, top, "legend")
    r.key("tri", 108, 475, 36, 30, mat="yellow", label="A", lmat="ink", cap=9)
    r.key("diamond", 306, 475, 26, mat="green", label="D", cap=9)
    r.key("rrect", 175, 518, 28, 28, mat="blue", label="B", cap=9)
    r.key("circle", 248, 518, 30, mat="red", label="C", cap=9)
    for x, t in ((108, "VOL"), (316, "CH")):
        # rockers: the up key bows out at the top, the down key at the bottom, in a surround bowed at both ends
        r.key(None, x, 568, 1, pts=arch(68, 126, 12, 12, 16), mat="inset", H=0.01)
        r.key(None, x, 536, 1, pts=arch(50, 42, 10, 0, 10), icon="up", isz=22)
        r.key(None, x, 602, 1, pts=arch(50, 42, 0, 10, 10), icon="down", isz=22)
        r.text(t, x, 569, 7, "legend", 0, r.front - 0.01)
    for t, x, y in (("MUTE", 172, 572), ("LAST", 250, 572), ("FAV", 210, 610)):
        r.key("circle", x, y, 32, label=t, cap=6)
    # the On Demand well holds both rows whole, with a margin under the bottom keys before LIST (BHN photo)
    r.key("rrect", 212, 718, 276, 128, mat="inset", H=0.01)
    P = r.front - 0.01
    r.text("DAY", 112, 680, 7, "legend", 0, P); r.text("DAY", 312, 680, 7, "legend", 0, P)
    r.key("pill", 112, 698, 48, 26, icon="left", isz=18, y0=P)
    r.key("pill", 312, 698, 48, 26, icon="right", isz=18, y0=P)
    r.key("rrect", 212, 690, 82, 42, mat="lightkey", label="ON\nDemand", lmat="ink", cap=9, y0=P)
    for t, x in (("MOVIES", 112), ("PRIMETIME", 212), ("KIDS", 312)):
        r.text(t, x, 728, 7, "legend", 0, P)
        r.key("oval", x, 752, 48, 28, y0=P)
    r.key("oval", 108, 815, 54, 28, icon="replay", isz=24)
    r.key("pill", 210, 813, 86, 30, mat="green", label="LIST", cap=8)
    r.key("oval", 316, 815, 54, 28, label="LIVE", cap=7)
    for t, x in (("REW", 108), ("PLAY", 212), ("FF", 316)): r.text(t, x, 848, 7, "legend")
    r.key("oval", 108, 872, 56, 30, icon="rew", isz=28)
    r.key("oval", 212, 872, 88, 30, icon="play", isz=30)
    r.key("oval", 316, 872, 56, 30, icon="ff", isz=28)
    for t, x in (("STOP", 108), ("PAUSE", 212), ("REC", 316)): r.text(t, x, 905, 7, "legend")
    r.key("rrect", 108, 935, 36, 36, mat="lightkey", icon="stop", imat="ink", isz=30)
    r.key("rrect", 212, 935, 36, 36, mat="lightkey", icon="pause", imat="ink", isz=30)
    r.key("circle", 316, 935, 34, mat="lightkey", icon="rec", imat="red", isz=34)
    keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"]
    for c, x in enumerate((118, 212, 306)):
        r.key("pill", x, 1082, 80, 232, mat="inset", H=0.01)
        for row, y in enumerate((995, 1050, 1110, 1168)):
            k = keys[row * 3 + c]
            if row in (0, 3):
                pts = [(u, v * 0.75 + (6 if row == 0 else -6)) for u, v in ellipse(60, 48, 36)]
                pts = [(u, max(v, -2) if row == 0 else min(v, 2)) for u, v in pts]
                r.key(None, x, y, 1, pts=dedupe(pts), label=k, cap=10, y0=r.front - 0.01)
            else:
                r.key("rrect", x, y, 56, 32, label=k, cap=10, y0=r.front - 0.01)
    r.text("ASPECT", 306, 1140, 6, "legend", 0, r.front - 0.01)
    for t, x in (("ON-OFF", 108), ("SWAP", 168), ("MOVE", 246)):
        r.key("rrect", x, 1235, 50, 24, label=t, cap=6)
    r.key("rrect", 314, 1235, 44, 24, icon="plus", isz=18)
    r.text("PIP", 207, 1236, 7, "legend")
    r.key("rrect", 112, 1292, 60, 30, label="VIDEO\nSOURCE", cap=6)
    r.key("rrect", 210, 1293, 62, 32, mat="lightkey", icon="sun", imat="red", isz=28)
    r.text("Light", 210, 1326, 7, "legend")
    r.key("rrect", 314, 1292, 44, 24, icon="minus", isz=18)
    r.text("CH", 314, 1265, 7, "legend")

    r.spectrum(198, 1390, 30)
    return r


def urc2060():
    r = Remote("remote-urc2060", 40, 1510, 241, [(40, 216), (250, 214), (800, 200), (1300, 184), (1510, 184)],
               (75, 2.5), (184, 2), "graphite")
    # deepest about 1.3 in, the belly swelling toward the middle; a soft oval boss at 14-24 %
    # flows into the battery spine
    r.body([(40, 0.15), (500, 0.2), (900, 0.235), (1200, 0.22), (1510, 0.16)], E=0.7,
           bumps=[(108, 255, 385, 0.055, 180), (100, 320, 1450, 0.05, 110)])
    # battery door 46-92 %, flared wider at the top, latch at the bottom
    # its top flares out to about 80 % of the body width where it climbs into the boss
    arc = [(162 * math.cos(math.radians(a)), -345 - 42 * math.sin(math.radians(a))) for a in range(0, 181, 15)]
    door = [(241 + x, 1060 + y) for x, y in round_poly(
        [(120, -285)] + arc + [(-120, -285), (-90, -215), (-84, 335), (84, 335), (90, -215)], 30, 4)]
    r.back_poly(door, "door", h=0.0009, sink=0.002, fine=True)
    r.back_loop(door, 6, h=0.0012)
    r.back_poly([(241 + x, 1362 + y) for x, y in rrect(60, 28, 10)], "graphite", h=0.0035)
    r.back_text("Made in China", 241, 108, 19, "legend", font="reg", h=0.0022)
    O = ("whitekey", 4)
    r.key("pill", 125, 118, 106, 50, mat="red", rot=-8, label="POWER", cap=15)
    r.key("pill", 357, 118, 106, 50, mat="red", rot=8, label="POWER", cap=15)
    r.key("pill", 241, 100, 70, 26, label="SET UP", cap=9, outline=O)
    r.key("pill", 241, 178, 110, 36, label="MENU", cap=11, outline=O)
    r.key("pill", 122, 213, 108, 40, rot=-30, label="GUIDE", cap=11, outline=O)
    r.key("pill", 360, 213, 108, 40, rot=30, label="INFO", cap=11, outline=O)
    r.arcs(241, 318, 56, 104, "whitekey", gap=6, icons={"up": "up", "down": "down", "left": "left", "right": "right"}, imat="ink", isz=34,
           spans={"up": (-140, -40), "right": (-40, 40), "down": (40, 140), "left": (140, 220)})
    r.key("oval", 241, 318, 102, 70, mat="blue", H=0.036, label="OK\nSELECT", cap=13, outline=("whitekey", 3))
    r.key("circle", 108, 407, 54, label="EXIT", cap=10, outline=O)
    r.key("circle", 373, 407, 54, label="FAV", cap=10, outline=O)
    r.key("tri", 128, 470, 44, 38, mat="yellow", label="A", cap=11, outline=("whitekey", 3))
    r.key("rect", 205, 470, 40, 40, mat="blue", label="B", cap=11, outline=("whitekey", 3))
    r.key("circle", 277, 470, 42, mat="red", label="C", cap=11, outline=("whitekey", 3))
    r.key("diamond", 350, 470, 32, mat="green", label="D", cap=11, outline=("whitekey", 3))
    for x, t in ((130, "VOL"), (352, "CH")):
        top = r.key("rrect", x, 588, 56, 150, mat="whitekey", label=t, lmat="ink", cap=13)
        r.icon("plus", x, 544, 30, top, "lightkey"); r.icon("minus", x, 634, 30, top, "lightkey")
    r.key("pill", 241, 550, 126, 50, mat="whitekey", label="ON DEMAND", lmat="blue", cap=12)
    r.key("circle", 205, 630, 48, mat="whitekey", label="MUTE", lmat="ink", cap=8)
    r.key("circle", 277, 630, 48, mat="whitekey", label="LAST", lmat="ink", cap=8)
    for t, x in (("REW", 142), ("PLAY", 241), ("FFWD", 340)): r.text(t, x, 700, 11, "legend")
    r.key(None, 142, 748, 1, pts=rew_shape(80, 56), outline=O)
    r.key(None, 248, 748, 1, pts=play_shape(56, 62), outline=O)
    r.key(None, 340, 748, 1, pts=ff_shape(80, 56), outline=O)
    for t, x in (("STOP", 142), ("PAUSE", 241), ("REC", 340)): r.text(t, x, 800, 11, "legend")
    r.key("rect", 142, 848, 56, 56, icon="stop", isz=36, outline=O)
    r.key("rect", 241, 848, 56, 56, icon="pause", isz=40, outline=O)
    r.key("circle", 340, 848, 56, mat="whitekey", icon="ringred", imat="red", isz=44)
    r.stroke([(84, 898), (398, 898)], 3, r.front, "inset")
    for i, n in enumerate("123456789"):
        x, y = (132, 241, 348)[i % 3], (955, 1040, 1128)[i // 3]
        r.text(n, x, y, 58, "whitekey", 0, None, "black", offset=0.035, thick=0.026)
        r.text(n, x, y, 58, "blackkey", 0, r.front - 0.026, "black", thick=0.008)
    r.text("0", 241, 1210, 58, "whitekey", 0, None, "black", offset=0.035, thick=0.026)
    r.text("0", 241, 1210, 58, "blackkey", 0, r.front - 0.026, "black", thick=0.008)
    r.key("circle", 132, 1210, 64, label="TV\nINPUT", cap=9, outline=O)
    r.key("circle", 348, 1210, 64, label="HELP", cap=11, outline=O)
    r.spectrum(230, 1380, 30)
    return r


def ur3():
    r = Remote("remote-ur3", 40, 1515, 250, [(40, 228), (300, 226), (800, 205), (1400, 190), (1515, 190)],
               (85, 2.4), (160, 2.2), "graphite")
    # 1-1/8 in deep over 8-3/8 in (Newegg), deepest at the top where the batteries sit under the door
    # below the door the back splits into two soft lobes with a groove down the middle
    r.body([(40, 0.25), (250, 0.27), (600, 0.25), (1000, 0.215), (1515, 0.17)], E=0.55,
           bumps=[(58, 470, 1380, 0.022, 80, -66), (58, 470, 1380, 0.022, 80, 66)])
    # the battery door wraps the top end: its seam crosses the back in a convex curve at 25 %,
    # with the latch in a semicircular notch at the centre
    seam = []
    for k in range(25):
        t = k / 24
        X = 250 + (t - 0.5) * 2 * (r.width(390) - 4)
        Y = 372 + 36 * math.cos((t - 0.5) * math.pi)
        if abs(X - 250) > 30: seam.append((X, Y))
        elif not any(abs(p[0] - 250) < 30 for p in seam):
            seam += [(250 - 30 + 30 * (1 - math.cos(math.radians(a))), 408 - 30 * math.sin(math.radians(a))) for a in range(0, 181, 20)]
    # the lid: a separate panel standing slightly proud, its outline running up both long sides
    # about 7 % in from the edge, with the instruction emboss across its upper third
    inset = 0.07 * 2 * r.width(300)
    sides = list(range(110, 372, 12))
    left_down = [(250 - r.width(Y) + inset, Y) for Y in sides]
    bottom = [p for p in seam if abs(p[0] - 250) <= r.width(372) - inset]
    right_up = [(250 + r.width(Y) - inset, Y) for Y in reversed(sides)]
    lid = left_down + bottom + right_up
    # the panel skips the latch notch (its inner rings would fold into a crease there); the seam keeps it
    r.back_poly([p for p in lid if abs(p[0] - 250) > 34 or p[1] < 380], "door", h=0.0009, sink=0.002, fine=True)
    r.back_loop(lid, 4, h=0.0014)
    proud = lambda X, Y: r.backY(X, Y) + 0.0004
    for k, w in enumerate((200, 230, 180)):
        r.back_line((250 - w / 2, 150 + k * 30), (250 + w / 2, 150 + k * 30), 6, "raised", surf=proud, h=0.0009)
    r.back_poly([(250 + x, 392 + y) for x, y in rrect(36, 22, 8)], "graphite", h=0.0035)
    # printed label at 55-77 %, 45 % of the width
    r.back_poly([(250 + x, 1013 + y) for x, y in rrect(196, 320, 8)], "sticker", h=0.0014)
    on = lambda X, Y: r.backY(X, Y) + 0.0014
    # printed instructions, left-aligned as read from the back (crop X runs the other way there)
    r.back_text("Quick Programming Instructions", 250, 878, 9, "legend", surf=on, h=0.0008)
    # small print instead of bars: left-aligned as read from the back, so each line's centre is half its width in
    for k, t in enumerate(("1. Turn on the device to control.", "2. Hold SETUP until the LED", "   turns on, then release.",
                           "3. Press the device key, then", "   enter its 4-digit code.", "4. Aim at the device and press",
                           "   POWER. It turns off if", "   the code is right.")):
        r.back_text(t, 250 + 78, 912 + k * 32, 7, "legend", font="reg", surf=on, h=0.0008, left=True)
    for t, x, y in (("T\nV", 150, 128), ("D\nV\nD", 252, 118), ("C\nB\nL", 354, 128)):
        r.key("oval", x, y, 52, 78, mat="lightkey", label=t, lmat="ink", cap=12 if len(t) == 3 else 10)
    for t, x, y, a in (("GUIDE", 142, 234, -8), ("MENU", 252, 220, 0), ("INFO", 362, 234, 8)):
        r.key("pill", x, y, 86, 36, mat="whitekey", rot=a, label=t, lmat="ink", cap=12)
    r.key("circle", 108, 312, 48, mat="whitekey", label="LIST", lmat="ink", cap=10)
    r.key("circle", 396, 312, 48, mat="whitekey", label="EXIT", lmat="ink", cap=10)
    r.key("pill", 110, 422, 56, 30, mat="whitekey", label="-Page", lmat="ink", cap=9)
    r.key("pill", 392, 422, 56, 30, mat="whitekey", label="Page+", lmat="ink", cap=9)
    r.key("circle", 252, 372, 232, mat="inset", H=0.01)
    r.arcs(252, 372, 46, 100, "whitekey", gap=6, icons={"up": "up", "down": "down", "left": "left", "right": "right"}, imat="ink", isz=26)
    r.key("circle", 252, 372, 74, mat="whitekey", H=0.036, label="OK/SEL", lmat="ink", cap=9)
    r.key("tri", 138, 478, 54, 46, mat="yellow", label="A", cap=13)
    r.key("diamond", 378, 478, 38, mat="green", label="D", cap=13)
    r.key("rect", 212, 525, 46, 46, mat="blue", label="B", cap=12)
    r.key("circle", 300, 528, 50, mat="red", label="C", cap=13)
    r.key(None, 140, 608, 1, mat="whitekey", pts=rew_shape(74, 52))
    r.key(None, 266, 608, 1, mat="whitekey", pts=play_shape(58, 54))
    r.key(None, 375, 608, 1, mat="whitekey", pts=ff_shape(74, 52))
    r.key("circle", 140, 686, 56, mat="whitekey")
    r.key("circle", 140, 686, 46, mat="red", H=KH + 0.004, icon="dot", imat="whitekey", isz=34)
    r.key("rect", 258, 688, 54, 54, mat="whitekey", icon="stop", imat="ink", isz=40)
    r.key("rect", 372, 688, 54, 54, mat="whitekey", icon="pause", imat="ink", isz=40)
    r.key("circle", 258, 770, 72, mat="whitekey", label="ON\nDemand", lmat="ink", cap=11)
    for x, t in ((152, "VOL"), (362, "CH")):
        top = r.key("pill", x, 850, 66, 154, mat="whitekey", label=t, lmat="ink", cap=15)
        r.icon("up", x, 795, 22, top, "ink"); r.icon("down", x, 905, 22, top, "ink")
    r.key("circle", 258, 853, 50, mat="whitekey", label="MUTE", lmat="ink", cap=7)
    r.key("circle", 258, 920, 50, mat="whitekey", label="LAST", lmat="ink", cap=7)
    for i, n in enumerate("123456789"):
        x, y = (148, 258, 365)[i % 3], (1000, 1090, 1180)[i // 3]
        r.text(n, x, y, 62, "whitekey", 0, None, "black", thick=0.03)
    r.key("circle", 148, 1270, 58, mat="whitekey", label="FAV", lmat="ink", cap=12)
    r.key("circle", 258, 1270, 62, mat="whitekey", icon="dot", imat="lightkey", isz=60)
    r.key("circle", 365, 1270, 62, mat="whitekey")
    r.charter(282, 1390, 32, mat="logogray", mark="logogray")
    return r


def rc122():
    r = Remote("remote-rc122", 40, 1510, 226, [(40, 196), (530, 196), (600, 176), (1150, 172), (1350, 150), (1510, 128)],
               (85, 2.4), (70, 2), "rcbody")
    # the back swells over the batteries and pinches to a waist at 75-80 % before the bottom cap
    r.body([(40, 0.17), (400, 0.215), (800, 0.235), (1100, 0.22), (1380, 0.19), (1510, 0.16)], E=0.7,
           window=(140, "irwin"), bumps=[(86, 600, 1020, 0.018, 260, 0, 0.1)])
    # flat back panel whose top edge dips in a concave curve just below the IR cap
    edge = [(226 + (t - 0.5) * 2 * (r.width(160) - 6), 150 + 22 * math.cos((t - 0.5) * math.pi)) for t in (k / 16 for k in range(17))]
    r.back_path(edge, 3)
    # white printed block, about 75 % of the width, 14-34 %
    r.back_text("RC122", 226, 258, 28, "legend")
    r.back_text("To program the remote:", 226, 300, 14, "legend", font="reg", h=0.0022)
    on = lambda X, Y: r.backY(X, Y) + 0.0004
    for k, t in enumerate(("1. Turn on your TV. Press and hold SETUP", "    until the TV key blinks twice.",
                           "2. Enter the 4-digit code for your TV brand.", "    The TV key blinks twice when it is stored.",
                           "3. Point the remote at the TV and press", "    POWER. Repeat with the next code if it",
                           "    does not turn off.")):
        r.back_text(t, 226 + 145, 334 + k * 20, 9, "legend", font="reg", surf=on, h=0.0006, left=True)
    # battery door 37-68 %, 45 % of the width: flat top, U-shaped bottom, latch at the top
    door = [(226 - 88, 590), (226 + 88, 590)] + [(226 + 88 * math.cos(math.radians(a)), 952 + 88 * math.sin(math.radians(a))) for a in range(0, 181, 15)]
    r.back_poly(door, "rcdoor", h=0.0009, sink=0.002, fine=True)
    r.back_loop(door, 4)
    r.back_poly([(226 + x, 622 + y) for x, y in rrect(60, 26, 10)], "rcbody", h=0.0035)

    # glossy bottom cap over the last 14 %
    cap = [(226 + r.width(Y) - 3, Y) for Y in range(1305, 1500, 8)] + [(226 - r.width(Y) + 3, Y) for Y in range(1497, 1304, -8)]
    r.back_poly(cap, "irwin", h=0.0008)
    # front: key groups sit in recessed dark islands ringed by a raised rim
    for (X, Y), pts in (((222, 172), rrect(338, 78, 36)), ((226, 375), ellipse(246, 246, 64)),
                        ((229, 1088), rrect(262, 256, 44))):
        r.prism(r.place(pts, X, Y), r.front, 0.004, 0, "rcwell", smooth=False, embed=0.0004)
        ring = [(X + x, Y + y) for x, y in offset_poly(pts, -5)]
        r.stroke(ring, 7, r.front, "rcbody", h=0.009, closed=True)
    I = r.front - 0.004   # printing on an island sits on its floor
    W = dict(mat="whitekey", lmat="ink")
    r.key("pill", 306, 106, 66, 28, rot=15, label="POWER", cap=8, **W)
    for t, x, y in (("AUX", 95, 183), ("DVD", 157, 165), ("VCR", 221, 157), ("TV", 287, 165), ("CBL", 350, 183)):
        r.key("circle", x, y, 42, label=t, cap=8, **W)
    r.key("pill", 130, 262, 78, 36, mat="blue", rot=-20, label="GUIDE", cap=10)
    r.key("pill", 221, 238, 78, 36, mat="blue", label="MENU", cap=10)
    r.key("pill", 313, 262, 78, 36, mat="blue", rot=20, label="INFO", cap=10)
    r.key("pill", 85, 355, 36, 96, rot=8, label="–  DAY  +", lrot=-82, cap=8, **W)
    r.key("pill", 367, 355, 36, 96, rot=-8, label="+  PAGE  –", lrot=82, cap=8, **W)
    r.arcs(226, 375, 50, 100, "whitekey", gap=6, icons={"up": "cup", "down": "cdown", "left": "cleft", "right": "cright"}, imat="ink", isz=34)
    r.key("circle", 226, 375, 82, mat="blue", H=0.036, label="SELECT\nOK", cap=8)
    r.key("circle", 90, 457, 38, mat="whitekey")
    r.text("SETTINGS", 90, 486, 6, "legend")
    r.key("circle", 362, 457, 38, label="EXIT", cap=8, **W)
    r.key("tri", 128, 500, 36, 32, mat="yellow", label="A", cap=9, lmat="ink")
    r.key("rect", 190, 525, 34, 34, mat="blue", label="B", cap=9)
    r.key("circle", 262, 527, 38, mat="red", label="C", cap=9)
    r.key("diamond", 325, 500, 34, mat="green", label="D", cap=10)
    for x, t, a in ((132, "VOL", -16), (320, "CH", 16)):
        top = r.key("pill", x, 623, 56, 118, rot=a, label=t, cap=12, **W)
    r.key("pill", 226, 690, 74, 28, mat="blue", label="OnDemand", cap=7)
    r.key("pill", 135, 738, 68, 32, rot=8, label="MUTE", cap=9, **W)
    r.key("pill", 226, 748, 68, 32, label="FAV", cap=9, **W)
    r.key("pill", 318, 738, 68, 32, rot=-8, label="LAST", cap=9, **W)
    r.key("pill", 130, 800, 68, 28, rot=6, icon="replay", isz=26, **W)
    r.key("pill", 226, 802, 94, 36, mat="green", label="LIST", cap=12)
    r.key("pill", 324, 800, 68, 28, rot=-6, label="LIVE", cap=9, **W)
    r.key("pill", 131, 855, 68, 28, rot=6, icon="rew", isz=28, **W)
    r.key("oval", 226, 862, 98, 40, icon="play", isz=32, **W)
    r.key("pill", 323, 855, 68, 28, rot=-6, icon="ff", isz=28, **W)
    r.key("rect", 130, 920, 42, 42, rot=-8, icon="stop", isz=32, **W)
    r.key("rect", 226, 932, 44, 44, icon="pause", isz=34, **W)
    r.key("circle", 320, 920, 40, mat="whitekey", icon="rec", imat="red", isz=34)
    nums = [("1", 138, 995), ("2", 230, 1003), ("3", 320, 995), ("4", 138, 1052), ("5", 230, 1062), ("6", 320, 1052),
            ("7", 138, 1118), ("8", 230, 1128), ("9", 320, 1118), ("*", 138, 1180), ("0", 230, 1188), ("#", 320, 1175)]
    subs = {"2": "abc", "3": "def", "4": "ghi", "5": "jkl", "6": "mno", "7": "pqrs", "8": "tuv", "9": "wxyz"}
    for n, x, y in nums:
        r.key("oval", x, y, 62, 40, label=n, cap=12, **W)
        if n in subs: r.text(subs[n], x + 34, y + 27, 7, "legend", 0, I)
    r.text("Aspect", 300, 1212, 7, "legend", 0, I)
    for t, x, y in (("ON/OFF", 130, 1250), ("SWAP", 192, 1255), ("MOVE", 264, 1255)):
        r.key("circle", x, y, 38, label=t, cap=5, **W)
    r.key("circle", 324, 1248, 36, icon="plus", isz=24, **W)
    r.text("PIP", 230, 1262, 9, "legend"); r.text("LIGHT", 230, 1284, 7, "legend")
    r.key("pill", 152, 1316, 64, 32, label="VIDEO\nSOURCE", cap=6, **W)
    r.key("pill", 234, 1318, 66, 32, icon="sun", isz=28, **W)
    r.key("circle", 318, 1312, 34, icon="minus", isz=24, **W)
    r.text("CH", 321, 1281, 7, "legend")

    r.twc(226, 1418, 100)
    return r


# ── Xumo ──
# Traced from Xumo's support diagrams ("Get to know your Xumo Stream Box voice remote" and
# "Get to know your Xumo Large Button remote"), rescaled so each remote's length is 1470 crop px.
def xumo_back(r, y0, y1):
    door = door_outline(r, y0, y1, 34, 40)
    r.back_loop(door, 4)
    r.back_poly([(r.cx + x, y1 - 34 + y) for x, y in rrect(56, 22, 9)], r.body_mat, h=0.003)

def xumo_nav(r, X, Y, d, ok):
    r.key("circle", X, Y, d + 8, mat="inset", H=0.006)
    top = r.key("circle", X, Y, d, H=0.02)
    r.stroke(r.arcpath(X, Y, ok / 2 + 7, 0, 360, 48)[:-1], 5, top, "inset", h=0.0008, closed=True)
    r.key("circle", X, Y, ok, H=0.032)

def seam_across(r, Y, w=5):
    """The battery door's seam straight across the back, side to side (the door runs on to the end)."""
    hw = r.width(Y) - 2
    r.back_path([(r.cx - hw, Y), (r.cx + hw, Y)], w)

def ringed(r, X, Y, d, ring, **kw):
    r.key("circle", X, Y, d + 12, mat=ring, H=0.012)
    return r.key("circle", X, Y, d, **kw)

def xumo_pr1():
    # XUMORC-PR1: a straight capsule; settings gear top right, the four app keys in an arc
    r = Remote("remote-xumo-pr1", 40, 1510, 200, [(40, 204), (1510, 204)], (150, 2.3), (150, 2.3), "xumogray")
    r.keymat = "xumokey"
    r.body([(40, 0.1), (100, 0.18), (300, 0.21), (800, 0.22), (1200, 0.22), (1420, 0.19), (1510, 0.1)], E=0.6)
    xumo_back(r, 860, 1380)
    r.key("pill", 80, 160, 84, 36, label="Input", cap=14)
    r.key("pill", 200, 160, 32, 9, mat="irwin", H=0.004)
    r.key("pill", 320, 160, 84, 36, label="Power", cap=14)
    top = r.key("pill", 79, 308, 78, 181)
    r.icon("volup", 79, 262, 34, top, "legend"); r.icon("voldn", 79, 355, 34, top, "legend")
    r.key("circle", 200, 253, 71, icon="mutex", isz=36)
    r.key("circle", 320, 257, 78, icon="gear", isz=36)
    ringed(r, 200, 357, 80, "sky", icon="mic", isz=42, imat="sky")
    r.key("circle", 320, 360, 78, icon="dots3", isz=38)
    xumo_nav(r, 200, 572, 292, 122)
    r.key("circle", 79, 750, 78, icon="larrow", isz=38)
    r.key("circle", 320, 750, 78, icon="plus", isz=38)
    ringed(r, 200, 802, 98, "silver", icon="home", isz=44)
    for X, Y in ((82, 853), (318, 853), (151, 922), (253, 922)):
        r.key("pill", X, Y, 82, 46)
    subs = {"2": "ABC", "3": "DEF", "4": "GHI", "5": "JKL", "6": "MNO", "7": "PQRS", "8": "TUV", "9": "WXYZ"}
    for i, n in enumerate("1234567890"):
        X, Y = ((82, 200, 318)[i % 3], (1012, 1110, 1208)[i // 3]) if n != "0" else (200, 1306)
        top = r.key("circle", X, Y, 78)
        sub = subs.get(n, "Space" if n == "0" else None)
        r.text(n, X, Y - (8 if sub else 0), 22, "legend", 0, top)
        if sub: r.text(sub, X, Y + 21, 12, "legend", 0, top)
    r.text("xumo", 200, 1400, 54, "xumoink", 0, None, "bold")
    return r

def xumo_pr3():
    # PR3: the same capsule, wordmark at the top, no settings key, the app keys in a diamond
    r = Remote("remote-xumo-pr3", 40, 1510, 200, [(40, 187), (1510, 187)], (180, 2.2), (166, 2.2), "xumogray")
    r.keymat = "xumokey"
    r.body([(40, 0.1), (100, 0.18), (300, 0.21), (800, 0.22), (1200, 0.22), (1420, 0.19), (1510, 0.1)], E=0.6)
    # back, after the owner's photos: plain but for two mic holes near the top, the door's seam straight
    # across a little past half way, and a round raised button just under it
    seam_across(r, 880)
    r.back_poly([(r.cx + x, 985 + y) for x, y in ellipse(86, 86)], r.body_mat, h=0.012)
    for dx in (-62, 62):
        r.back_poly([(r.cx + dx + x, 172 + y) for x, y in ellipse(11, 11, 16)], "inset", h=0.0004)
    r.text("xumo", 201, 118, 49, "xumoink", 0, None, "bold")
    r.key("circle", 100, 196, 74, icon="power", isz=36)
    r.key("circle", 201, 199, 11, mat="irwin", H=0.003)
    r.key("circle", 302, 196, 74, icon="inputbox", isz=40)
    r.key("circle", 100, 296, 74, icon="dots3", isz=36)
    r.key("circle", 201, 296, 74, icon="playpause", isz=38)
    r.key("circle", 302, 296, 74, icon="mutex", isz=38)
    xumo_nav(r, 201, 501, 280, 118)
    r.key("circle", 100, 699, 74, icon="uturn", isz=40)
    ringed(r, 201, 699, 72, "xgreen", icon="home", isz=38)
    top = r.key("pill", 302, 754, 77, 180)
    r.icon("spkwave", 302, 702, 38, top, "legend"); r.icon("spk", 302, 806, 34, top, "legend")
    ringed(r, 100, 805, 72, "red", icon="plus", isz=34)
    ringed(r, 201, 805, 72, "sky", icon="mic", isz=40)
    # the four app keys are white, printed with each service's name (the quick start guide calls them Apps)
    for (X, Y), t, m, cap, f in (((201, 903), "NETFLIX", "red", 10, "black"), ((99, 953), "peacock", "ink", 12, "bold"),
                                 ((302, 953), "prime\nvideo", "ink", 10, "bold"), ((201, 1004), "xumo", "ink", 15, "bold")):
        r.key("circle", X, Y, 76, mat="whitekey", label=t, lmat=m, cap=cap, font=f)
    for i, n in enumerate("1234567890"):
        X, Y = ((101, 201, 302)[i % 3], (1092, 1190, 1290)[i // 3]) if n != "0" else (201, 1388)
        r.key("circle", X, Y, 76, label=n, cap=22)
    return r

def xumo_large():
    # Large Button voice remote: a white slab with a squared top, dark keys, a silver diamond D-pad
    r = Remote("remote-xumo-large", 40, 1510, 210, [(40, 205), (1510, 205)], (40, 4), (156, 2.2), "lbbody")
    r.keymat = "lbkey"
    # the smoked IR window: a flat black band across the top of the face that runs over the squared end
    r.body([(40, 0.14), (90, 0.21), (400, 0.24), (900, 0.25), (1300, 0.24), (1440, 0.2), (1510, 0.12)], E=0.6,
           window=(82, "irwin", 0, 4))
    # back, after the owner's photos: a speaker grille near the top, a yellow button under it, and the
    # battery door's seam across below that (the door runs on to the strap end)
    for i in range(9):
        for j in range(3):
            r.back_poly([(r.cx + (i - 4) * 15 + x, 98 + j * 15 + y) for x, y in ellipse(7, 7, 12)], "inset", h=0.0004)
    r.back_poly([(r.cx + x, 284 + y) for x, y in rrect(210, 84, 42)], "yellow", h=0.010)
    lift = lambda X, Y: r.backY(X, Y) + 0.010
    r.back_loop([(r.cx + x, 284 + y) for x, y in rrect(20, 38, 6)], 5, "ink", surf=lift, h=0.0006, sink=0.0004)
    seam_across(r, 403)
    r.key("pill", 80, 132, 102, 61, mat="yellow", icon="dots3", isz=62, imat="ink")
    r.key("pill", 210, 134, 44, 17, mat="irwin", H=0.004)
    top = r.key("pill", 342, 132, 102, 60, mat="yellow")                 # a yellow pill holding the dark power key
    r.key("circle", 356, 132, 50, icon="power", isz=34, y0=top, H=0.008)
    for X, a, t, b in ((80, "plus", "VOL", "minus"), (342, "cup", "CH", "cdown")):
        top = r.key("pill", X, 296, 90, 201)
        r.icon(a, X, 242, 44, top, "legend"); r.text(t, X, 298, 20, "legend", 0, top); r.icon(b, X, 352, 44, top, "legend")
    r.key("circle", 210, 229, 81, icon="mutex", isz=46)
    r.key("circle", 210, 362, 81, label="Info", cap=20)
    r.key("circle", 80, 465, 86, label="Guide", cap=19)
    r.key("circle", 342, 465, 81, icon="search", isz=52)
    r.key(None, 210, 612, 1, mat="silverface", H=0.022,
          pts=[((x - y) / math.sqrt(2), (x + y) / math.sqrt(2)) for x, y in rrect(250, 250, 66, 8)])
    r.key("circle", 210, 612, 96, H=0.034)
    r.key("circle", 80, 753, 81, icon="uturn", isz=52)
    r.key("circle", 342, 753, 81, icon="access", isz=54)
    r.key("pill", 80, 858, 102, 64, icon="plus", isz=46)
    r.key("circle", 210, 858, 108, icon="mic", isz=60)
    r.key("pill", 342, 858, 102, 64, icon="home", isz=46)
    top = r.key("pill", 210, 982, 360, 76)
    for X, ic in ((92, "rew"), (210, "playpause"), (330, "ff")):
        r.icon(ic, X, 982, 52, top, "legend")
    for i, n in enumerate("1234567890"):
        X, Y = ((80, 210, 342)[i % 3], (1093, 1176, 1259)[i // 3]) if n != "0" else (210, 1342)
        r.key("pill", X, Y, 102, 64, label=n, cap=30)
    r.key("circle", 80, 1342, 84, label="Input", cap=18)
    r.text("xumo", 210, 1424, 56, "xumoink", 0, None, "bold")
    return r


BUILDERS = [sr002, silver, clikr5, urc2060, ur3, rc122, xumo_pr1, xumo_pr3, xumo_large]

def main():
    os.makedirs(OUT, exist_ok=True)
    for fn in BUILDERS:
        r = fn()
        if ONLY and r.id not in ONLY:
            for bm in r.parts.values(): bm.free()
            continue
        path = os.path.join(OUT, r.id + ".glb")
        r.export(path)
        print("wrote", path)

main()
