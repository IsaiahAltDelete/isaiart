# Writes equipment/<item id>/index.html for every device in equipment/index.html, so each device has its own
# link (isaiart.com/equipment/xumo-round/). Each page carries that device's title and description for link
# previews, then loads the main equipment page in place (same address) with that device opened.
#
#   python equipment/tools/make_item_pages.py
#
# Run it again after adding, renaming or removing a device. Folders it made for devices that are gone are removed
# (only folders holding its marker, never anything else).

import html, json, pathlib, re, shutil

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://isaiart.com/equipment/"
MARK = "<!-- item page: made by tools/make_item_pages.py -->"

src = (ROOT / "index.html").read_text(encoding="utf-8")
# each device's id and name, and its lit description a few lines further down (comments may sit between)
devices = re.findall(r'id: "([a-z0-9-]+)", name: "([^"]+)".*\n(?:.*\n){0,4}?\s*lit: "((?:[^"\\]|\\.)*)"', src)
assert len(devices) == src.count('    id: "'), "a device's id, name or lit was not found in index.html"

PAGE = """<!doctype html>
{mark}
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{name} · Equipment</title>
<meta name="description" content="{desc}">
<meta property="og:title" content="{name}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url}">
<link rel="canonical" href="{url}">
<link rel="icon" href="../../assets/icon.svg" type="image/svg+xml">
<script>
/* load the equipment page here, keeping this address; it opens {id} from the address */
fetch("../").then(function (r) {{ if (!r.ok) throw r; return r.text(); }}).then(function (h) {{
  h = h.replace(/<head>/i, '<head><base href="' + new URL("../", location.href).href + '">');
  document.open(); document.write(h); document.close();
}}).catch(function () {{ location.replace("../?item={id}"); }});
</script>
<noscript><meta http-equiv="refresh" content="0; url=../?item={id}"></noscript>
</head>
<body></body>
</html>
"""

ids = set()
for id_, name, lit in devices:
    ids.add(id_)
    desc = json.loads('"' + lit + '"')
    d = ROOT / id_
    d.mkdir(exist_ok=True)
    (d / "index.html").write_text(PAGE.format(mark=MARK, id=id_, name=html.escape(name), desc=html.escape(desc),
                                              url=SITE + id_ + "/"), encoding="utf-8", newline="\n")
for d in ROOT.iterdir():
    f = d / "index.html"
    if d.is_dir() and d.name not in ids and f.exists() and MARK in f.read_text(encoding="utf-8"):
        shutil.rmtree(d); print("removed", d.name)
print(len(ids), "item pages")
