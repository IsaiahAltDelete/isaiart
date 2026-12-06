# Draws every product label for the /equipment modems, routers and extenders into png/, plus
# png/labels.json (each label's size in mm and its shape), which apply_labels.py reads.
#
#   python equipment/tools/labels/make_labels.py
#
# Layouts follow Spectrum's own label drawings in the user guides and the FCC photo of the
# CBE1V1K label (see equipment-reference/photos/<id>/label-spec.md in the dashboard folder).
# Every serial, MAC, IMEI, network name and password is made up.

import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from labelkit import Label

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "png")
os.makedirs(OUT, exist_ok=True)
MANIFEST = {}

B, R, SB = "segoeb", "segoe", "sb"


def luhn(body):
    """body plus its Luhn check digit (IMEIs carry one)."""
    t = 0
    for i, ch in enumerate(reversed(body)):
        d = int(ch) * (2 if i % 2 == 0 else 1)
        t += d - 9 if d > 9 else d
    return body + str((10 - t % 10) % 10)


IMEI = luhn("35693810854217")           # Segoe UI stands in for Spectrum's own sans
WHITE, BLACK = (250, 250, 248), (14, 15, 17)
PAPER = (236, 238, 236)                       # the slightly grey label stock in the FCC photo
INK = (20, 21, 24)


def save(L, name, colors=24, hole=None):
    """hole: for prints that surround a sticker, where the sticker sits (x, y, w, h in mm), so
    apply_labels.py can line the print up with it."""
    L.save(os.path.join(OUT, name + ".png"), colors)
    MANIFEST[name] = {"w": L.w, "h": L.h, "radius": L.radius, "shape": L.shape}
    if hole:
        MANIFEST[name]["hole"] = list(hole)


def lines(L, x, y, rows, em, f=R, lead=1.28, anchor="ls", color=None):
    for k, s in enumerate(rows):
        L.text(x, y + k * em * lead, s, em, f, anchor, color)
    return y + (len(rows) - 1) * em * lead


def code_rows(L, x0, x1, y, rows, bh, em, gap=0.55, lead=None, fname=B, fval=B, color=None):
    """Barcode over 'Name:  value' (name left, value right-aligned), one block per row."""
    lead = lead or (bh + em * 1.25 + gap)
    for k, (name, value, data) in enumerate(rows):
        yy = y + k * lead
        L.barcode(x0, yy, x1 - x0, bh, data, color)
        L.text(x0, yy + bh + em * 1.02, name, em, fname, "ls", color)
        L.text(x1, yy + bh + em * 1.02, value, em, fval, "rs", color)
    return y + len(rows) * lead


def wordmark(L, x, y, em, anchor="ls", color=None):
    """Charter's wordmark as its render sets it: letter-spaced, with a circled (R) at cap height after it.
    (x, y) is the baseline at the anchor's l/m/r end."""
    c = tuple(color or L.ink)
    s, track = "Charter Spectrum", em * 0.06
    w = L.width(s, em, B) + track * (len(s) - 1)
    d, gap = em * 0.66, em * 0.2
    x0 = x - {"l": 0.0, "m": (w + gap + d) / 2, "r": w + gap + d}[anchor[0]]
    L.text(x0, y, s, em, B, "l" + anchor[1], c, track=track)
    rx = x0 + w + gap
    L.d.ellipse([L.P(rx), L.P(y - em * 0.7), L.P(rx + d), L.P(y - em * 0.7 + d)], outline=c, width=max(1, L.P(em * 0.07)))
    L.text(rx + d / 2, y - em * 0.7 + d / 2, "R", d * 0.62, B, "mm", c)


def ul_mark(L, x, y, d, file_no=None, color=None, listed_em=None):
    """c-UL-us LISTED with the file number and I.T.E. beside it. (x, y) is the circle's top-left."""
    L.text(x - d * 0.08, y + d * 0.62, "c", d * 0.42, B, "rs", color)
    L.ul(x, y, d, "UL", None, color)
    L.text(x + d * 1.08, y + d * 0.62, "us", d * 0.36, B, "ls", color)
    L.text(x + d / 2, y + d + listed_em * 0.95 if listed_em else y + d * 1.32, "LISTED", listed_em or d * 0.27, B, "ms", color)
    if file_no:
        L.text(x + d * 1.75, y + d * 0.55, file_no, d * 0.3, R, "ls", color)
        L.text(x + d * 1.75, y + d * 0.95, "I.T.E.", d * 0.3, R, "ls", color)


# ── tower routers: black WiFi-credentials label at the top of the rear port bay ──
def tower_cred(name, title, ssid, pw, model, w=56, h=41, arch=None, title_em=3.7, bg=BLACK, xm=0.085, qfrac=0.33):
    """Laid out from the CBE1V1K / SBE1V1K / SAX2V1S guide drawings: a centred bold title, the
    network name and password block flush left, a white QR tile about a third of the sticker's
    width under it, the app prompt beside the QR and the model number right-aligned on the QR's
    bottom line. Sizes scale with the sticker width (56 mm is the drawing's CBE1V1K)."""
    k = w / 56.0
    L = Label(w, h, bg=bg, ink=WHITE, radius=1.6, shape="arch", arch=arch if arch is not None else w * 0.3)
    tl = title.split("\n")
    te = title_em * k
    y = (5.0 if len(tl) == 2 else 6.3) * k
    for j, t in enumerate(tl):
        L.text(w / 2, y + j * te * 1.0, t, te, B, "ms", max_w=w * 0.8)
    y += (len(tl) - 1) * te * 1.0
    x = w * xm
    small, big = 1.8 * k, 2.5 * k
    y += 3.8 * k; L.text(x, y, "Default WiFi Network Name:", small, SB, "ls")
    y += 2.65 * k; L.text(x, y, ssid, big, B, "ls", max_w=w - 2 * x)
    y += 2.75 * k; L.text(x, y, "Password:", small, SB, "ls")
    y += 2.65 * k; L.text(x, y, pw, big, B, "ls", max_w=w - 2 * x)
    qy = y + 1.7 * k
    s = min(w * qfrac, h - 1.5 - qy)
    L.box(x, qy, s, s, 0, fill=WHITE, radius=1.1 * k)
    L.qr(x + 0.95 * k, qy + 0.95 * k, s - 1.9 * k, name, color=INK)
    tx = x + s + 1.9 * k
    ty = qy + s * 0.47
    L.text(tx, ty, "To change WiFi name,", small, SB, "ls", max_w=w - tx - 1.5)
    L.text(tx, ty + 2.35 * k, "download the app:", small, SB, "ls", max_w=w - tx - 1.5)
    L.text(tx, ty + 5.0 * k, "spectrum.net/getapp", big, B, "ls", max_w=w - tx - 1.5)
    L.text(w * 0.87, qy + s, model, 2.3 * k, B, "rs")
    save(L, name)


