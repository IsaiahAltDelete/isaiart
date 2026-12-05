# Draws the printed product labels for the /equipment models as flat PNG textures.
#
# Everything is laid out in millimetres (x right, y down from the label's top-left corner) and
# rasterised at PX pixels per millimetre. Barcodes are real Code 128 (subset B); QR codes are
# QR-shaped (finder, timing and alignment patterns placed like version 3) over seeded dummy data,
# because every value on these labels is made up.
#
#   python equipment/tools/labels/make_labels.py      (system Python with Pillow)

import math, random
from PIL import Image, ImageDraw, ImageFont

PX = 16  # pixels per millimetre
FONTS = {
    "reg": "arial.ttf", "bold": "arialbd.ttf", "cond": "bahnschrift.ttf", "mono": "consola.ttf",
    "monob": "consolab.ttf", "light": "segoeuil.ttf", "semi": "segoeuisl.ttf", "segoe": "segoeui.ttf",
    "segoeb": "segoeuib.ttf", "sb": "seguisb.ttf", "sym": "seguisym.ttf",
}
_font_cache = {}


def font(name, size_mm):
    key = (name, round(size_mm * PX))
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype("C:/Windows/Fonts/" + FONTS[name], max(4, round(size_mm * PX)))
    return _font_cache[key]


# Code 128 bar/space widths for values 0-106 (106 is the stop pattern)
C128 = ("212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 221312 231212 112232 122132 "
        "122231 113222 123122 123221 223211 221132 221231 213212 223112 312131 311222 321122 321221 312212 "
        "322112 322211 212123 212321 232121 111323 131123 131321 112313 132113 132311 211313 231113 231311 "
        "112133 112331 132131 113123 113321 133121 313121 211331 231131 213113 213311 213131 311123 311321 "
        "331121 312113 312311 332111 314111 221411 431111 111224 111422 121124 121421 141122 141221 112214 "
        "112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 111242 121142 121241 114212 "
        "124112 124211 411212 421112 421211 212141 214121 412121 111143 111341 131141 114113 114311 411113 "
        "411311 113141 114131 311141 411131 211412 211214 211232 2331112").split()
assert len(C128) == 107 and all(sum(map(int, p)) == (13 if i == 106 else 11) for i, p in enumerate(C128))


def code128(data):
    """Module widths (bar first) for data in subset B, with start, checksum and stop."""
    vals = [104] + [ord(c) - 32 for c in data]
    check = (vals[0] + sum(v * i for i, v in enumerate(vals[1:], 1))) % 103
    widths = []
    for v in vals + [check, 106]:
        widths += [int(c) for c in C128[v]]
    return widths


def qr_modules(seed, n=29):
    """A QR-looking module grid: finder, separator, timing and alignment patterns, random data."""
    rng = random.Random(seed)
    g = [[rng.random() < 0.5 for _ in range(n)] for _ in range(n)]
    def finder(r0, c0):
        for r in range(-1, 8):
            for c in range(-1, 8):
                rr, cc = r0 + r, c0 + c
                if 0 <= rr < n and 0 <= cc < n:
                    ring = max(abs(r - 3), abs(c - 3))
                    g[rr][cc] = ring in (0, 1, 3) if 0 <= r < 7 and 0 <= c < 7 else False
    finder(0, 0); finder(0, n - 7); finder(n - 7, 0)
    for k in range(8, n - 8):
        g[6][k] = g[k][6] = k % 2 == 0
    a = n - 7
    for r in range(-2, 3):
        for c in range(-2, 3):
            g[a + r][a + c] = max(abs(r), abs(c)) != 1
    g[n - 8][8] = True
    return g


