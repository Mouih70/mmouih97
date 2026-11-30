#!/usr/bin/env python3
"""Build the map and icon assets used by reel2.py (run once; outputs are committed).

Usage:
  python3 agent/render/build_assets.py MAP_GEOJSON FLUENT_ICONS_JSON FLAG_ICONS_JSON

Inputs (download them first, they are not stored in the repo):
  MAP_GEOJSON        Natural Earth 10m countries, Morocco point of view (public domain):
                     https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_countries_mar.geojson
                     (Morocco is drawn whole, with its Sahara, as Moroccan maps show it.)
  FLUENT_ICONS_JSON  icons.json of the npm package @iconify-json/fluent-emoji-flat (MIT, Microsoft)
  FLAG_ICONS_JSON    icons.json of the npm package @iconify-json/circle-flags (MIT, HatScripts)

Outputs in agent/render/assets/: map.json, icons.json.
Needs shapely (pip install --break-system-packages shapely).
"""
import json
import math
import pathlib
import sys

from shapely.geometry import MultiPolygon, Polygon, box, shape

ASSETS = pathlib.Path(__file__).resolve().parent / "assets"
K = 10.0  # map units per degree of longitude

# Neutral icons for the page's topics (sport, culture, tech, weather, official info).
ICONS = """soccer-ball trophy 1st-place-medal sports-medal stadium goal-net calendar spiral-calendar alarm-clock
stopwatch megaphone loudspeaker newspaper television clapper-board film-frames movie-camera microphone
studio-microphone musical-notes headphone star glowing-star fire rocket light-bulb mobile-phone laptop robot
satellite globe-showing-europe-africa world-map round-pushpin airplane high-speed-train bus school
graduation-cap books memo check-mark-button warning cloud-with-rain sun snowflake thermometer
umbrella-with-rain-drops sun-behind-cloud cloud-with-lightning-and-rain fog wind-face rainbow party-popper
confetti-ball clapping-hands thumbs-up magnifying-glass-tilted-left hourglass-not-done chart-increasing
bar-chart busts-in-silhouette ticket admission-tickets classical-building camera artist-palette performing-arts
sparkles handshake raising-hands flexed-biceps crown shopping-bags person-running basketball tennis
racing-car chequered-flag triangular-flag compass house office-building construction building-construction
cityscape camel palm-tree desert beach-with-umbrella mountain snow-capped-mountain water-wave droplet
high-voltage battery electric-plug gear link key envelope package bell speech-balloon eyes
red-question-mark exclamation-question-mark check-mark cross-mark hundred-points new-button play-button
radio video-game joystick fork-and-knife teacup-without-handle hot-beverage tangerine olive bread
pot-of-food birthday-cake balloon fireworks sparkler crescent-moon full-moon""".split()

FLAGS = """ma es pt fr it de gb us ca mx br ar cl co uy py pe ec bo ve cr jp kr cn au nl be ch se no dk pl
hr rs tr gr ru ua sa qa ae kw bh om jo lb eg tn dz ly mr sn ml ci gh ng cm za ke tz ug et cd ga gn
bf ne td sd ao mz zm zw cv gm fj nz ir iq sy ps pa jm ht dm tt""".split()


def merc_y(lat):
    lat = max(-85.0, min(85.0, lat))
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def ring_path(coords):
    pts = [(round(x * K, 1), round(-merc_y(y) * K, 1)) for x, y in coords]
    out, last = [], None
    for p in pts:
        if p != last:
            out.append(p)
            last = p
    if len(out) < 3:
        return ""
    return "M" + "L".join(f"{x:g},{y:g}" for x, y in out) + "Z"


def geom_path(g):
    polys = g.geoms if isinstance(g, MultiPolygon) else [g]
    parts = []
    for p in polys:
        if not isinstance(p, Polygon) or p.is_empty:
            continue
        parts.append(ring_path(p.exterior.coords))
        for hole in p.interiors:
            parts.append(ring_path(hole.coords))
    return "".join(parts)


def build_map(src):
    data = json.loads(pathlib.Path(src).read_text("utf-8"))
    near = box(-30, 5, 45, 60)  # Europe, North and West Africa, Middle East
    countries = []
    for f in data["features"]:
        p = f["properties"]
        code = p.get("ADM0_A3")
        if code == "ATA":
            continue
        g = shape(f["geometry"])
        if code == "MAR":
            tol, min_area = 0.006, 0.0005
        elif g.intersects(near):
            tol, min_area = 0.03, 0.01
        else:
            tol, min_area = 0.12, 0.3
        polys = g.geoms if isinstance(g, MultiPolygon) else [g]
        polys = [q for q in polys if q.area >= min_area] or [max(polys, key=lambda q: q.area)]
        g = MultiPolygon(polys).simplify(tol, preserve_topology=True)
        d = geom_path(g)
        if not d:
            continue
        minx, miny, maxx, maxy = g.bounds
        countries.append({"id": code, "ar": p.get("NAME_AR") or p.get("NAME"), "en": p.get("NAME"),
                          "bbox": [round(minx, 2), round(miny, 2), round(maxx, 2), round(maxy, 2)], "d": d})
    countries.sort(key=lambda c: c["id"] == "MAR")  # Morocco drawn last, on top
    out = {"k": K, "projection": "mercator: x = lon*k, y = -mercY(lat)*k",
           "source": "Natural Earth 10m admin 0 countries, Morocco point of view (public domain)",
           "countries": countries}
    (ASSETS / "map.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), "utf-8")
    return len(countries)


def build_icons(fluent_src, flags_src):
    icons = {}
    for src, names, prefix in ((fluent_src, ICONS, ""), (flags_src, FLAGS, "flag-")):
        d = json.loads(pathlib.Path(src).read_text("utf-8"))
        w, h = d.get("width", 16), d.get("height", 16)
        for n in names:
            ic = d["icons"].get(n)
            if ic is None:
                print("missing icon:", n, file=sys.stderr)
                continue
            icons[prefix + n] = {"w": ic.get("width", w), "h": ic.get("height", h), "body": ic["body"]}
    meta = {"licenses": {"fluent-emoji-flat": "MIT, Microsoft Corporation (github.com/microsoft/fluentui-emoji)",
                         "circle-flags": "MIT, HatScripts (github.com/HatScripts/circle-flags)"},
            "icons": icons}
    (ASSETS / "icons.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), "utf-8")
    return len(icons)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    ASSETS.mkdir(exist_ok=True)
    print("countries:", build_map(sys.argv[1]))
    print("icons:", build_icons(sys.argv[2], sys.argv[3]))