# ── tower routers: white serial label in the recess on the blue foot ──
def router_bottom():
    """CBE1V1K, laid out from the FCC photo of the real label (66 x 36 mm)."""
    L = Label(66, 36, bg=PAPER, ink=INK, radius=1.3)
    lines(L, 2.4, 5.0, ["WiFi 7 Router", "with Backup"], 3.7, B, lead=1.0)
    L.text(2.4, 15.1, "CBE1V1K", 2.75, B, "ls")
    L.text(2.4, 18.4, "H/W Version: 1.0", 2.0, B, "ls")
    L.text(2.4, 20.6, "Rating: 6.1-8.4V", 2.0, B, "ls")
    L.dc(18.6, 19.55, 2.0); L.text(21.1, 20.6, "5.8A", 2.0, B, "ls")
    L.text(9.9, 22.8, "or 12.0V", 2.0, B, "ls")
    L.dc(18.6, 21.75, 2.0); L.text(21.1, 22.8, "3.5A", 2.0, B, "ls")
    ul_mark(L, 4.2, 25.6, 4.4, "E188325")
    code_rows(L, 32.3, 62.6, 2.3, [("Serial:", "71KW2448400F3A9", "71KW2448400F3A9"),
                                   ("MAC:", "A4C8B0E31F6C", "A4C8B0E31F6C"),
                                   ("IMEI:", IMEI, IMEI)], 3.3, 2.05, lead=7.75)
    lines(L, 62.6, 28.0, ["Askey Computer Corp.", "Factory ID: 7", "Made in Vietnam", "FCC ID: H8NCBE1V1K"], 1.95, B, lead=1.12, anchor="rs")
    save(L, "router-bottom")


def small_bottom(name, title, made, serial, mac, w=56, h=15, mac_fmt=None):
    """WiFi 7 / 6E / extender: title and three short lines left, Serial and MAC barcodes right
    (about 3.8 : 1, as drawn in the guides)."""
    L = Label(w, h, bg=PAPER, ink=INK, radius=1.0)
    em = 1.5
    if title:
        L.text(1.8, 4.2, title, 2.6, B, "ls", max_w=w * 0.47 - 2.6)
    lines(L, 1.8, 7.5 if title else 4.0, [f"Made in {made}", "Factory ID: 12", "H/W Version: 1.0"], em, B, lead=1.2)
    code_rows(L, w * 0.5, w - 1.8, 1.2, [("Serial:", serial, serial), ("MAC:", mac_fmt or mac, mac)], 3.0, em, lead=6.7)
    save(L, name)


PROP = ["PROPERTY OF CHARTER COMMUNICATIONS (SPECTRUM)",
        "Equipment use is subject to Spectrum's service agreement, including its",
        "arbitration provisions (available at www.spectrum.com). This equipment is",
        "provided \"as is\", and user accepts all risk of loss/damages from use."]
PART15 = ["This device complies with Part 15 of the FCC Rules. Operation is subject to",
          "the following two conditions: (1) this device may not cause harmful",
          "interference, and (2) this device must accept any interference",
          "received, including interference that may", "cause undesired operation."]


def recess(L, hole, pad=0.35, width=0.55, radius=1.6):
    """The edge of the shallow recess the paper label sits in (it reads as a dark outline)."""
    hx, hy, hw, hh = hole
    L.box(hx - pad, hy - pad, hw + 2 * pad, hh + 2 * pad, width, radius=radius + pad)


def foot_text(name, w, h, model, hole, ink, layout="wifi7", maker="Askey Computer Corp.", rating="12V 3A",
              grantee="H8N", ul_file="E188325"):
    """Text moulded into the blue rubber foot around the serial label (tone on tone), laid out like
    the model's user guide drawing. hole = (x, y, w, h) of the paper label, kept clear.
    layout "wifi7" (also the extender): model on top, legal lines centred, WEEE left and UL right of
    the label, an FCC / Charter Spectrum / maker row under it, then Part 15.
    layout "wifi6e": Charter Spectrum on top, UL and WEEE left, model and maker right."""
    L = Label(w, h, bg=ink, ink=ink, radius=0, shape="clear")
    hx, hy, hw, hh = hole
    cx = w / 2
    recess(L, hole)
    side_y = hy + hh / 2
    if layout == "wifi7":
        L.text(cx, hy - 14.8, model, 3.0, B, "ms")
        lines(L, cx, hy - 10.6, PROP, 1.32, B, lead=1.3, anchor="ms")
        L.weee(hx - 9.0, side_y - 4.2, 7.2)
        ul_mark(L, hx + hw + 3.2, side_y - 3.2, 4.0, ul_file)
        y2 = hy + hh + 4.0
        x0, x1 = cx - 36.0, cx + 36.0
        L.fcc(x0, y2 - 0.4, 3.4)
        lines(L, x0 + 7.2, y2 + 1.2, ["FOR INDOOR USE ONLY", "FCC ID: " + grantee + model], 1.3, B, lead=1.3)
        wordmark(L, cx + 1.0, y2 + 2.0, 1.6, "ms")
        lines(L, x1, y2 + 1.2, [maker, "Rating: " + rating, "Patent Pending"], 1.25, B, lead=1.3, anchor="rs")
        lines(L, cx, y2 + 7.4, PART15, 1.32, B, lead=1.3, anchor="ms")
    else:  # wifi6e
        wordmark(L, cx, hy - 14.6, 2.0, "ms")
        lines(L, cx, hy - 10.6, PROP, 1.32, B, lead=1.3, anchor="ms")
        ul_mark(L, hx - 15.5, hy + 0.6, 3.8, ul_file)
        L.weee(hx - 13.2, hy + 9.4, 7.0)
        L.text(hx + hw + 2.6, side_y - 2.0, model, 2.6, B, "ls")
        lines(L, hx + hw + 2.6, side_y + 1.4, [maker, "Rating: " + rating, "Patent Pending"], 1.25, B, lead=1.3)
        y2 = hy + hh + 4.0
        fw = L.fcc(cx - 13.0, y2 - 0.4, 3.4)
        lines(L, cx - 13.0 + fw + 1.2, y2 + 1.2, ["FOR INDOOR USE ONLY", "FCC ID: " + grantee + model], 1.3, B, lead=1.3)
        lines(L, cx, y2 + 7.4, PART15, 1.32, B, lead=1.3, anchor="ms")
    save(L, name, colors=4, hole=hole)


