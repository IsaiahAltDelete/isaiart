# Puts the make_labels.py stickers onto the /equipment models, inside Blender (via the Blender MCP):
#
#   exec this file into sys.modules["apply_labels"], then  apply_labels.run("router")
#
# run(id) imports models/<id>.glb into a fresh collection "lab_<id>", strips the placeholder label
# geometry the original builders left (fake text, mesh QR codes, blank label slabs), drapes each label
# PNG over the shell with decal.py, and export(id) writes the GLB back with the original object and
# material names. Coordinates are Blender's: up +Z, the front faces -Y, the back +Y.
#
# Each label is placed by its centre, the face's outward normal, the label's up direction and its
# width on the model; the height follows from the PNG's aspect (png/labels.json). The models are not
# to real scale, so widths are chosen against each face, not taken from the label's millimetres.

import bpy, json, os, sys, types

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else \
    r"C:\Users\Dizzy\Documents\Github\isaiart\equipment\tools\labels"
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
MODELS = os.path.join(REPO, "equipment", "models")
PNG = os.path.join(HERE, "png")


def _module(name, fresh=False):
    """decal.py / geometry.py from this folder, loaded once into sys.modules (fresh=True reloads)."""
    m = None if fresh else sys.modules.get(name)
    if m is None:
        path = os.path.join(HERE, name + ".py")
        m = types.ModuleType(name); m.__file__ = path
        exec(compile(open(path, encoding="utf-8").read(), path, "exec"), m.__dict__)
        sys.modules[name] = m
    return m


def _decal():
    return _module("decal")


def manifest():
    with open(os.path.join(PNG, "labels.json"), encoding="utf-8") as f:
        return json.load(f)


BACK, FRONT, DOWN = (0, 1, 0), (0, -1, 0), (0, 0, -1)
UP, TOWARD_BACK = (0, 0, 1), (0, 1, 0)

# remove: islands to delete, as islands_in() arguments. labels: decal() placements.
def tower(legends, cred, bottom, foot, cred_w=0.0505, bottom_w=0.060, bottom_y=0.0025, cred_kind="cred", bottom_lift=0.00035):
    """The Invincible-style tower body (router, WiFi 7 router, WiFi 7 extender): a rounded panel at
    the top of the rear bay, a blue foot with a recessed sticker on the underside."""
    return {
        "remove": [
            # printed text and the mesh QR's light squares on the rear panel (the panel itself stays)
            dict(lo=(-0.0275, 0.034, 0.1163), hi=(0.0275, 0.044, 0.156), objs=[legends]),
            # the dark modules of the mesh QR code on the same panel
            dict(lo=(0.009, 0.0345, 0.119), hi=(0.021, 0.0435, 0.1325), objs=["CBE1V1K"], max_size=0.0055),
            # the grey placeholder sticker on the foot, and its dark text
            dict(lo=(-0.026, -0.016, -0.001), hi=(0.026, 0.016, 0.0006), objs=[legends]),
            dict(lo=(-0.026, -0.016, -0.001), hi=(0.026, 0.016, 0.0006), objs=["CBE1V1K"], max_size=0.004),
        ],
        "labels": [
            dict(name=cred, center=(0, 0.045, 0.1357), normal=BACK, up=UP, w=cred_w, rough=0.75, spec=0.15),
            dict(name=bottom, center=(0, bottom_y, 0), normal=DOWN, up=TOWARD_BACK, w=bottom_w, lift=bottom_lift),
            dict(name=foot, around=bottom, nx=64, ny=56),
        ],
    }