class Label:
    """shape: "rect" (corners rounded by the 3D patch itself), "arch" (rounded-top tombstone cut out
    with alpha), "disc" (circle cut out with alpha) or "clear" (transparent background, for text
    moulded or pad-printed straight onto a housing)."""
    def __init__(self, w, h, bg=(250, 250, 247), ink=(22, 22, 24), radius=2.0, border=None, shape="rect", arch=None):
        self.w, self.h, self.bg, self.ink, self.radius, self.shape = w, h, bg, ink, radius, shape
        # rounded rects carry their corners in alpha too: the 3D patch's grid is too coarse to round
        # a 1.5 mm corner (one cell made it a chamfer)
        self.alpha = shape in ("arch", "disc", "clear") or (shape == "rect" and radius > 0)
        size = (round(w * PX), round(h * PX))
        if self.alpha:
            self.im = Image.new("RGBA", size, tuple(bg) + (0,))
            mask = Image.new("L", size, 0)
            md = ImageDraw.Draw(mask)
            if shape == "arch":
                a = round((arch if arch is not None else w * 0.42) * PX)   # top corner radius
                md.rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius=min(a, size[1] // 2), fill=255)
                md.rounded_rectangle([0, a, size[0] - 1, size[1] - 1], radius=round(radius * PX), fill=255)
            elif shape == "disc":
                md.ellipse([0, 0, size[0] - 1, size[1] - 1], fill=255)
            elif shape == "rect":
                md.rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius=round(radius * PX), fill=255)
            if shape != "clear":
                self.im.paste(Image.new("RGBA", size, tuple(bg) + (255,)), (0, 0), mask)
        else:
            self.im = Image.new("RGB", size, bg)
        self.d = ImageDraw.Draw(self.im)
        if border:
            inset, width = border
            self.box(inset, inset, w - 2 * inset, h - 2 * inset, width, radius=max(radius - inset, 0))

    def P(self, v): return round(v * PX)

    def text(self, x, y, s, size, f="reg", anchor="la", color=None, spacing=0.25, max_w=None, track=0.0):
        """size is the font em size in mm. anchor is Pillow's (l/m/r + a/m/s/d). max_w squeezes wide text."""
        fnt = font(f, size)
        color = tuple(color or self.ink)
        if self.alpha and len(color) == 3:
            color += (255,)
        lines = s.split("\n")
        lh = size * (1 + spacing)
        for k, line in enumerate(lines):
            yy = y + k * lh
            w_mm = self.d.textlength(line, font=fnt) / PX + track * max(len(line) - 1, 0)
            if (max_w and w_mm > max_w) or track:
                # draw onto its own strip and squeeze horizontally
                tw = max(1, round(w_mm * PX)); th = round(size * PX * 1.4)
                strip = Image.new("L", (tw + 4, th), 0)
                sd = ImageDraw.Draw(strip)
                cx = 0.0
                for ch in line:
                    sd.text((2 + cx * PX, round(size * PX * 1.1)), ch, font=fnt, fill=255, anchor="ls")
                    cx += self.d.textlength(ch, font=fnt) / PX + track
                sw = round(min(w_mm, max_w or w_mm) * PX) + 4
                strip = strip.resize((sw, th), Image.LANCZOS)
                ax = {"l": 0, "m": sw / 2, "r": sw}[anchor[0]]
                ay = {"a": size * 0.2, "m": size * 0.75, "s": size * 1.1, "d": size * 1.3}.get(anchor[1], 0) * PX
                self.im.paste(color, (round(x * PX - ax), round(yy * PX - ay)), strip)
            else:
                self.d.text((x * PX, yy * PX), line, font=fnt, fill=color, anchor=anchor)

    def width(self, s, size, f="reg"):
        return self.d.textlength(s, font=font(f, size)) / PX

    def field(self, x, y, name, value, size, gap=0.8, fname="bold", fval="reg", color=None):
        """'Name: value' on one baseline; returns the x where the value ends."""
        self.text(x, y, name, size, fname, "ls", color)
        x2 = x + self.width(name, size, fname) + gap
        self.text(x2, y, value, size, fval, "ls", color)
        return x2 + self.width(value, size, fval)

    def box(self, x, y, w, h, width=0.25, fill=None, radius=0.0, color=None):
        self.d.rounded_rectangle([self.P(x), self.P(y), self.P(x + w), self.P(y + h)], radius=self.P(radius),
                                 outline=(color or self.ink) if width else None, width=max(1, self.P(width)) if width else 0,
                                 fill=fill)

    def line(self, x0, y0, x1, y1, width=0.25, color=None):
        self.d.line([self.P(x0), self.P(y0), self.P(x1), self.P(y1)], fill=color or self.ink, width=max(1, self.P(width)))

    def barcode(self, x, y, w, h, data, color=None):
        mods = code128(data)
        total = sum(mods) + 20  # 10-module quiet zones are left to the layout; this just scales
        mw = w / (total - 20)
        cx = x
        for k, m in enumerate(mods):
            if k % 2 == 0:
                self.d.rectangle([self.P(cx), self.P(y), self.P(cx + m * mw) - 1, self.P(y + h)], fill=color or self.ink)
            cx += m * mw

    def qr(self, x, y, size, seed, n=29, color=None):
        g = qr_modules(seed, n)
        m = size / n
        for r in range(n):
            for c in range(n):
                if g[r][c]:
                    self.d.rectangle([self.P(x + c * m), self.P(y + r * m), self.P(x + (c + 1) * m) - 1, self.P(y + (r + 1) * m) - 1],
                                     fill=color or self.ink)

    def datamatrix(self, x, y, size, seed, n=16, color=None):
        rng = random.Random(seed)
        m = size / n
        for r in range(n):
            for c in range(n):
                on = (c == 0 or r == n - 1) or (r == 0 and c % 2 == 0) or (c == n - 1 and r % 2 == 1) or \
                     (0 < r < n - 1 and 0 < c < n - 1 and rng.random() < 0.5)
                if on:
                    self.d.rectangle([self.P(x + c * m), self.P(y + r * m), self.P(x + (c + 1) * m) - 1, self.P(y + (r + 1) * m) - 1],
                                     fill=color or self.ink)

    # ── marks ──
    def spectrum(self, x, y, h, color=None, arrow=(0, 112, 230), anchor="l"):
        """The Spectrum wordmark with its triangular arrow; h is the cap height in mm, y the baseline."""
        size = h / 0.72
        fnt = font("bold", size)
        w = self.d.textlength("Spectrum", font=fnt) / PX
        tw = w + h * 0.75
        x0 = x - (tw / 2 if anchor == "m" else tw if anchor == "r" else 0)
        self.d.text((x0 * PX, y * PX), "Spectrum", font=fnt, fill=color or self.ink, anchor="ls")
        ax = x0 + w + h * 0.12
        self.d.polygon([(self.P(ax), self.P(y - h * 0.62)), (self.P(ax + h * 0.58), self.P(y - h * 0.31)),
                        (self.P(ax), self.P(y))], fill=arrow or color or self.ink)
        return tw

    def fcc(self, x, y, h, color=None):
        """The FCC mark: an F beside a C with a smaller C inside it. (x, y) is the top-left."""
        c = color or self.ink
        t = h * 0.16
        self.d.rectangle([self.P(x), self.P(y), self.P(x + t), self.P(y + h)], fill=c)
        self.d.rectangle([self.P(x), self.P(y), self.P(x + h * 0.55), self.P(y + t)], fill=c)
        self.d.rectangle([self.P(x), self.P(y + h * 0.42), self.P(x + h * 0.45), self.P(y + h * 0.42 + t)], fill=c)
        for r, k in ((h / 2, 1.0), (h * 0.3, 1.0)):
            cx, cy = x + h * 0.62 + h / 2, y + h / 2
            self.d.arc([self.P(cx - r), self.P(cy - r), self.P(cx + r), self.P(cy + r)], 45, 315, fill=c, width=max(1, self.P(t)))
        return h * 1.75

    def ul(self, x, y, d, word="UL", sub=None, color=None):
        """A circled listing mark (UL or ETL) with optional small text below. (x, y) top-left."""
        c = color or self.ink
        self.d.ellipse([self.P(x), self.P(y), self.P(x + d), self.P(y + d)], outline=c, width=max(1, self.P(d * 0.07)))
        self.text(x + d / 2, y + d / 2, word, d * (0.48 if len(word) <= 2 else 0.36), "bold", "mm", c)
        if sub:
            self.text(x + d / 2, y + d + d * 0.12, sub, d * 0.22, "bold", "ma", c)

    def weee(self, x, y, h, color=None, bar=True):
        """The crossed-out wheelie bin. (x, y) top-left, h total height."""
        c = color or self.ink
        w = h * 0.62
        lw = max(1, self.P(h * 0.06))
        bx0, bx1, by0, by1 = x + w * 0.18, x + w * 0.82, y + h * 0.18, y + h * 0.78
        self.d.polygon([(self.P(bx0), self.P(by0)), (self.P(bx1), self.P(by0)), (self.P(bx1 - w * 0.06), self.P(by1)),
                        (self.P(bx0 + w * 0.06), self.P(by1))], outline=c, width=lw)
        self.line(x + w * 0.1, y + h * 0.15, x + w * 0.9, y + h * 0.15, h * 0.06, c)
        self.line(x + w * 0.4, y + h * 0.08, x + w * 0.6, y + h * 0.08, h * 0.06, c)
        r = h * 0.06
        self.d.ellipse([self.P(bx0), self.P(by1 + r * 0.2), self.P(bx0 + 2 * r), self.P(by1 + 2.2 * r)], fill=c)
        self.line(x, y + h * 0.05, x + w, y + h * 0.86, h * 0.06, c)
        self.line(x + w, y + h * 0.05, x, y + h * 0.86, h * 0.06, c)
        if bar:
            self.d.rectangle([self.P(x), self.P(y + h * 0.9), self.P(x + w), self.P(y + h)], fill=c)
        return w

    def dc(self, x, y, w, color=None):
        """The DC symbol: a solid line over a dashed one. (x, y) is the top-left."""
        c = color or self.ink
        t = w * 0.09
        self.d.rectangle([self.P(x), self.P(y), self.P(x + w), self.P(y + t)], fill=c)
        for k in range(3):
            x0 = x + k * w * 0.37
            self.d.rectangle([self.P(x0), self.P(y + t * 3), self.P(x0 + w * 0.26), self.P(y + t * 4)], fill=c)
        return w

    def save(self, path, colors=24):
        if self.alpha:
            # hard-edged alpha (the model uses glTF alpha MASK), so the palette can stay small
            r, g, b, a = self.im.split()
            a = a.point(lambda v: 255 if v >= 128 else 0)
            rgb = Image.merge("RGB", (r, g, b))
            if self.shape == "clear":
                rgb = Image.new("RGB", self.im.size, self.ink)  # ink everywhere; alpha carries the glyphs
            q = rgb.quantize(colors=colors - 1, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert("RGBA")
            q.putalpha(a)
            q.save(path, optimize=True)
        else:
            im = self.im.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
            im.save(path, optimize=True)
        return path