def router_foot(ink):
    """CBE1V1K: laid out from the FCC photo and the guide drawing. Two left-aligned blocks the width
    of the label, above and below it, then FC mark, WEEE bin and a three-line stack centred under them."""
    w, h = 100, 88
    hole = (17.0, 24.0, 66.0, 36.0)
    hx, hy, hw, hh = hole
    L = Label(w, h, bg=ink, ink=ink, radius=0, shape="clear")
    recess(L, hole)
    em, lead = 2.2, 1.25
    top = ["PROPERTY OF CHARTER COMMUNICATIONS (SPECTRUM)",
           "Equipment use is subject to Spectrum's service agreement,",
           "including its arbitration provisions (available at",
           "www.spectrum.com). This equipment is provided \"as is\", and",
           "user accepts all risk of loss/damages from use."]
    bottom = ["This device complies with Part 15 of the FCC Rules. Operation",
              "is subject to the following two conditions: (1) this device may",
              "not cause harmful interference, and (2) this device must",
              "accept any interference received, including interference that",
              "may cause undesired operation."]
    y0 = hy - 2.4 - (len(top) - 1) * em * lead
    for k, s in enumerate(top):
        L.text(hx, y0 + k * em * lead, s, em, SB, "ls", max_w=hw)
    y1 = hy + hh + 2.4 + em
    for k, s in enumerate(bottom):
        L.text(hx, y1 + k * em * lead, s, em, SB, "ls", max_w=hw)
    # the bottom row: FC mark, WEEE bin, then Charter Spectrum / FOR INDOOR USE ONLY / Patent Pending
    yr = y1 + (len(bottom) - 1) * em * lead + 2.0
    stack = ["Charter Spectrum ®", "FOR INDOOR USE ONLY", "Patent Pending"]
    sw = max(L.width(s, 1.3, B) for s in stack)
    total = 3.6 * 1.75 + 2.0 + 4.6 * 0.62 + 2.4 + sw
    x = w / 2 - total / 2
    x += L.fcc(x, yr + 0.3, 3.6) + 2.0
    L.weee(x, yr, 4.6); x += 4.6 * 0.62 + 2.4
    lines(L, x, yr + 1.3, stack, 1.3, B, lead=1.18)
    save(L, "router-foot", colors=4, hole=hole)


# ── WiFi 6E MDU wall router: two white stickers on the wall-side back ──
def wall_router():
    L = Label(62, 26, bg=WHITE, ink=INK, radius=1.4)
    L.text(2.2, 5.0, "WiFi 6E MDU Router", 3.4, B, "ls")
    L.text(59.8, 4.6, "MAX2V1K", 1.9, R, "rs")
    L.qr(2.4, 7.2, 16.5, "wall-cred")
    x = 21.2
    L.text(x, 8.8, "To change WiFi name, scan code or visit:", 1.45, SB, "ls")
    L.text(x, 11.9, "spectrum.net/getapp", 2.8, B, "ls")
    L.text(x, 14.7, "Default WiFi Network Name:", 1.45, SB, "ls")
    L.text(x, 17.8, "SpectrumSetup-7C2E", 2.8, B, "ls")
    L.text(x, 20.6, "Password:", 1.45, SB, "ls")
    L.text(x, 23.7, "SilverCanyonOrbit48210", 2.8, B, "ls", max_w=59.8 - x)
    save(L, "wifi6e-wall-cred")
    L = Label(36, 33, bg=WHITE, ink=INK, radius=1.4)
    code_rows(L, 2.0, 34.0, 1.8, [("Serial:", "NQ1230250077412", "NQ1230250077412"), ("MAC:", "70E4A2C915B8", "70E4A2C915B8")],
              3.4, 1.6, lead=7.6, fname=B, fval=B)
    lines(L, 2.0, 19.6, ["Made in Philippines", "H/W Version: 1.0", "Factory ID: 03"], 1.55, B, lead=1.22)
    lines(L, 2.0, 27.0, ["FCC ID: H8NMAX2V1K", "Rating: 12V 3A, PoE 54V 1A"], 1.35, SB, lead=1.25)
    save(L, "wifi6e-wall-serial")


# ── WiFi 6: tall black sticker on the ledge inside the side port scoop ──
def wifi6_back():
    """The black sticker on the front ledge of the WiFi 6's side port scoop (owner photos of SAX1V1K
    units): a white barcode strip across its top reads level; everything under it is printed sideways,
    reading bottom to top, with the QR toward the top and the model number at the bottom corner."""
    w, h = 20, 86
    L = Label(w, h, bg=BLACK, ink=WHITE, radius=1.0)
    # the white strip: one barcode over serial, MAC and hardware version
    L.box(1.2, 1.2, w - 2.4, 9.0, 0, fill=WHITE, radius=0.4)
    L.barcode(2.0, 1.9, w - 4.0, 2.4, "60KW2447039175", color=INK)
    L.text(2.0, 5.6, "Serial:  60KW2447039175", 1.05, SB, "ls", color=INK, max_w=w - 4.0)
    L.text(2.0, 7.2, "MAC:  90:D3:CF:4A:6E:12", 1.05, SB, "ls", color=INK, max_w=w - 4.0)
    L.text(w - 2.0, 8.8, "HW Version: 7.3", 1.0, R, "rs", color=INK)
    # the sideways part, drawn level on its own strip (reading left to right) and turned a quarter
    T = Label(74, w, bg=BLACK, ink=WHITE, radius=0)
    T.text(2.5, 18.9, "SAX1V1K", 1.1, R, "ls")
    x = 14.0
    T.text(x, 6.0, "WiFi 6 Router", 3.0, SB, "ls")
    T.text(x, 8.9, "Default WiFi Network Name:", 1.25, SB, "ls")
    T.text(x, 11.1, "SpectrumSetup-4D", 1.7, SB, "ls")
    T.text(x, 13.4, "Password:", 1.25, SB, "ls")
    T.text(x, 15.6, "meadowlantern428", 1.7, SB, "ls")
    T.box(44.0, 2.0, 14.0, 14.0, 0, fill=WHITE, radius=0.8)
    T.qr(44.7, 2.7, 12.6, "wifi6", color=INK)
    T.text(60.0, 13.2, "To change WiFi name,", 1.05, R, "ls", max_w=13.0)
    T.text(60.0, 14.7, "download the app:", 1.05, R, "ls", max_w=13.0)
    T.text(60.0, 16.3, "spectrum.net/getapp", 1.1, B, "ls", max_w=13.0)
    im = T.im.rotate(90, expand=True)
    L.im.paste(im.convert(L.im.mode), (0, L.P(11.0)))
    save(L, "wifi6-back")