# The rear bay of the CBE1V1K-shaped towers: one continuous panel with the ports seated in it
# (geometry.tower_rear). Boxes are each RJ45 frame's outer bounds plus 0.5 mm; rounds are the power
# jack's raised ring (0.6 mm proud, the "raised cylinder" tactile cue) and the reset button's ring.
TOWER_REAR = dict(
    fn="tower_rear",
    ports=[(-0.0251, -0.0069, 0.0350, 0.0526), (-0.0251, -0.0069, 0.0568, 0.0744),
           (-0.0251, -0.0069, 0.0767, 0.0942), (0.0069, 0.0251, 0.0568, 0.0744)],
    rounds=[(0.0160, 0.04195, 0.0052, 0.0006), (0.0160, 0.0874, 0.0047, 0.0)],
    extra=[dict(objs=["keyed recessed jack"], mats=["blue"], lift=0.00015),      # LAN colour bars
           dict(objs=["Internet 10G"], mats=["yellow"], lift=0.00015),           # Internet colour bars
           dict(objs=["red tactile"], lift=0.00015),                             # power stripe
           dict(mats=["Slate gray"], lift=0.0005)],                              # tactile ridges
    marks=dict(numbers=("3", "2", "1")),
)
# the extender keeps its blue label plate (the panel runs behind it) and has no yellow Internet jack:
# its 10G port is Ethernet 1 (one ridge), and the 1G / 2.5G ports are 4, 3 and 2 (EBE1V1K guide p6)
EXTENDER_REAR = dict(TOWER_REAR, plate=None, keep_plate=True,
                     marks=dict(numbers=("4", "3", "2"), left_number="1", ten_g_ridges=1), plate_bottom=0.1010,
                     extra=[dict(objs=["keyed recessed jack"], mats=["blue"], lift=0.00015),
                            dict(objs=["red tactile"], lift=0.00015),
                            dict(mats=["Slate gray"], lift=0.0005)])



def _word(text, x0, x1, z0, z1, cap=None, y0=0.035, y1=0.047):
    """A geometry.relegend() row: the printed word in the box x0..x1, z0..z1 (mm), set again as text."""
    return (text, (x0 / 1000, y0, z0 / 1000), (x1 / 1000, y1, z1 / 1000), cap and cap / 1000)


# The WiFi 5's rear legends, in the Segoe stand-in every other print uses, all on one 2 mm cap
# height (the size the model's own print had; RESET alone was set smaller, which read as an accident)
WIFI5_LEGENDS = dict(rows=[
    _word("RESET", -4.2, 4.1, 156.4, 158.7, cap=2.0), _word("WPS", -2.9, 3.0, 145.4, 147.7, cap=2.0),
    _word("ETHERNET", -6.2, 6.1, 130.4, 132.6, cap=2.0), _word("1", 10.8, 12.3, 120.0, 122.0, cap=2.0),
    _word("2", 10.8, 12.3, 106.0, 108.0, cap=2.0), _word("3", 10.8, 12.3, 92.0, 94.0, cap=2.0),
    _word("4", 10.8, 12.3, 78.0, 80.0, cap=2.0),
    _word("INTERNET", -5.4, 5.3, 66.0, 68.0, cap=2.0), _word("USB", -2.2, 2.2, 46.8, 48.8, cap=2.0)])
# The extender's: one size for every word (its "Ethernet 10G" was set a fifth smaller, in another face),
# in the face of the port numbers bay_marks sets beside them
EXTENDER_LEGENDS = dict(rows=[
    _word("Reset", 13.5, 18.3, 96.0, 97.8, cap=1.23), _word("Ethernet 1G", -20.9, -11.1, 96.0, 97.8, cap=1.23),
    _word("Ethernet 10G", 11.7, 20.3, 74.6, 76.2, cap=1.23), _word("Ethernet 2.5G", -21.3, -10.7, 53.4, 55.1, cap=1.23),
    _word("Power", 13.2, 18.6, 49.1, 50.9, cap=1.23)])