def wifi6_foot():
    """WiFi 6: the guide shows no underside sticker; the regulatory text is moulded into the black
    rubber base instead, grey on black (inferred from the WiFi 6E's foot)."""
    w, h = 84, 56
    L = Label(w, h, bg=(70, 72, 76), ink=(70, 72, 76), radius=0, shape="clear")
    cx = w / 2
    L.text(cx, 8.0, "SAX1V1K", 3.0, B, "ms")
    wordmark(L, cx, 11.6, 1.6, "ms")
    lines(L, cx, 15.6, PROP, 1.3, B, lead=1.3, anchor="ms")
    y = 25.0
    ul_mark(L, cx - 23.0, y, 4.0, "E188325")
    L.weee(cx - 5.5, y - 0.6, 6.6)
    fw = L.fcc(cx + 4.0, y + 0.8, 3.4)
    lines(L, cx + 4.0 + fw + 1.0, y + 2.0, ["FOR INDOOR USE ONLY", "FCC ID: H8NSAX1V1K"], 1.3, B, lead=1.3)
    lines(L, cx, y + 10.0, ["Askey Computer Corp.", "Rating: 12V 2.5A", "Patent Pending"], 1.3, B, lead=1.3, anchor="ms")
    lines(L, cx, y + 16.6, PART15, 1.3, B, lead=1.3, anchor="ms")
    save(L, "wifi6-foot", colors=4)


# ── WiFi 5 Wave 2: tall white barcode label beside a black credentials label ──
def wifi5_back():
    """RAC2V2S (Sagemcom) back, after the user's photos: a white serial / MAC sticker standing on
    end, a black credentials sticker in typewriter type, white small print on end beside the jacks,
    and two small blocks of print on the base. Every serial, MAC, name and password is made up."""
    INNER = Label(40, 18.6, bg=WHITE, ink=INK, radius=0)
    INNER.text(2.0, 3.2, "Serial: QS2007310004182", 1.7, R, "ls")
    INNER.barcode(2.0, 4.0, 34, 3.6, "QS2007310004182")
    INNER.text(2.0, 10.4, "MAC: F0:81:75:3C:2A:64", 1.7, R, "ls")
    INNER.barcode(2.0, 11.2, 34, 3.6, "F081753C2A64")
    INNER.text(2.0, 17.3, "Made in Indonesia", 1.25, R, "ls")
    L = Label(18.6, 40, bg=WHITE, ink=INK, radius=0.6)
    L.im.paste(INNER.im.rotate(90, expand=True), (0, 0))
    save(L, "wifi5-barcodes")
    L = Label(41, 27, bg=BLACK, ink=WHITE, radius=1.0)
    rows = ["WiFi Network Name (SSID):", "MySpectrumWiFiB4-2G", "MySpectrumWiFiB4-5G", "WiFi Password:",
            "quietharbor417", "Router Login: http://192.168.1.1", "User Name:    admin", "Password:     admin"]
    for k, r in enumerate(rows):
        L.text(1.6, 3.6 + k * 3.05, r, 2.55, "monob" if k in (1, 2, 4) else "mono", "ls", max_w=38)
    save(L, "wifi5-cred")
    PRINT = (226, 229, 233)
    def on_end(name, w, h, rows, ems, fonts, lead):
        """rows of print laid along a w x h strip, then stood on end to read bottom to top"""
        S = Label(h, w, bg=PRINT, ink=PRINT, radius=0, shape="clear")
        y = 0.0
        for r, em, f in zip(rows, ems, fonts):
            y += em * lead
            S.text(0.2, y, r, em, f, "ls", max_w=h - 0.4)
        L = Label(w, h, bg=PRINT, ink=PRINT, radius=0, shape="clear")
        rot = S.im.rotate(90, expand=True)
        L.im.paste(rot, (0, 0), rot)
        save(L, name, colors=4)
    on_end("wifi5-print", 8.2, 84, ["PROPERTY OF CHARTER COMMUNICATIONS (SPECTRUM)",
           "Equipment use is subject to Spectrum's service agreement, including its arbitration provisions. (available at",
           "www.spectrum.com) This equipment is provided “as is”, and user accepts all risk of loss/damages from use."],
           (1.75, 1.45, 1.45), ("bold", SB, SB), 1.35)
    on_end("wifi5-base-l", 8.6, 26, ["RAC2V2S   Sagemcom", "FAST5280", "FCC ID: VW3FAST5280", "Rating: 12V ⎓ 2.5A"],
           (1.35, 1.35, 1.25, 1.25), ("bold", "bold", SB, SB), 1.45)
    on_end("wifi5-base-r", 9.4, 28, ["This device complies with Part 15 of the", "FCC Rules. Operation is subject to the",
           "following two conditions: (1) this device may", "not cause harmful interference, and (2) this",
           "device must accept any interference received,", "including interference that may cause",
           "undesired operation."], (1.05,) * 7, (SB,) * 7, 1.3)


# ── WiFi 7 extender: blue QR plate above the ports ──
def extender_plate():
    """Printed in white straight onto the blue plate the model already has (not a sticker), laid out
    as the EBE1V1K drawing has it: the title centred, a tile-less QR at left, the app prompt beside it
    and the model number right-aligned on the QR's bottom line. 50 x 50 mm on the lengthened plate."""
    w, h = 50, 50
    L = Label(w, h, bg=WHITE, ink=WHITE, radius=0, shape="clear")
    L.text(w / 2, 11.5, "WiFi 7 Extender", 3.7, B, "ms")
    q = 19.5
    L.qr(4.2, 19.0, q, "extender")
    tx = 4.2 + q + 2.2
    L.text(tx, 25.6, "To change WiFi name,", 1.85, SB, "ls", max_w=w - tx - 1.2)
    L.text(tx, 28.1, "download the app:", 1.85, SB, "ls", max_w=w - tx - 1.2)
    L.text(tx, 31.4, "spectrum.net/getapp", 2.3, B, "ls", max_w=w - tx - 1.2)
    L.text(w * 0.9, 19.0 + q - 0.2, "EBE1V1K", 2.2, B, "rs")
    save(L, "extender-plate", colors=4)


# ── WiFi 5 plug-in pod: printed straight onto the plug face ──
def pod_face():
    """Printed straight onto the plug face (MAPV1S photo): a warm grey disc inside the blue vent ring,
    the blades standing out of its upper half and crossing the top of the QR row."""
    # Measured off the photo against the blades (whose 12.7 mm spacing the model shares): the QR is
    # a quarter of the disc and touches the left blade, the two app lines start at that blade and run
    # through the blade rows, and the barcode spans most of the disc.
    w = h = 40
    T = 11.0                                   # QR top; the blades' roots cover rows 9.2-14.6
    L = Label(w, h, bg=(206, 201, 191), ink=(40, 40, 42), radius=0, shape="disc")
    L.qr(4.0, T, 9.8, "pod")
    L.text(15.4, T + 2.0, "To manage your WiFi network,", 1.45, B, "ls")
    L.text(15.4, T + 3.8, "download the My Spectrum app.", 1.40, B, "ls")
    L.text(15.6, T + 8.4, "spectrum.net/getapp", 1.95, B, "ls")
    L.barcode(4.7, T + 9.9, 31.4, 3.5, "SA9ED4C0B7F1A")
    L.text(4.9, T + 15.1, "Serial:", 1.5, B, "ls")
    L.text(36.1, T + 15.1, "SA9ED4C0B7F1A", 1.5, B, "rs")
    L.text(21.1, T + 17.6, "Property of Charter Communications", 1.55, B, "ms")
    L.text(8.7, T + 19.9, "MAPV1S", 1.6, B, "ls")
    faint = (158, 153, 144)  # the barely-there rating lines and mark under the property line
    L.text(17.6, T + 19.8, "100-240V~ 50/60Hz 0.45A", 0.85, R, "ls", faint)
    L.text(w / 2, T + 22.0, "Sagemcom  ·  Made in Vietnam", 0.85, R, "ms", faint)
    L.ul(32.0, T + 18.9, 2.2, "UL", None, faint)
    save(L, "pod-face", colors=8)


# ── modems: MDU-style serial label with QR and CM/MTA MAC barcodes ──
MODEM_LABEL = (62, 23)   # the guide render's EA2251SCS sticker is about 2.7 : 1


def wrap(L, text, em, f, max_w):
    """Greedy word wrap to max_w millimetres."""
    out, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if cur and L.width(t, em, f) > max_w:
            out.append(cur); cur = word
        else:
            cur = t
    return out + ([cur] if cur else [])


def modem_label(name, title, made, macs, serial, note=None):
    """Measured off the EA2251SCS render: QR top-left with Made in / Factory ID tucked under it,
    the bold title and the app prompt beside it, three barcode rows down the right half and the
    H/W version under them."""
    w, h = MODEM_LABEL
    L = Label(w, h, bg=WHITE, ink=INK, radius=0.9)
    L.qr(1.45, 1.45, 13.4, name)
    lines(L, 1.45, 17.6, [f"Made in {made}", "Factory ID: 21"], 1.7, SB, lead=1.16)
    x = 15.6
    te = min(2.5, 2.5 * 19.6 / L.width(title, 2.5, B))
    L.text(x, 3.9, title, te, B, "ls")
    L.text(x, 6.15, note or "To manage your\naccount, download the\nMy Spectrum app:", 1.65, R, "ls", spacing=0.03)
    L.text(x, 11.3, "Spectrum.net/getapp", 1.65, B, "ls")
    rows = [(n, v, v) for n, v in macs] + [("Serial:", serial, serial)]
    code_rows(L, 36.0, w - 1.2, 1.2, rows, 2.6, 1.6, lead=4.95, fname=SB, fval=SB, gap=0.1)
    L.text(36.0, 20.6, "H/W Version: 1.0", 1.6, SB, "ls")
    save(L, name)


PART15_TEXT = ("This device complies with Part 15 of the FCC Rules. Operation is subject to the following "
               "two conditions: (1) this device may not cause harmful interference, and (2) this device must "
               "accept any interference received, including interference that may cause undesired operation.")
PROP_TEXT = ("PROPERTY OF CHARTER COMMUNICATIONS (SPECTRUM). Equipment use is subject to Spectrum's service "
             "agreement, including its arbitration provisions (available at www.spectrum.com). This equipment "
             "is provided \"as is\", and user accepts all risk of loss/damages from use.")


def case_print(name, model, rating, ink=(96, 98, 104), maker=None, ul_file="E313020"):
    """Regulatory text pad-printed on a flat underside round the white label, measured off the
    EA2251SCS render: FCC block on top, the model number over the label, the property notice,
    rating, UL and WEEE under it. The label sits in the hole."""
    lw, lh = MODEM_LABEL
    w, h = 92, 84
    hole = (6.0, 31.0, lw, lh)
    L = Label(w, h, bg=ink, ink=ink, radius=0, shape="clear")
    L.fcc(6.0, 1.0, 2.9); L.text(11.8, 3.4, "TESTED TO COMPLY WITH FCC STANDARDS", 1.4, B, "ls")
    L.text(6.0, 7.6, "For Indoor Use Only", 1.6, B, "ls")
    lines(L, 6.0, 10.7, ["This device complies with Part 15 of the FCC Rules.", "Operation is subject to the following two",
                         "conditions: (1) this device may not cause harmful", "interference, and (2) this device must accept any",
                         "interference received, including interference that", "may cause undesired operation."], 1.5, B, lead=1.22)
    L.text(6.0, 27.4, model, 3.3, B, "ls")
    wordmark(L, 6.0 + lw, 27.0, 1.5, "rs")
    y = 31.0 + lh + 5.0
    lines(L, 6.0, y, ["PROPERTY OF CHARTER COMMUNICATIONS (SPECTRUM)",
                      "Equipment use is subject to Spectrum's service agreement,",
                      "including its arbitration provisions (available at",
                      "www.spectrum.com). This equipment is provided \"as is\",",
                      "and user accepts all risk of loss/damages from use."], 1.5, B, lead=1.25)
    L.text(6.0, y + 12.6, "Rating: " + rating, 1.5, B, "ls")
    L.text(6.0, y + 19.4, (maker + "  ·  " if maker else "") + "Patent Pending", 1.5, B, "ls")
    d, ux, uy = 4.9, 40.7, y + 9.5
    ul_mark(L, ux, uy, d, None, listed_em=2.1)
    for k, s in enumerate(("I.T.E.", ul_file, "AVC")):
        L.text(ux + d / 2, uy + d + 2.1 * 0.95 + 1.65 * (k + 1), s, 1.5, B, "ms")
    L.weee(52.8, y + 9.4, 9.2)
    save(L, name, colors=4, hole=hole)


def tower_print(name, model, rating, ink, maker=None, ul_file="E313020"):
    """The same text for a slim tower's underside: the label runs along the length of the base with
    the FCC block and model number before it and the property notice, rating, UL and WEEE after it."""
    lw, lh = MODEM_LABEL
    w, h = 150, 44
    hole = (44.0, 10.5, lw, lh)
    L = Label(w, h, bg=ink, ink=ink, radius=0, shape="clear")
    em, lead = 1.4, 1.26
    x, bw = 3.0, 38.5
    L.text(x, 9.0, model, 3.4, B, "ls")
    wordmark(L, x, 12.4, 1.4, "ls")
    fw = L.fcc(x, 14.6, 2.7)
    lines(L, x + fw + 1.0, 16.2, ["TESTED TO COMPLY", "WITH FCC STANDARDS"], 1.2, B, lead=1.25)
    L.text(x, 21.6, "For Indoor Use Only", em, B, "ls")
    lines(L, x, 21.6 + em * lead, wrap(L, PART15_TEXT, em, B, bw), em, B, lead=lead)
    x = 108.5
    y = lines(L, x, 9.0, wrap(L, PROP_TEXT, em, B, bw), em, B, lead=lead)
    lines(L, x, y + 3.2, ["Rating: " + rating] + ([maker] if maker else []) + ["Patent Pending"], em, B, lead=lead)
    d, ux, uy = 3.8, x + 1.6, 29.6
    ul_mark(L, ux, uy, d, None, listed_em=1.3)
    for k, t in enumerate(("I.T.E.", ul_file, "AVC")):
        L.text(ux + d / 2, uy + d + 1.3 * 0.95 + 1.3 * (k + 1), t, 1.2, B, "ms")
    L.weee(x + 15.5, 30.4, 7.4)
    save(L, name, colors=4, hole=hole)