# The CBE1V1K / SBE1V1K rear bay: the same five words as the extender's, set in the same face and size
# so the router and its extender match side by side (boxes measured off the model's own print)
# (each box is the print's extent plus 0.4 mm: faces_in() takes only faces wholly inside it)
ROUTER_LEGENDS = dict(rows=[
    _word("Reset", 13.4, 18.4, 95.9, 97.9, cap=1.23), _word("Ethernet 1G", -21.1, -11.0, 95.9, 97.9, cap=1.23),
    _word("Internet 10G", 10.7, 21.3, 75.0, 77.1, cap=1.23), _word("Ethernet 2.5G", -21.5, -10.5, 53.3, 55.3, cap=1.23),
    _word("Power", 13.1, 18.8, 49.0, 51.0, cap=1.23)])

# remove: islands to delete, as islands_in() arguments. labels: decal() placements; a label with
# around=<sticker> is a print laid round that sticker (its "hole" in labels.json lines them up).
SPEC = {
    # the CBE1V1K foot's recess rim pokes through its bottom sticker at the usual 0.35 mm lift
    "router": dict(tower("LAN number 1", "router-cred", "router-bottom", "router-foot", bottom_w=0.058,
                         bottom_lift=0.0007),
                   geometry=TOWER_REAR, legends=ROUTER_LEGENDS),
    "wifi7": dict(tower("LAN number 1", "wifi7-cred", "wifi7-bottom", "wifi7-foot", bottom_w=0.060),
                  geometry=TOWER_REAR, legends=ROUTER_LEGENDS),
    "extender": dict(tower("EBE1V1K", "extender-plate", "extender-bottom", "extender-foot", bottom_w=0.046),
                     geometry=EXTENDER_REAR, legends=EXTENDER_LEGENDS),   # the plate print is re-placed below, on the lengthened plate
    "wifi6e": {
        "remove": [
            # the black placeholder sticker on the blue underside plate, and its text
            dict(lo=(-0.0245, -0.013, 0.0015), hi=(0.0245, 0.013, 0.0021), objs=["Ethernet"]),
            dict(lo=(-0.0245, -0.013, 0.0015), hi=(0.0245, 0.013, 0.0021), objs=["deep black cavity"]),
        ],
        "labels": [
            # top of the rear bay, above Reset and the port column
            dict(name="wifi6e-cred", center=(0, 0.045, 0.1175), normal=BACK, up=UP, w=0.046, rough=0.75, spec=0.15),
            dict(name="wifi6e-bottom", center=(0, 0.002, 0), normal=DOWN, up=TOWARD_BACK, w=0.054, lift=0.00035),
            dict(name="wifi6e-foot", around="wifi6e-bottom", nx=64, ny=48),
        ],
    },
    "wifi6": {
        "remove": [
            dict(lo=(-0.0245, -0.013, 0.0015), hi=(0.0245, 0.013, 0.0021), objs=["1.001"]),
            dict(lo=(-0.0245, -0.013, 0.0015), hi=(0.0245, 0.013, 0.0021), objs=["deep black cavity"]),
        ],
        "labels": [
            # the long dome-topped panel on the left side, flat edge toward the back, read top to bottom
            # its content end stops 2 mm above the body's parting line at z 81 mm, as the guide has it
            dict(name="wifi6-back", center=(-0.07, 0.006, 0.134), normal=(-1, 0, 0), up=(0, -1, 0), w=0.102,
                 reach=0.05, tol=0.02, nx=60, ny=24, rough=0.7),
            dict(name="wifi6-foot", center=(0, 0, 0), normal=DOWN, up=TOWARD_BACK, w=0.084, nx=60, ny=40),
        ],
    },
    "wifi6e-wall": {
        "remove": [
            # the half-hidden white placeholder on the wall side, and its dark text
            dict(lo=(-0.042, 0.026, 0.056), hi=(0.042, 0.032, 0.095), objs=["Illustrative setup code tile"]),
            dict(lo=(-0.042, 0.026, 0.056), hi=(0.042, 0.032, 0.095), objs=["Ethernet"]),
        ],
        "labels": [
            # the stacked pair between the raised blank panel and the port bay: credentials on top,
            # the serial label under it, left edges lined up (seen from the wall side, left is +X)
            dict(name="wifi6e-wall-cred", center=(-0.018, 0.03, 0.1035), normal=BACK, up=UP, w=0.066, rough=0.6),
            dict(name="wifi6e-wall-serial", center=(-0.0005, 0.03, 0.0725), normal=BACK, up=UP, w=0.031, rough=0.6),
        ],
    },
    "wall-modem": {
        "remove": [
            # the white placeholder on the wall side: slabs, fake text, mesh QR modules
            dict(lo=(-0.0392, 0.0279, 0.0715), hi=(0.0392, 0.0300, 0.1060)),
            # the "D3.1 MDU Modem" text moulded on the top edge beside Reset
            dict(lo=(-0.022, 0.0, 0.1808), hi=(0.045, 0.03, 0.186), objs=["Coax.001"]),
        ],
        "labels": [
            # wall side: the white label left of centre, below the model number, with the grey
            # regulatory print round it (FCC block above, property notice, UL and WEEE below)
            dict(name="wall-modem-label", center=(0.0155, 0.03, 0.088), normal=BACK, up=UP, w=0.0783, rough=0.6),
            dict(name="wall-modem-print", around="wall-modem-label", nx=72, ny=64),
            # top edge: the barcode strip beside Reset, read with the wall side up
            dict(name="wall-modem-side", center=(0.0013, 0.0135, 0.1805), normal=UP, up=TOWARD_BACK, w=0.042,
                 nx=40, ny=12, lift=0.0002),
        ],
    },
    # desktop modems: no label photo exists for these, so they follow the EA2251SCS drawing (white
    # label with the regulatory text printed on the case round it) on their undersides
    "modem": {
        # solid side shells and a core filling the space between them (geometry.modem_body)
        "geometry": dict(fn="modem_body"),
        "remove": [
            # the rear port legends (Voice, 2, 1, Cable, Ethernet, Power, Battery): 0.02 mm slabs of 3D
            # text whose two faces z-fight; they come back as the flat "modem-rear" print
            dict(lo=(-0.013, 0.077, 0.02), hi=(0.013, 0.0805, 0.186), objs=["Front legend"], mats=["Legends"]),
        ],
        "labels": [
            # tol 0.3 mm: the jack recesses and bezels count as misses, so the print stays flat
            dict(name="modem-rear", center=(0, 0.079, 0.103), normal=BACK, up=UP, w=0.026, nx=20, ny=160,
                 lift=0.00012, tol=0.0003, rough=0.6),
            # the flat grey lid between the foot rails; the label runs along the length
            dict(name="modem-label", center=(0, 0, 0.0075), normal=DOWN, up=(1, 0, 0), w=0.0558, lift=0.0003),
            dict(name="modem-print", around="modem-label", nx=96, ny=32, tol=0.003),
        ],
    },
    "hitron": {
        "remove": [
            # the blank white slab on the back between the voice jacks and the cable connector
            dict(lo=(-0.017, 0.085, 0.112), hi=(0.017, 0.095, 0.142), objs=["1.001"]),
            dict(lo=(-0.017, 0.085, 0.112), hi=(0.017, 0.095, 0.142), objs=["Battery • cavity"]),
        ],
        "labels": [
            dict(name="hitron-back", center=(0, 0.0897, 0.127), normal=BACK, up=UP, w=0.030, rough=0.6),
            # under the pedestal, between the four feet
            dict(name="hitron-label", center=(0, 0, 0.001), normal=DOWN, up=(1, 0, 0), w=0.0589, lift=0.0003),
            dict(name="hitron-print", around="hitron-label", nx=96, ny=32, tol=0.003),
        ],
    },
    "fiber": {
        "labels": [
            # the gloss base plate between the two foot rails; the print is centred on the plate
            dict(name="fiber-label", center=(0.0095, -0.0043, 0.0047), normal=DOWN, up=TOWARD_BACK, w=0.0589, lift=0.0003),
            dict(name="fiber-print", around="fiber-label", nx=72, ny=64, tol=0.003),
        ],
    },
    "pod": {
        "remove": [
            # the placeholder lettering moulded on the plug face (Spectrum / MAPV1S / AC 100-240 V)
            dict(lo=(-0.022, 0.0225, 0.019), hi=(0.022, 0.0255, 0.067), objs=["AC 100"], max_size=0.02),
        ],
        # the photo has the blades in the upper half of the disc, crossing the top of the QR row
        "shift": [dict(obj="US AC plug blade", by=(0, 0, 0.0095))],
        "labels": [
            dict(name="pod-face", center=(0, 0.023, 0.04285), normal=BACK, up=UP, w=0.047, nx=48, ny=48,
                 lift=0.0002, rough=0.8, tol=0.0015),
        ],
    },
    "wifi5": {
        "legends": WIFI5_LEGENDS,
        "remove": [
            # the two blank white boxes above RESET
            dict(lo=(-0.035, 0.035, 0.1595), hi=(0.02, 0.05, 0.1725), objs=["Warm white"]),
        ],
        "labels": [
            # black credentials label between RESET and the vents; barcode label to its left, running lower
            dict(name="wifi5-cred", center=(-0.0055, 0.05, 0.16595), normal=BACK, up=UP, w=0.020, rough=0.75),
            dict(name="wifi5-barcodes", center=(0.0115, 0.05, 0.1597), normal=BACK, up=UP, w=0.009),
        ],
    },
}