def modem_rear(ink=(218, 223, 226)):   # the model's "Legends • warm white" (0.70, 0.74, 0.76 linear)
    """The ES2251's rear port legends, pad-printed in warm white (the model had them as thin 3D
    text). A 26 x 160 mm strip down the middle of the back, top edge 183 mm above the floor; each word
    sits where the model's own legend was: (word, centre x and baseline height on the case in mm, em)."""
    w, h, top = 26.0, 160.0, 183.0
    L = Label(w, h, bg=ink, ink=ink, radius=0, shape="clear")
    for word, x, z, em in (("Voice", 0.05, 179.07, 2.5), ("2", 11.0, 167.25, 2.4), ("1", 10.99, 153.25, 2.4),
                           ("Cable", -0.02, 83.70, 2.5), ("Ethernet", -0.10, 61.23, 2.5),
                           ("Power", -0.09, 40.82, 2.5), ("Battery", -0.07, 26.60, 1.65)):
        # seen from behind, the case's +x is on the viewer's left
        L.text(w / 2 - x, top - z, word, em, SB, "ms")
    save(L, "modem-rear", colors=4)


def hitron_back():
    """Small rear sticker between the voice jacks and the cable connector."""
    w, h = 30, 20
    L = Label(w, h, bg=WHITE, ink=INK, radius=0.8)
    L.text(1.4, 3.4, "EN2251", 2.2, B, "ls")
    L.text(w - 1.4, 3.3, "D3.1 eMTA", 1.0, SB, "rs")
    code_rows(L, 1.4, w - 1.4, 4.6, [("S/N:", "EN22510A7731562", "EN22510A7731562"),
                                     ("CM MAC:", "68B6FC4E9A12", "68B6FC4E9A12")], 3.0, 1.1, lead=5.6, fname=B, fval=SB)
    L.text(1.4, h - 1.3, "Hitron Technologies", 1.0, B, "ls")
    L.text(w - 1.4, h - 1.3, "Made in Taiwan", 1.0, B, "rs")
    save(L, "hitron-back")


def wall_modem_side():
    """The barcode strip on the top edge: only 13 mm tall, so it is drawn at twice the usual pixel
    density and in bold; at 16 px/mm its 1.2 mm fields were two-pixel strokes that greyed out."""
    import labelkit
    px = labelkit.PX
    labelkit.PX = px * 2
    try:
        L = Label(44, 13, bg=WHITE, ink=INK, radius=0.8)
        L.text(1.6, 3.6, "D3.1 MDU Modem", 2.1, B, "ls")
        L.barcode(1.6, 6.2, 18.0, 2.4, "NQ1230250061937")
        L.text(1.6, 11.3, "Serial:", 1.2, B, "ls"); L.text(19.6, 11.3, "NQ1230250061937", 1.2, B, "rs")
        code_rows(L, 23.0, 42.4, 0.9, [("CM MAC:", "9C3DCF6A10B4", "9C3DCF6A10B4"), ("MTA MAC:", "9C3DCF6A10B6", "9C3DCF6A10B6")],
                  2.4, 1.2, lead=5.6, fname=B, fval=B)
        save(L, "wall-modem-side")
    finally:
        labelkit.PX = px


# ── Arris TM1602A voice modem (photos of the user's unit, Arris's TM1602 user guide) ──
def tm1602():
    """Front and rear pad print, the bottom rating label and the 911 notice. Every serial and MAC is made up."""
    from PIL import Image, ImageDraw
    from labelkit import font, PX
    GREY = (206, 209, 213)
    L = Label(151, 30, bg=GREY, ink=GREY, radius=0, shape="clear")
    d, c = L.d, GREY + (255,)
    P = L.P
    leds = [("Tel 2", 102.0, "tel"), ("Tel 1", 110.5, "tel"), ("Online", 119.0, "online"), ("US/DS", 127.5, "usds"), ("Power", 136.0, "power")]
    for name, x, icon in leds:
        f = font("sb", 1.75)
        tw = d.textlength(name, font=f)
        im = Image.new("RGBA", (int(tw) + 8, P(2.6)), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((4, P(2.0)), name, font=f, fill=c, anchor="ls")
        im = im.rotate(52, expand=True, resample=Image.BICUBIC)
        L.im.paste(im, (P(x - 1.0) - im.width, P(2.2)), im)
        cx, cy, r = x, 11.0, 1.05
        lw = max(1, P(0.32))
        if icon == "power":
            d.arc([P(cx - r), P(cy - r), P(cx + r), P(cy + r)], -55, 235, fill=c, width=lw)
            d.line([P(cx), P(cy - r - 0.25), P(cx), P(cy - 0.1)], fill=c, width=lw)
        elif icon == "online":
            d.arc([P(cx - r), P(cy - r), P(cx + r), P(cy + r)], 200, 340, fill=c, width=lw)
            d.arc([P(cx - r), P(cy - r), P(cx + r), P(cy + r)], 20, 160, fill=c, width=lw)
            for ax, ay, s in ((cx + r, cy, -1), (cx - r, cy, 1)):
                d.polygon([(P(ax - 0.45), P(ay + 0.05 * s)), (P(ax + 0.45), P(ay + 0.05 * s)), (P(ax), P(ay - 0.55 * s))], fill=c)
        elif icon == "usds":
            for dy in (-0.55, 0.55):
                pts = [(P(cx - 1.1 + 2.2 * k / 16), P(cy + dy + 0.35 * math.sin(k / 16 * 2 * math.pi))) for k in range(17)]
                d.line(pts, fill=c, width=lw)
        else:
            d.arc([P(cx - r), P(cy - r * 1.15), P(cx + r), P(cy + r * 1.15)], 105, 255, fill=c, width=P(0.5))
            for a in (105, 255):
                ex, ey = cx + r * math.cos(math.radians(a)), cy + r * 1.15 * math.sin(math.radians(a))
                d.ellipse([P(ex - 0.1), P(ey - 0.35), P(ex + 0.6), P(ey + 0.35)], fill=c)
    # ARRIS with its arrow swoosh, wide-spaced like the moulded logo
    em = 5.0
    track = (36.0 - L.width("ARRIS", em, "segoe")) / 4
    L.text(17.0, 20.5, "ARRIS", em, "segoe", "ls", track=track)
    def bez(t, p0, p1, p2):
        return tuple((1 - t) ** 2 * a + 2 * (1 - t) * t * b + t * t * e for a, b, e in zip(p0, p1, p2))
    p0, p1, p2 = (19.0, 15.6), (32.0, 14.6), (45.5, 9.6)
    up, dn = [], []
    for k in range(25):
        t = k / 24
        x, y = bez(t, p0, p1, p2)
        w = 0.08 + 0.42 * t
        up.append((P(x), P(y - w))); dn.append((P(x), P(y + w)))
    d.polygon(up + dn[::-1], fill=c)
    d.polygon([(P(44.0), P(9.4)), (P(50.5), P(7.6)), (P(45.6), P(11.6)), (P(45.6), P(10.2))], fill=c)
    L.text(148.0, 27.4, "TM1602", 2.3, B, "rs")
    save(L, "tm1602-front", colors=4)

    # the parting line down the front: TM1602 sits in the narrow band between it and the edge
    # (traced off a close photo of the front; y is mm down from the top edge as drawn lying flat)
    INK = (6, 6, 7)
    L = Label(151, 30, bg=INK, ink=INK, radius=0, shape="clear")
    knots = [(0.0, 17.5), (6.0, 20.5), (18.0, 27.0), (40.0, 27.6), (75.0, 23.2), (115.0, 19.8), (151.0, 17.2)]
    pts = []
    for k in range(len(knots) - 1):
        (x0, y0), (x1, y1) = knots[k], knots[k + 1]
        for j in range(12):
            t = j / 12; t = t * t * (3 - 2 * t)
            pts.append((L.P(x0 + (x1 - x0) * j / 12), L.P(y0 + (y1 - y0) * t)))
    pts.append((L.P(151.0), L.P(17.2)))
    L.d.line(pts, fill=INK + (255,), width=max(2, L.P(0.38)), joint="curve")
    save(L, "tm1602-seam", colors=4)

    L = Label(170, 6.2, bg=GREY, ink=GREY, radius=0, shape="clear")
    for s_, x in (("Tel 1", 11.5), ("Tel 2", 22.5), ("Reset", 34.0), ("Cable", 99.0)):
        L.text(x, 2.3, s_, 1.45, SB, "ms")
    L.text(46.5, 2.3, "Ethernet", 1.45, SB, "ms")
    L.text(46.5, 4.4, "10/100/1000", 1.3, SB, "ms")
    save(L, "tm1602-rear", colors=4)

    # the rating label, read along the modem's width with its tops toward the front
    L = Label(89, 44, bg=WHITE, ink=INK, radius=0.8)
    L.text(2.2, 5.4, "ARRIS", 3.4, "segoe", "ls", track=1.3)
    L.text(L.width("ARRIS", 3.4, "segoe") + 4 * 1.3 + 2.5, 3.2, "®", 1.2, R, "ls")
    L.text(24.0, 4.0, "Model: TM1602A", 1.75, R, "ls")
    L.text(26.0, 6.2, "P/N: TM02DLD1602P2", 1.55, R, "ls")
    tri = [(P(2.3), P(10.0)), (P(4.5), P(10.0)), (P(3.4), P(8.1))]
    L.d.polygon(tri, outline=INK, width=P(0.22))
    L.text(3.4, 9.75, "!", 1.2, B, "ms")
    L.text(5.0, 10.0, "DANGER", 1.7, R, "ls")
    lines(L, 2.2, 12.4, ["Mains voltages inside this unit.", "No user serviceable parts inside.", "Refer service to qualified", "personnel only!"], 1.45, R, lead=1.2)
    L.fcc(2.3, 19.6, 3.6)
    L.ul(9.6, 19.2, 4.2, "UL", "LISTED")
    L.weee(15.8, 19.2, 4.6)
    L.box(20.6, 19.8, 3.4, 3.4, 0.25); L.box(21.5, 20.7, 1.6, 1.6, 0.25)
    L.box(25.6, 19.6, 6.4, 3.8, 0.5, radius=0.5)
    L.text(28.8, 22.6, "D3.0", 2.3, B, "ms")
    lines(L, 2.2, 28.2, ["115V ~ 0.6A 50-60 Hz", "US Pat. www.arris.com/legal. Other patents pend-",
                         "ing. © ARRIS 2015 - 2016. All rights reserved.", "Made in China."], 1.3, R, lead=1.22)
    code_rows(L, 41.5, 87.0, 9.0, [("SN:", "6193XB284710562", "6193XB284710562"), ("CMAC:", "3C36E4A1D27B", "3C36E4A1D27B"),
                                   ("MTA MAC:", "3C36E4A1D27C", "3C36E4A1D27C"), ("", "TM1602AP2/NA", "TM1602AP2NA")],
              3.4, 1.75, lead=8.6, fname="monob", fval="monob")
    save(L, "tm1602-label")

    L = Label(41, 65, bg=WHITE, ink=INK, radius=0.6)
    y = lines(L, 2.2, 4.4, ["For Questions or Service", "Please Dial 611 from Your", "Digital Phone"], 2.0, R, lead=1.22)
    L.text(2.2, y + 4.6, "Important Message", 2.3, B, "ls")
    body = [("This cable modem needs electrical power. During a power outage or a cable network "
             "failure, 9-1-1 calling may not be available."),
            ("Your Digital Phone terms of service do not allow moving this modem to a new address. "
             "If it is moved, 9-1-1 calling may not work properly and operators may not be able to "
             "find your location. To set up service at a new address, please call your cable company.")]
    y += 8.8
    for para in body:
        rows = wrap(L, para, 1.95, R, 36.6)
        y = lines(L, 2.2, y, rows, 1.95, R, lead=1.25) + 4.0
    save(L, "tm1602-911")


# ── Invincible WiFi battery (BBS8V1T): the blue base plate, after the user's photos ──
def backup_bottom():
    """The moulded lettering and marks on the blue base plate (read off the photos, letter tops toward the
    plate's +X end), and the white barcode label in the keyhole channel. The serial and date code are made up."""
    INKB = (10, 42, 120)
    L = Label(66, 88, bg=INKB, ink=INKB, radius=0, shape="clear")
    x = 8.5
    L.text(x, 8.6, "Battery Backup", 3.5, B, "ls")
    rows = ["Model No: BBS8V1T", "Input: 11.5 - 12.5V DC ; 3.5A", "Rating: 255.5Wh --- 7.3V DC",
            "Battery Mode Out: 5.9 - 8.4V DC ; 5.8A", "Line Mode Out: 11.2 - 12.5V DC ; 3.5A",
            "Cell Capacity: 35000mAh (5000mAh*7 ; 2S7P)"]
    lines(L, x, 12.8, rows, 1.85, R, lead=1.36)
    L.text(x, 33.0, "Charter  Spectrum", 1.85, R, "ls")
    w = L.width("Charter  Spectrum", 1.85, R)
    L.d.ellipse([L.P(x + w + 1.6), L.P(30.9), L.P(x + w + 4.0), L.P(33.3)], outline=INKB + (255,), width=L.P(0.22))
    L.text(x + w + 2.8, 32.75, "R", 1.45, R, "ms")
    L.text(x + w + 6.0, 33.0, "Patent Pending", 1.85, R, "ls")
    lines(L, x, 67.6, ["Warning: Risk of fire, explosion, and burns.", "Do not disassemble, crush, or heat over 60C."], 1.85, R, lead=1.3)
    # the marks: caution triangle, the take-back house, double insulation, FCC, crossed-out bin, UL
    c = INKB + (255,)
    y0, h = 72.6, 5.0
    lw = L.P(0.3)
    L.d.polygon([(L.P(x), L.P(y0 + h)), (L.P(x + 5.6), L.P(y0 + h)), (L.P(x + 2.8), L.P(y0))], outline=c, width=lw)
    L.text(x + 2.8, y0 + h - 0.6, "i", 2.4, B, "ms")
    hx = x + 8.0
    L.d.line([(L.P(hx), L.P(y0 + h)), (L.P(hx), L.P(y0 + 2.2)), (L.P(hx + 2.6), L.P(y0)), (L.P(hx + 5.2), L.P(y0 + 2.2)),
              (L.P(hx + 5.2), L.P(y0 + h)), (L.P(hx), L.P(y0 + h))], fill=c, width=lw)
    L.d.line([(L.P(hx + 1.4), L.P(y0 + 3.6)), (L.P(hx + 2.6), L.P(y0 + 2.4)), (L.P(hx + 3.8), L.P(y0 + 3.6))], fill=c, width=lw)
    qx = hx + 7.4
    L.box(qx, y0 + 0.3, 4.6, 4.6, 0.3); L.box(qx + 1.2, y0 + 1.5, 2.2, 2.2, 0.3)
    L.fcc(qx + 6.6, y0 + 0.5, 4.2)
    L.weee(qx + 15.2, y0 + 0.1, 5.0)
    L.ul(qx + 20.4, y0 + 0.5, 4.2, "UL", "LISTED")
    L.text(x, 82.0, "Made in Vietnam", 1.85, R, "ls")
    L.text(x + 3.0, 85.4, "TENPAO", 1.85, R, "ls")
    save(L, "backup-bottom", colors=4)

    L = Label(35, 16.5, bg=WHITE, ink=INK, radius=0.5)
    L.barcode(2.0, 1.2, 31, 3.0, "30T03194410C72")
    lines(L, 2.6, 6.6, ["SN:30T03194410C72", "Model:BBS8V1T", "H/W Version: 0.6", "DC: 04125          Y1"], 2.05, R, lead=1.17)
    save(L, "backup-label")


def main():
    # the CBE1V1K drawing's sticker is a navy-black; the SBE1V1K and SAX2V1S ones are black
    tower_cred("router-cred", "WiFi 7 Router\nwith Backup", "SpectrumSetup-6F3A", "LanternOrchardSilver57124", "CBE1V1K",
               bg=(6, 9, 15), xm=0.075, qfrac=0.31)
    tower_cred("wifi7-cred", "WiFi 7 Router", "SpectrumSetup-2B9D", "CopperValleyHarbor38215", "SBE1V1K", title_em=3.9,
               bg=(7, 7, 9))
    tower_cred("wifi6e-cred", "WiFi 6E Router", "SpectrumSetup-81C4", "corneraspect395", "SAX2V1S", w=50, h=40, arch=21,
               title_em=4.1, xm=0.11, qfrac=0.35, bg=(7, 7, 9))
    router_bottom()
    small_bottom("wifi7-bottom", "WiFi 7 Router", "Vietnam", "NQ1230250084216", "A4C8B0E2D7A1", w=56, h=15)
    small_bottom("wifi6e-bottom", "", "Vietnam", "NQ1230250040913", "6C2F8A01B7E4", w=56, h=14.5, mac_fmt="6C:2F:8A:01:B7:E4")
    small_bottom("extender-bottom", "WiFi 7 Extender", "Vietnam", "NQ1230250093127", "A4C8B0F10B26", w=54, h=15)
    FOOT = (24, 66, 150)
    router_foot(FOOT)
    foot_text("wifi7-foot", 100, 70, "SBE1V1K", (22.0, 25.0, 56.0, 15.0), FOOT, rating="12V 3A")
    foot_text("wifi6e-foot", 100, 70, "SAX2V1S", (22.0, 25.0, 56.0, 14.5), FOOT, layout="wifi6e", maker="Sagemcom", rating="12V 2.5A",
              grantee="VW3", ul_file="E314712")   # S-suffix models are Sagemcom's, not Askey's
    foot_text("extender-foot", 100, 70, "EBE1V1K", (23.0, 25.0, 54.0, 15.0), FOOT, rating="12V 2A")
    wall_router()
    wifi6_back()
    wifi6_foot()
    wifi5_back()
    extender_plate()
    pod_face()
    modem_label("wall-modem-label", "D3.1 MDU Modem", "Vietnam",
                [("CM MAC:", "9C3DCF6A10B4"), ("MTA MAC:", "9C3DCF6A10B6")], "NQ1230250061937")
    case_print("wall-modem-print", "EA2251SCS", "54V 1.5A")
    wall_modem_side()
    modem_label("modem-label", "D3.1 Voice Modem", "Vietnam",
                [("CM MAC:", "C8B422D07E31"), ("MTA MAC:", "C8B422D07E33")], "SC2251A0314827")
    modem_label("hitron-label", "D3.1 Voice Modem", "Taiwan",
                [("CM MAC:", "68B6FC4E9A12"), ("MTA MAC:", "68B6FC4E9A14")], "EN22510A7731562")
    hitron_back()
    modem_label("fiber-label", "Fiber Modem", "Vietnam",
                [("WAN MAC:", "D8A75E0C41F2"), ("PON MAC:", "D8A75E0C41F0")], "HM2341N0C3209184")
    DARK = (150, 153, 158)
    tower_print("modem-print", "ES2251", "12V 2.5A", DARK, ul_file="E328906")
    modem_rear()
    tower_print("hitron-print", "EN2251", "12V 2.5A", DARK, maker="Hitron Technologies", ul_file="E302427")
    case_print("fiber-print", "SONUV1H", "12V 2A", DARK, maker="Humax", ul_file="E246417")
    tm1602()
    backup_bottom()
    with open(os.path.join(OUT, "labels.json"), "w") as f:
        json.dump(MANIFEST, f, indent=1)
    print(len(MANIFEST), "labels")


if __name__ == "__main__":
    main()