# the extender's plate runs from z 101 mm (geometry.drop_plate) to 155 mm: its print is 50 x 50 mm, centred
for _L in SPEC["extender"]["labels"]:
    if _L["name"] == "extender-plate":
        _L.update(center=(0, 0.045, 0.1285), w=0.050)


def glb_names(path):
    """Names in a GLB's JSON chunk: {"nodes": [...], "meshes": [...], "materials": [...], "images": [...]}."""
    import struct
    with open(path, "rb") as f:
        data = f.read()
    n = struct.unpack_from("<I", data, 12)[0]
    js = json.loads(data[20:20 + n])
    return {k: [x.get("name", "") for x in js.get(k, [])] for k in ("nodes", "meshes", "materials", "images")}


def import_model(dev):
    """Import models/<dev>.glb into a fresh collection under its exact names: any older scene data
    holding one of those names is renamed "<name>~old" first, so Blender adds no .001 suffixes."""
    name = "lab_" + dev
    old = bpy.data.collections.get(name)
    if old:
        for o in list(old.all_objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(old)
    path = os.path.join(MODELS, dev + ".glb")
    names = glb_names(path)
    if any(n.startswith("Label • ") for n in names["nodes"]):
        # the labelled model is the output: set MODELS to a folder of the unlabelled originals
        raise RuntimeError(path + " already carries labels; point apply_labels.MODELS at the unlabelled models")
    for pool, key in ((bpy.data.objects, "nodes"), (bpy.data.meshes, "meshes"),
                      (bpy.data.materials, "materials"), (bpy.data.images, "images")):
        for n in names[key]:
            hold = pool.get(n)
            if hold is not None:
                hold.name = n + "~old"
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    for lc in bpy.context.view_layer.layer_collection.children:
        lc.exclude = lc.name != name
    bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children[name]
    bpy.ops.import_scene.gltf(filepath=path)
    return col


def run(dev, reimport=True):
    D = _decal()
    col = import_model(dev) if reimport else bpy.data.collections["lab_" + dev]
    D.clear_labels(col)
    spec = SPEC[dev]
    removed = []
    for r in spec.get("remove", []):
        removed.append(len(D.islands_in(col, delete=True, **r)))
    from mathutils import Matrix
    for s in spec.get("shift", []):
        # move a part to where the reference has it (the print is laid out against it)
        for o in col.all_objects:
            if o.type == "MESH" and s["obj"] in o.name:
                o.matrix_world = Matrix.Translation(s["by"]) @ o.matrix_world
    geo = None
    if spec.get("geometry"):
        g = dict(spec["geometry"])
        geo = getattr(_module("geometry"), g.pop("fn"))(col, **g)
    if spec.get("legends"):
        # printed legends set again as flat text (after the rear is laid out)
        geo = dict(geo or {}, legends=_module("geometry").relegend(col, **spec["legends"]))
    man = manifest()
    placed, where = [], {}
    from mathutils import Vector
    for L in spec["labels"]:
        m = man[L["name"]]
        if "around" in L:
            # scale the print so its hole matches the sticker, and centre the hole on it
            base = where[L["around"]]
            hx, hy, hw, hh = m["hole"]
            k = base["w"] / hw
            N, U = Vector(base["normal"]).normalized(), Vector(base["up"])
            U = (U - N * U.dot(N)).normalized()
            Rt = U.cross(N)
            c = Vector(base["center"]) - Rt * ((hx + hw / 2) - m["w"] / 2) * k + U * ((hy + hh / 2) - m["h"] / 2) * k
            L = dict(base, **{kk: v for kk, v in L.items() if kk != "around"}, w=m["w"] * k, center=tuple(c))
            L.pop("lift", None); L.pop("rough", None)
        where[L["name"]] = L
        w = L["w"]
        h = w * m["h"] / m["w"]
        # every shape but a square-cornered rect is cut out by the PNG's alpha (rounded corners included)
        cut = m["shape"] != "rect" or m.get("radius", 0) > 0
        out = D.decal(col, L["name"], os.path.join(PNG, L["name"] + ".png"), L["center"], L["normal"], L["up"],
                      w, h, radius=0.0, nx=L.get("nx", 40), ny=L.get("ny", 28), lift=L.get("lift", 0.00025),
                      reach=L.get("reach", 0.03), rough=L.get("rough", 0.55), alpha=cut,
                      tol=L.get("tol", 0.004), spec=L.get("spec", 0.5))
        placed.append(out)
    return {"removed": removed, "geometry": geo, "placed": placed}


def export(dev, path=None):
    """Write lab_<dev> to models/<dev>.glb (or path). Checks every object kept its GLB name."""
    col = bpy.data.collections["lab_" + dev]
    path = path or os.path.join(MODELS, dev + ".glb")
    want = set(glb_names(os.path.join(MODELS, dev + ".glb"))["nodes"])
    objs = [o for o in col.all_objects if o.type == "MESH"]
    names = glb_names(os.path.join(MODELS, dev + ".glb"))
    mats = {s.material.name for o in objs for s in o.material_slots if s.material}
    # copies from EXT_mesh_gpu_instancing come in as extra objects named after their shared mesh;
    # they are fine as long as that mesh is one of the GLB's (gltf-transform re-instances them)
    # objects the geometry step added (geometry.ADDED) are new on the first export
    stray = [o.name for o in objs if o.name not in want and not o.name.startswith(_decal().PREFIX)
             and o.data.name not in names["meshes"] and not o.get("added_by_labels")]
    stray += [n for n in mats if n not in names["materials"] and not n.startswith(_decal().PREFIX)]
    if stray:
        return {"error": "renamed objects", "stray": stray}
    for lc in bpy.context.view_layer.layer_collection.children:
        lc.exclude = lc.name != col.name
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_cameras=False, export_lights=False, export_apply=True,
                              export_image_format="AUTO")
    return {"path": path, "objects": len(objs), "labels": sorted(o.name for o in objs if o.name.startswith(_decal().PREFIX))}


m = sys.modules.get("apply_labels") or types.ModuleType("apply_labels")
sys.modules["apply_labels"] = m
m.SPEC, m.run, m.export, m.manifest, m.import_model, m.glb_names = SPEC, run, export, manifest, import_model, glb_names
m.module = _module
