#!/usr/bin/env python3
"""Animated, voiced reel (1080x1920 MP4, 30 fps): map of Morocco, icons, karaoke subtitles.

Usage:  python3 agent/render/reel2.py FOLDER/spec.json FOLDER [--preview]

Style of a Moroccan news explainer: dark animated map (Morocco drawn whole, as on Moroccan
maps) with camera moves, pins and arcs; icons that pop in; a headline card per scene;
word-by-word subtitles synced to the voice; original beat and effects ducked under the voice;
a follow card at the end. Everything is the page's own: map from Natural Earth (public
domain), icons Fluent Emoji Flat and Circle Flags (MIT), Cairo font (OFL), synthesized audio.

The voice comes from FOLDER/voice.mp3 + voice_timing.json (agent/render/voice.py send/wait).
Without them the script stops, unless --preview: then the timing is estimated and the reel
has music only (for checking the visuals, never for publishing).

Spec (spec.json):
{
  "version": 2, "tag": "ترند اليوم", "voice": "jamal" | "mouna", "seed": 20261130,
  "scenes": [
    {"say": "narration in darija, numbers in words",
     "title": "short headline, *orange words*",
     "stat": {"value": "32", "label": "..."},          (optional big number)
     "icons": ["soccer-ball", "flag-ma"],              (0-4, names in assets/icons.json)
     "image": "what the scene shows (English prompt)",  (optional) AI illustration behind the scene,
                                                       made by voice.py send/wait as FOLDER/scene-0N.jpg;
                                                       missing file -> the map is shown
     "map": {"view": "morocco"}                         whole Morocco (default)
          | {"view": "place", "place": "rabat"}        zoom on a place, with a pin
            (a place is an id of PLACES below or {"name": "...", "lat": .., "lon": ..})
          | {"view": "route", "from": "rabat", "to": "doha"}   arc between two places
          | {"view": "world"}                          Europe, Africa, Middle East
            + optional "pins": ["casablanca", ...]}
  ],
  "outro": {"title": "تابعنا", "points": ["ترند جديد كل نهار", "معلومة مأكدة"], "seconds": 3.5}
}
Line-art style ("style": "lineart", optional "accent": "orange" | "yellow" | "pink" | "teal"): no map;
white line drawings drawn on screen (agent/render/lineart.py) on a ground line, the title above them,
words in *stars* in the accent colour. Per scene: "pill" (small tag above the title) and
  "art": ["person-think", {"prop": "gas-pump", "x": 760, "y": 1210, "s": 1.0, "at": 0.4,
                           "anim": "draw" | "pop" | "fall" | "slide", "loop": "bob" | "pulse" | "spin" |
                           "swing" | "shake", "flip": false, "accent": "pink"}]
(1 to 5 props; x/y default to a row on the ground line at y=1230, s to 1.2).
Looks of the line-art style (Mohammed, 13/12/2026: the reels all looked the same and became boring):
  "look": "night" (dark, clean white lines, the first look) | "paper" (paper texture, pencil lines that
  "boil" like hand-drawn animation, yellow marker under *words*) | "chalk" (green board, chalk lines).
With a "look", "camera" is "pan" by default: each scene has its own place on one long ground line and the
camera travels from scene to scene (whip pan on the whoosh, slow push-in or pull-out during the scene,
faint background moving slower: parallax), titles come in word by word; "camera": "still" keeps the old
fades. Per scene: "zoom" (0.8 to 1.4, default 1; 1.25 = close-up) and "focus": [x, y] (the point the
camera looks at, default [540, 1000]). Per art item: "move" (pixels to travel during the scene, negative
= to the left; person-walk and person-run then also move their legs). Keep the art between y=420 and
y=1440 (outside, the paper and chalk lines are cut).
Real-life cues without photos or logos (Mohammed, 13/12/2026: show the famous thing the reel talks about):
  {"icon": "trophy", "x": 780, "s": 1.2}        a licensed colour icon of assets/icons.json on the ground (or "y")
  {"search": "كاس العالم", "y": 745, "w": 740, "results": 3}   a search bar without any brand: the words are
                                                typed letter by letter, then 0 to 4 result lines come in
  "label": "حكيمي", "flag": "ma", "num": "2", "kit": "red"   on any art item: a name tag above it with the
                                                country's circle flag, and for "player", "player-cheer",
                                                "player-run" the shirt colour and number (verified facts only)
Satellite map card (Mohammed, 24/12/2026: keep the line-art, mixed with a satellite map on the scenes where the
place matters): per line-art scene, "card": {"view": "place", "place": "rabat", "width_deg": 8}
  | {"view": "route", "from": "madrid", "to": "barcelona"} | {"view": "morocco"}
  | {"view": "area", "center": [lat, lon], "width_deg": 15}
  + optional "pins" (places, or {"name", "lat", "lon", "flag"}), "chips" (0-3 {"t": "24 letters at most",
  "icon": "..."}, at 0.9 s then every 1.2 s, or "at"), "rot" (degrees, -4 to 4). A card like a photo taped on
  the page covers the drawing band (y 640-1250) for the whole scene: NASA Blue Marble with Natural Earth relief
  (public domain, assets/basemap.jpg, 30°W-16°E, 10°N-58°N), Morocco whole in green. Not with "stat".
English reels (Mohammed, 28/12/2026: a mix with the latest news in English, for viewers abroad): "lang": "en"
  lays the page out left to right (titles word by word from the left, subtitles, labels, chips, outro, progress
  bar) and gives English defaults to "tag" and "outro"; "lang": "ar" (default) is unchanged. No "search" in an
  English reel (the bar is drawn for right-to-left typing).
Writes FOLDER/reel.mp4 and FOLDER/cover.jpg (frame used as cover, see "cover_ms").
"crf" (optional, 18 to 30, default 20): H.264 quality; from 17/12/2026 the reels use 26 (playbook 2.5 and
2.10: up to 10 reels a day, files about half as big in the public repo; Instagram and TikTok re-encode anyway).
"""
import base64
import io
import json
import math
import pathlib
import random
import re
import subprocess
import sys
import tempfile
import wave

from common import REPO_ROOT, THEME, esc, font_css, load_config
import lineart

W, H, FPS = 1080, 1920, 30
LEAD = 0.35            # animation before the voice starts (s)
HOOK_PRE = 3.0         # scene 1 (the hook) is already whole on the first frame: title, drawings, icons, image
                       # (Mohammed, 02/12/2026: no empty screen in the first 3 seconds)
FOCUS = (540, 1000)    # where the camera target lands on screen
ASSETS = pathlib.Path(__file__).resolve().parent / "assets"
CFG = load_config()
T = THEME

PLACES = {
    # Morocco
    "rabat": ("الرباط", 34.0209, -6.8416), "casablanca": ("الدار البيضاء", 33.5731, -7.5898),
    "marrakech": ("مراكش", 31.6295, -7.9811), "fes": ("فاس", 34.0181, -5.0078),
    "tanger": ("طنجة", 35.7595, -5.8340), "agadir": ("أكادير", 30.4278, -9.5981),
    "oujda": ("وجدة", 34.6814, -1.9086), "laayoune": ("العيون", 27.1253, -13.1625),
    "dakhla": ("الداخلة", 23.6848, -15.9580), "essaouira": ("الصويرة", 31.5085, -9.7595),
    "tetouan": ("تطوان", 35.5889, -5.3626), "meknes": ("مكناس", 33.8935, -5.5473),
    "kenitra": ("القنيطرة", 34.2610, -6.5802), "nador": ("الناظور", 35.1681, -2.9335),
    "eljadida": ("الجديدة", 33.2316, -8.5007), "temara": ("تمارة", 33.9287, -6.9063),
    "berkane": ("بركان", 34.9200, -2.3200), "safi": ("آسفي", 32.2994, -9.2372),
    "benimellal": ("بني ملال", 32.3373, -6.3498), "ouarzazate": ("ورزازات", 30.9189, -6.8934),
    "errachidia": ("الرشيدية", 31.9314, -4.4246), "alhoceima": ("الحسيمة", 35.2517, -3.9372),
    "ifrane": ("إفران", 33.5228, -5.1106), "chefchaouen": ("شفشاون", 35.1688, -5.2636),
    "mohammedia": ("المحمدية", 33.6861, -7.3829), "benslimane": ("بنسليمان", 33.6122, -7.1211),
    "settat": ("سطات", 33.0010, -7.6166), "khouribga": ("خريبكة", 32.8811, -6.9063),
    "taza": ("تازة", 34.2100, -4.0100), "guelmim": ("كلميم", 28.9870, -10.0574),
    # abroad
    "doha": ("الدوحة", 25.2854, 51.5310), "paris": ("باريس", 48.8566, 2.3522),
    "madrid": ("مدريد", 40.4168, -3.7038), "barcelona": ("برشلونة", 41.3874, 2.1686),
    "lisbon": ("لشبونة", 38.7223, -9.1393), "london": ("لندن", 51.5072, -0.1276),
    "brussels": ("بروكسيل", 50.8503, 4.3517), "amsterdam": ("أمستردام", 52.3676, 4.9041),
    "rome": ("روما", 41.9028, 12.4964), "berlin": ("برلين", 52.5200, 13.4050),
    "istanbul": ("إسطنبول", 41.0082, 28.9784), "cairo": ("القاهرة", 30.0444, 31.2357),
    "tunis": ("تونس", 36.8065, 10.1815), "dakar": ("داكار", 14.7167, -17.4677),
    "abidjan": ("أبيدجان", 5.3600, -4.0083), "lagos": ("لاغوس", 6.5244, 3.3792),
    "nouakchott": ("نواكشوط", 18.0735, -15.9582), "bamako": ("باماكو", 12.6392, -8.0029),
    "riyadh": ("الرياض", 24.7136, 46.6753), "jeddah": ("جدة", 21.4858, 39.1925),
    "dubai": ("دبي", 25.2048, 55.2708), "newyork": ("نيويورك", 40.7128, -74.0060),
    "montreal": ("مونتريال", 45.5019, -73.5674), "mexico": ("مكسيكو", 19.4326, -99.1332),
    "saopaulo": ("ساو باولو", -23.5505, -46.6333), "santiago": ("سانتياغو", -33.4489, -70.6693),
    "johannesburg": ("جوهانسبورغ", -26.2041, 28.0473), "nairobi": ("نيروبي", -1.2921, 36.8219),
}

MAP = json.loads((ASSETS / "map.json").read_text("utf-8"))
ICONS = json.loads((ASSETS / "icons.json").read_text("utf-8"))["icons"]
ACCENTS = {"orange": THEME["orange"], "yellow": "#F5C518", "pink": "#FF4F7B", "teal": "#2BD4B4"}
LINE = "#EEF0F6"
GROUND_Y = 1230
ROWS = {1: [540], 2: [330, 750], 3: [210, 540, 870], 4: [170, 410, 670, 910], 5: [140, 340, 540, 740, 940]}
K = MAP["k"]
# satellite map card taped over the drawing band of a line-art scene ("card" in a scene; Mohammed, 24/12/2026:
# the line-art stays, with a satellite map card on the scenes where the place matters). The image is NASA Blue
# Marble with Natural Earth relief (public domain), in the same Mercator units as map.json: 30°W-16°E, 10°N-58°N.
BASEMAP = {"file": ASSETS / "basemap.jpg", "x0": -300.0, "y0": -715.7163115138259, "pxu": 6.0, "w": 2760, "h": 3691}
MC = {"x": 70, "y": 640, "w": 940, "h": 610, "b": 12}
MC_IW, MC_IH = MC["w"] - 2 * MC["b"], MC["h"] - 2 * MC["b"]
# looks of the line-art style: line colour, accent colours, background texture, faint far background
LOOKS = {
    "night": {"line": LINE, "accents": ACCENTS, "texture": None, "far": "city", "far_opacity": 0.13},
    "paper": {"line": "#262422", "accents": {"orange": "#E0601A", "yellow": "#C99400", "pink": "#D93E73",
                                              "teal": "#0F8574"}, "texture": "paper", "far": "hills", "far_opacity": 0.2},
    "chalk": {"line": "#F3F1EA", "accents": {"orange": "#FFB36E", "yellow": "#FFE48A", "pink": "#FFA6BF",
                                              "teal": "#97E9D8"}, "texture": "chalk", "far": "doodles", "far_opacity": 0.2},
}
KITS = {"red": "#C8102E", "green": "#00843D", "white": "#F2F2F2", "blue": "#1F4FB4", "sky": "#6CB4EE",
        "yellow": "#F2C200", "black": "#1E1E1E", "orange": "#F07D1A"}
ICON_PX = 190          # size of an icon art item at s=1
# name tags above the drawings: (fill, border, text) per look
TAGS = {"night": ("#FFFFFF", "#FFFFFF", "#14161F"), "paper": ("#FFE15A", "#1F1D1B", "#1F1D1B"),
        "chalk": ("#F3F1EA", "#F3F1EA", "#1B3128")}
# search bar: (box fill, box border, text and magnifier, result title, result line)
SEARCH = {"night": ("#FFFFFF", "#FFFFFF", "#202124", None, "rgba(255,255,255,.35)"),
          "paper": ("#FFFDF7", "#1F1D1B", "#1F1D1B", None, "rgba(31,29,27,.28)"),
          "chalk": ("rgba(243,241,234,.10)", "#F3F1EA", "#F3F1EA", None, "rgba(243,241,234,.38)")}
STEP = 1250            # world distance between two scenes when the camera pans
CAM_Y = 1000           # screen y of the camera focus (line-art)
PARALLAX = 0.35        # the far background moves at this fraction of the camera
TEX_Y0, TEX_Y1 = 420, 1440   # band where the paper / chalk filter draws the art


# ---------------------------------------------------------------- geometry
def merc_y(lat):
    lat = max(-85.0, min(85.0, lat))
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def proj(lat, lon):
    return lon * K, -merc_y(lat) * K


def place(pid):
    """A known place id ("rabat") or a custom one {"name": "...", "lat": 0.0, "lon": 0.0}."""
    if isinstance(pid, dict):
        try:
            name, lat, lon = str(pid["name"]), float(pid["lat"]), float(pid["lon"])
        except (KeyError, TypeError, ValueError):
            sys.exit('A custom place needs "name", "lat" and "lon".')
        pid = name
    elif pid in PLACES:
        name, lat, lon = PLACES[pid]
    else:
        sys.exit(f"Unknown place '{pid}'. Known: {', '.join(sorted(PLACES))}, or use {{name, lat, lon}}")
    x, y = proj(lat, lon)
    return {"id": pid, "name": name, "lat": lat, "lon": lon, "x": x, "y": y}


MAR = next(c for c in MAP["countries"] if c["id"] == "MAR")


def fit(lon0, lat0, lon1, lat1, box_w=W * 0.86, box_h=860, min_w_deg=0.0):
    x0, y0 = proj(lat1, lon0)
    x1, y1 = proj(lat0, lon1)
    bw, bh = max(x1 - x0, min_w_deg * K, 1e-6), max(y1 - y0, 1e-6)
    s = min(box_w / bw, box_h / bh)
    return {"cx": (x0 + x1) / 2, "cy": (y0 + y1) / 2, "s": s}


def camera_for(view: dict):
    kind = view.get("view", "morocco")
    if kind == "morocco":
        lon0, lat0, lon1, lat1 = MAR["bbox"]
        return fit(lon0, lat0, lon1, lat1, box_h=820)
    if kind == "world":
        return fit(-30, 0, 60, 55)
    if kind == "place":
        p = place(view["place"])
        span = float(view.get("width_deg", 5.0))
        return {"cx": p["x"], "cy": p["y"], "s": W / (span * K)}
    if kind == "route":
        a, b = place(view["from"]), place(view["to"])
        lon0, lon1 = sorted([a["lon"], b["lon"]])
        lat0, lat1 = sorted([a["lat"], b["lat"]])
        pad_lon, pad_lat = max(3.0, (lon1 - lon0) * 0.22), max(3.0, (lat1 - lat0) * 0.35)
        return fit(lon0 - pad_lon, lat0 - pad_lat, lon1 + pad_lon, lat1 + pad_lat, box_h=900)
    sys.exit(f"Unknown map view '{kind}'")


def map_card(cd, i, start, end):
    """A satellite map card for a line-art scene: {"view": "place" | "route" | "morocco" | "area", ...,
    "pins": [...], "chips": [{"t": "...", "icon": "..."}], "rot": -1.6}."""
    if not isinstance(cd, dict):
        sys.exit('"card" must be an object, for example {"view": "place", "place": "rabat"}')
    kind = cd.get("view", "morocco")
    pins, arc = [], None
    if kind == "morocco":
        lon0, lat0, lon1, lat1 = MAR["bbox"]
        c = fit(lon0, lat0, lon1, lat1, box_w=MC_IW * 0.9, box_h=MC_IH * 0.9)
    elif kind == "place":
        p = place(cd["place"])
        c = {"cx": p["x"], "cy": p["y"], "s": MC_IW / (float(cd.get("width_deg", 8.0)) * K)}
        pins.append((p, cd["place"]))
    elif kind == "route":
        a, b = place(cd["from"]), place(cd["to"])
        lon0, lon1 = sorted([a["lon"], b["lon"]])
        lat0, lat1 = sorted([a["lat"], b["lat"]])
        pad_lon, pad_lat = max(1.5, (lon1 - lon0) * 0.3), max(1.5, (lat1 - lat0) * 0.5)
        c = fit(lon0 - pad_lon, lat0 - pad_lat, lon1 + pad_lon, lat1 + pad_lat, box_w=MC_IW * 0.86, box_h=MC_IH * 0.8)
        pins += [(a, cd["from"]), (b, cd["to"])]
        mx, my = (a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2 - math.hypot(b["x"] - a["x"], b["y"] - a["y"]) * 0.32
        arc = f"M{a['x']:.2f},{a['y']:.2f} Q{mx:.2f},{my:.2f} {b['x']:.2f},{b['y']:.2f}"
    elif kind == "area":
        try:
            lat, lon = (float(v) for v in cd["center"])
        except (KeyError, TypeError, ValueError):
            sys.exit('"card" with "view": "area" needs "center": [lat, lon]')
        x, y = proj(lat, lon)
        c = {"cx": x, "cy": y, "s": MC_IW / (float(cd.get("width_deg", 15.0)) * K)}
    else:
        sys.exit(f"Unknown card view '{kind}' (place, route, morocco or area)")
    if not 5.0 <= MC_IW / (c["s"] * K) <= 40.0:
        sys.exit('"card": the map shows 5 to 40 degrees of longitude ("width_deg"; a route or a view that fits)')
    for pid in cd.get("pins") or []:
        pins.append((place(pid), pid))
    half_w, half_h = MC_IW / 2 / c["s"] * 1.06, MC_IH / 2 / c["s"] * 1.06
    bx1 = BASEMAP["x0"] + BASEMAP["w"] / BASEMAP["pxu"]
    by1 = BASEMAP["y0"] + BASEMAP["h"] / BASEMAP["pxu"]
    if (c["cx"] - half_w < BASEMAP["x0"] or c["cx"] + half_w > bx1 or c["cy"] - half_h < BASEMAP["y0"]
            or c["cy"] + half_h > by1):
        sys.exit('"card": the satellite map only covers 30°W to 16°E and 10°N to 58°N')
    out_pins, seen = [], set()
    for p, raw in pins:
        if p["id"] in seen:
            continue
        seen.add(p["id"])
        flag = raw.get("flag") if isinstance(raw, dict) else None
        if flag and f"flag-{flag}" not in ICONS:
            sys.exit(f"Unknown flag '{flag}' (flag-{flag} is not in assets/icons.json)")
        out_pins.append({"x": p["x"], "y": p["y"], "name": p["name"], "flag": flag})
    chips = []
    raw_chips = cd.get("chips") or []
    if len(raw_chips) > 3:
        sys.exit('"card": 3 "chips" at most')
    for k, ch in enumerate(raw_chips):
        ch = ch if isinstance(ch, dict) else {"t": ch}
        text, icon = str(ch.get("t", "")).strip(), ch.get("icon")
        if not text or len(text) > 24:
            sys.exit('"chips": a short text, 24 letters at most')
        if icon and icon not in ICONS:
            sys.exit(f"Unknown icon '{icon}' (see agent/render/assets/icons.json)")
        chips.append({"text": text, "icon": icon, "at": round(start + float(ch.get("at", 0.9 + 1.2 * k)), 3)})
    rot = max(-4.0, min(4.0, float(cd.get("rot", -1.6 if i % 2 == 0 else 1.4))))
    return {"id": f"mc{i}", "start": round(start, 3), "end": round(end, 3), "cx": c["cx"], "cy": c["cy"],
            "s": c["s"], "rot": rot, "pins": out_pins, "arc": arc, "chips": chips}


# ---------------------------------------------------------------- timing
PUNCT = re.compile(r"[،,.:;!؟?«»\"()…]+")


def clean(word):
    return PUNCT.sub("", word).strip()


def estimate_timing(scenes):
    """Rough timing for previews without voice (about 2.6 words per second)."""
    t, words, segs = 0.0, [], []
    for sc in scenes:
        start = t
        for w in sc["say"].split():
            d = 0.16 + 0.055 * len(clean(w))
            words.append({"text": w, "start": round(t, 3), "end": round(t + d, 3)})
            t += d + 0.04
        segs.append({"start": round(start, 3), "end": round(t, 3)})
        t += 0.25
    return {"duration": round(t - 0.25 + 0.2, 3), "segments": segs, "words": words}


def load_timing(folder, scenes, preview):
    timing_path, voice_path = folder / "voice_timing.json", folder / "voice.mp3"
    if timing_path.exists() and voice_path.exists():
        info = json.loads(timing_path.read_text("utf-8"))
        vj = folder / "voice.json"
        if vj.exists():
            import hashlib
            if info.get("source_sha") != hashlib.sha256(vj.read_bytes()).hexdigest():
                sys.exit("voice_timing.json does not match voice.json: run voice.py send/wait again.")
            req = json.loads(vj.read_text("utf-8"))
            if [s.strip() for s in req.get("segments", [])] != [sc["say"].strip() for sc in scenes]:
                sys.exit("The voice was made from other texts than spec.json: run voice.py send/wait again.")
        if len(info.get("segments", [])) != len(scenes):
            sys.exit("voice_timing.json has another number of segments than spec.json.")
        return info, voice_path
    if not preview:
        sys.exit("No voice yet: run agent/render/voice.py send + wait first (or --preview for a silent check).")
    return estimate_timing(scenes), None


# ---------------------------------------------------------------- html parts
def icon_svg(name, size):
    ic = ICONS.get(name)
    if ic is None:
        sys.exit(f"Unknown icon '{name}' (see agent/render/assets/icons.json)")
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{size}' height='{size}' "
            f"viewBox='0 0 {ic['w']} {ic['h']}'>{ic['body']}</svg>")


def rich(text):
    """*word* -> orange span (titles)."""
    parts = re.split(r"(\*[^*]+\*)", text or "")
    out = []
    for p in parts:
        if p.startswith("*") and p.endswith("*") and len(p) > 2:
            out.append(f"<span class='hl'>{esc(p[1:-1])}</span>")
        else:
            out.append(esc(p))
    return "".join(out)


ARABIC = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿﭐ-﷿ﹰ-﻿]")


def rich_words(text, ltr=False):
    """Like rich(), one span per word (titles that come in word by word); *words* get the marker.
    Words without Arabic letters that follow each other ("GTA 6") stay in one span, to keep their order
    (right-to-left titles only: in an English title, "ltr", every word is its own span)."""
    out = []
    for p in re.split(r"(\*[^*]+\*)", text or ""):
        if p.startswith("*") and p.endswith("*") and len(p) > 2:
            out.append(f"<span class='tw hl'><span class='hm'>{esc(p[1:-1])}</span></span>")
            continue
        toks = [t for t in re.split(r"(\s+)", p) if t]
        k = 0
        while k < len(toks):
            tok = toks[k]
            if not tok.strip():
                out.append(" ")
                k += 1
                continue
            run = [tok]
            while (not ltr and not ARABIC.search(run[-1]) and k + 2 < len(toks) and not toks[k + 1].strip()
                   and not ARABIC.search(toks[k + 2]) and not ARABIC.search(tok)):
                run += [" ", toks[k + 2]]
                k += 2
            out.append(f"<span class='tw'>{esc(''.join(run))}</span>")
            k += 1
    return "".join(out)


def texture_uri(kind, seed=7):
    """Full-screen background texture (paper or chalk board) as a JPEG data URI, made here (no artwork)."""
    import numpy as np
    from PIL import Image

    rng = np.random.default_rng(seed)

    def smooth(scale, amp):
        small = rng.standard_normal((H // scale + 3, W // scale + 3)).astype("float32")
        big = Image.fromarray(small, "F").resize(((W // scale + 3) * scale, (H // scale + 3) * scale), Image.BICUBIC)
        return np.asarray(big)[scale:scale + H, scale:scale + W] * amp

    yy, xx = np.mgrid[0:H, 0:W].astype("float32")
    r = np.sqrt(((xx - W / 2) / (W * 0.78)) ** 2 + ((yy - H * 0.46) / (H * 0.72)) ** 2)
    fine = rng.standard_normal((H, W)).astype("float32")
    if kind == "paper":
        base = np.array([245, 241, 231], "float32")
        lum = smooth(170, 3.6) + smooth(26, 1.8) + fine * 3.0 - np.clip(r - 0.55, 0, None) * 24
        rgb = base + lum[..., None] * np.array([1.0, 0.98, 0.9], "float32")
    else:
        base = np.array([33, 59, 49], "float32")
        speck = (rng.random((H, W)) > 0.996).astype("float32") * rng.uniform(15, 60, (H, W)).astype("float32")
        lum = (np.clip(smooth(230, 1.0), 0, None) * 10 + np.clip(smooth(70, 1.0), 0, None) * 4 + speck
               + fine * 1.8 - np.clip(r - 0.5, 0, None) * 30)
        rgb = base + lum[..., None] * np.array([0.92, 1.0, 0.95], "float32")
    buf = io.BytesIO()
    Image.fromarray(np.clip(rgb, 0, 255).astype("uint8"), "RGB").save(buf, "JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def tex_filter(kind):
    """SVG filter for hand-drawn lines: wobble (its seed changes 8 times a second: line boil) + grain."""
    disp, grain_f, alpha = {"paper": (3.4, 0.85, "-1.5 1.42"), "chalk": (4.2, 0.62, "-2.5 1.72")}[kind]
    return (f"<filter id='tex' filterUnits='userSpaceOnUse' x='0' y='{TEX_Y0}' width='{W}' height='{TEX_Y1 - TEX_Y0}' "
            "color-interpolation-filters='sRGB'>"
            "<feTurbulence id='boil' type='fractalNoise' baseFrequency='0.022' numOctaves='2' seed='1' result='w'/>"
            f"<feDisplacementMap in='SourceGraphic' in2='w' scale='{disp}' xChannelSelector='R' yChannelSelector='G' "
            "result='d'/>"
            f"<feTurbulence type='fractalNoise' baseFrequency='{grain_f}' numOctaves='1' seed='5' result='g'/>"
            f"<feColorMatrix in='g' type='matrix' values='0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 {alpha}' result='ga'/>"
            "<feComposite in='d' in2='ga' operator='in'/></filter>")


def far_layer(kind, x_left, accent):
    """Faint far background (original doodles) for the parallax, from x=1300 down to x_left."""
    rnd = random.Random(11)
    line, acc = [], []
    x = 1300.0
    if kind == "city":
        while x > x_left:
            w, h = rnd.randint(80, 160), rnd.randint(120, 320)
            line.append(f"M{x:.0f},{GROUND_Y} L{x:.0f},{GROUND_Y - h} L{x - w:.0f},{GROUND_Y - h} L{x - w:.0f},{GROUND_Y}")
            for wy in range(GROUND_Y - h + 34, GROUND_Y - 30, 48):
                for wx in range(int(x - w + 20), int(x - 30), 36):
                    if rnd.random() < 0.3:
                        line.append(f"M{wx},{wy} L{wx + 12},{wy}")
            if rnd.random() < 0.25:
                sx, sy = x - w / 2 + rnd.randint(-60, 60), rnd.randint(640, 760)
                acc.append(f"M{sx - 9:.0f},{sy} L{sx + 9:.0f},{sy} M{sx:.0f},{sy - 9} L{sx:.0f},{sy + 9}")
            x -= w + rnd.randint(14, 70)
    elif kind == "hills":
        pts = []
        while x > x_left - 400:
            pts.append((x, GROUND_Y - rnd.randint(40, 150)))
            x -= rnd.randint(260, 420)
        d = f"M{pts[0][0]:.0f},{GROUND_Y}"
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            d += f" Q{x0:.0f},{y0} {(x0 + x1) / 2:.0f},{(y0 + y1) / 2:.0f}"
        line.append(d)
        x = 1250.0
        while x > x_left:
            cy = rnd.randint(690, 790)
            line.append(f"M{x:.0f},{cy} q0,-36 36,-36 q14,-34 54,-24 q40,-12 50,30 q30,4 22,30 Z")
            if rnd.random() < 0.6:
                bx, by = x - rnd.randint(160, 300), cy - rnd.randint(-20, 50)
                line.append(f"M{bx:.0f},{by} q14,-14 26,0 q12,-14 26,0")
            x -= rnd.randint(520, 760)
    else:  # chalk doodles
        while x > x_left:
            cy = rnd.randint(680, 800)
            kind2 = rnd.random()
            if kind2 < 0.45:
                line.append(f"M{x:.0f},{cy} q0,-32 32,-32 q12,-30 48,-22 q36,-10 44,26 q26,4 20,28 Z")
            elif kind2 < 0.75:
                acc.append(f"M{x - 14:.0f},{cy} L{x + 14:.0f},{cy} M{x:.0f},{cy - 14} L{x:.0f},{cy + 14} "
                           f"M{x - 9:.0f},{cy - 9} L{x + 9:.0f},{cy + 9} M{x + 9:.0f},{cy - 9} L{x - 9:.0f},{cy + 9}")
            else:
                line.append(f"M{x:.0f},{cy} a26,26 0 1,1 -1,0 M{x - 50:.0f},{cy + 26} L{x - 74:.0f},{cy + 26} "
                            f"M{x + 48:.0f},{cy + 26} L{x + 72:.0f},{cy + 26}")
            x -= rnd.randint(380, 620)
    out = "".join(f"<path d='{d}' fill='none' stroke='currentColor' stroke-width='5' stroke-linecap='round' "
                  "stroke-linejoin='round'/>" for d in line)
    out += "".join(f"<path d='{d}' fill='none' stroke='{accent}' stroke-width='5' stroke-linecap='round'/>" for d in acc)
    return out


def search_svg(a, look_name, accent):
    """A search bar drawn for the reel (no brand, no logo): box, magnifier, typed query, result lines."""
    fill, border, ink, _, line = SEARCH[look_name]
    w, h = a["w"], 100
    out = []
    if look_name != "chalk":
        shade = "rgba(31,29,27,.16)" if look_name == "paper" else "rgba(0,0,0,.35)"
        out.append(f"<rect x='{-w / 2 + 9:.0f}' y='{-h / 2 + 9:.0f}' width='{w:.0f}' height='{h}' rx='{h / 2:.0f}' fill='{shade}'/>")
    out.append(f"<rect x='{-w / 2:.0f}' y='{-h / 2:.0f}' width='{w:.0f}' height='{h}' rx='{h / 2:.0f}' fill='{fill}' "
               f"stroke='{border}' stroke-width='5'/>")
    mx = w / 2 - 58
    out.append(f"<circle cx='{mx + 4:.0f}' cy='-7' r='17' fill='none' stroke='{ink}' stroke-width='6'/>"
               f"<path d='M{mx - 8:.0f},5 L{mx - 22:.0f},19' stroke='{ink}' stroke-width='7' stroke-linecap='round'/>")
    out.append(f"<text class='sq' x='{a['qx']:.0f}' y='16' font-family='Cairo' font-weight='800' font-size='46' "
               f"fill='{ink}' direction='rtl' text-anchor='start'></text>"
               f"<rect class='sc' x='0' y='-29' width='5' height='58' rx='2' fill='{accent}'/>")
    for k in range(a["results"]):
        y = h / 2 + 46 + k * 92
        tw, sw = w * (0.6 - 0.09 * k), w * (0.86 - 0.06 * k)
        out.append(f"<g class='sr' opacity='0'><rect x='{w / 2 - 36 - tw:.0f}' y='{y:.0f}' width='{tw:.0f}' height='20' "
                   f"rx='10' fill='{accent}'/><rect x='{w / 2 - 36 - sw:.0f}' y='{y + 36:.0f}' width='{sw:.0f}' "
                   f"height='13' rx='6.5' fill='{line}'/></g>")
    return "".join(out)


def label_svg(a, look_name):
    """Name tag (with the country's flag) above a drawing, and the number on a player's shirt; crisp text."""
    fill, border, ink = TAGS[look_name]
    u = 1 / a["s"]                     # group units per screen pixel at zoom 1
    out = [f"<g id='{a['id']}-lab' opacity='0'>"]
    if a.get("label") or a.get("flag"):
        th, bottom = 66 * u, a["top"] - 26 * u
        cy = bottom - th / 2
        out.append(f"<g class='ntag' data-u='{u:.4f}'>"
                   f"<path d='M{-11 * u:.1f},{bottom - 2 * u:.1f} L0,{bottom + 13 * u:.1f} L{11 * u:.1f},{bottom - 2 * u:.1f} Z' "
                   f"fill='{fill}'/>"
                   f"<rect class='ntr' x='{-60 * u:.1f}' y='{bottom - th:.1f}' width='{120 * u:.1f}' height='{th:.1f}' "
                   f"rx='{th / 2:.1f}' fill='{fill}' stroke='{border}' stroke-width='{4 * u:.2f}'/>")
        if a.get("flag"):
            ic = ICONS[f"flag-{a['flag']}"]
            fw = 46 * u
            out.append(f"<svg class='ntf' x='0' y='{cy - fw / 2:.1f}' width='{fw:.1f}' height='{fw:.1f}' "
                       f"viewBox='0 0 {ic['w']} {ic['h']}'>{ic['body']}</svg>")
        out.append(f"<text class='ntt' x='0' y='{cy + 15 * u:.1f}' font-family='Cairo' font-weight='800' "
                   f"font-size='{42 * u:.1f}' fill='{ink}' text-anchor='middle' direction='rtl'>{esc(a.get('label') or '')}</text></g>")
    if a.get("num") and a["prop"].startswith("player"):
        kit = (a.get("kit") or "#C8102E").lstrip("#")
        r, g, b = (int(kit[i:i + 2], 16) for i in (0, 2, 4))
        col = "#1F1D1B" if 0.299 * r + 0.587 * g + 0.114 * b > 160 else "#FFFFFF"
        out.append(f"<text x='0' y='{lineart.SHIRT_NUM_Y}' font-family='Cairo' font-weight='900' font-size='60' "
                   f"fill='{col}' text-anchor='middle' direction='ltr'>{esc(a['num'])}</text>")
    out.append("</g>")
    return "".join(out)


def subtitle_chunks(words, segments):
    """Groups of up to 4 words (never across scenes), each with its display window."""
    chunks = []
    by_seg = [[] for _ in segments]
    for w in words:  # each word in exactly one scene: the last one that has started
        if not clean(w["text"]):
            continue
        si = 0
        for k, seg in enumerate(segments):
            if w["start"] >= seg["start"] - 0.05:
                si = k
        by_seg[si].append(w)
    for si, seg in enumerate(segments):
        ws = by_seg[si]
        group = []
        for w in ws:
            group.append(w)
            if len(group) == 4 or sum(len(clean(x["text"])) for x in group) >= 20:
                chunks.append(group)
                group = []
        if group:
            if len(group) == 1 and chunks and len(chunks[-1]) < 5 and chunks[-1][-1]["start"] >= seg["start"]:
                chunks[-1].append(group[0])
            else:
                chunks.append(group)
    out = []
    for i, g in enumerate(chunks):
        start = g[0]["start"]
        end = g[-1]["end"] + 0.25
        if i + 1 < len(chunks):
            end = min(max(end, chunks[i + 1][0]["start"] - 0.02), chunks[i + 1][0]["start"])
        out.append({"start": start, "end": end, "words": g})
    return out


CSS = f"""
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{W}px;height:{H}px;overflow:hidden;background:#0A1622}}
body{{font-family:'Cairo',sans-serif;-webkit-font-smoothing:antialiased;color:#fff}}
#stage{{position:absolute;inset:0;overflow:hidden;
  background:radial-gradient(ellipse at 50% 45%,#0F2539 0%,#0A1A2A 55%,#060E17 100%)}}
#map{{position:absolute;inset:0}}
.land{{fill:#33495B;stroke:#6A879C;stroke-width:1.3;vector-effect:non-scaling-stroke}}
.mar{{fill:url(#hatch);stroke:#FFE3C2;stroke-width:2.4;vector-effect:non-scaling-stroke}}
.grain{{position:absolute;inset:0;opacity:.13;
  background-image:radial-gradient(rgba(255,255,255,.55) 1px,transparent 1.4px);background-size:22px 22px}}
.vign{{position:absolute;inset:0;background:linear-gradient(180deg,rgba(5,12,20,.78) 0%,rgba(5,12,20,0) 22%,
  rgba(5,12,20,0) 62%,rgba(5,12,20,.82) 100%)}}
.head{{position:absolute;top:120px;left:0;right:0;display:flex;justify-content:center;gap:20px;align-items:center}}
.tag{{font-weight:900;font-size:40px;border-radius:999px;padding:6px 32px;background:{T['orange']};color:#fff}}
.brand{{font-weight:900;font-size:42px;color:#fff;unicode-bidi:plaintext}}
.card{{position:absolute;left:70px;right:70px;top:290px;display:flex;justify-content:center;opacity:0}}
.card .in{{background:rgba(8,18,28,.80);border-right:12px solid {T['orange']};border-radius:28px;
  padding:26px 40px 30px;box-shadow:0 22px 60px rgba(0,0,0,.45);text-align:center;max-width:940px}}
.card .t{{font-weight:900;font-size:66px;line-height:1.3;unicode-bidi:plaintext}}
.card .stat{{font-weight:900;font-size:150px;line-height:1.05;color:{T['orange']};direction:ltr}}
.card .lab{{font-weight:800;font-size:46px;line-height:1.35;opacity:.92;unicode-bidi:plaintext}}
.hl{{color:{T['orange']}}}
.ico{{position:absolute;opacity:0;filter:drop-shadow(0 16px 22px rgba(0,0,0,.5))}}
.pin{{position:absolute;left:0;top:0;opacity:0}}
.pin .dot{{position:absolute;left:-16px;top:-16px;width:32px;height:32px;border-radius:50%;
  background:{T['orange']};border:6px solid #fff;box-shadow:0 0 0 6px rgba(240,125,26,.35)}}
.pin .ring{{position:absolute;left:-60px;top:-60px;width:120px;height:120px;border-radius:50%;
  border:5px solid {T['orange']}}}
.pin .lbl{{position:absolute;top:-92px;left:0;transform:translateX(-50%);white-space:nowrap;
  font-weight:900;font-size:40px;background:#fff;color:#14212C;border-radius:16px;padding:2px 20px;
  box-shadow:0 10px 24px rgba(0,0,0,.35)}}
#arcs{{position:absolute;inset:0}}
.photo{{position:absolute;inset:0;overflow:hidden;opacity:0;background:#0A1622}}
.photo img{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;transform-origin:50% 45%}}
.photo:after{{content:'';position:absolute;inset:0;background:rgba(6,12,20,.16)}}
.photo .ai{{position:absolute;left:40px;top:212px;z-index:2;font-weight:800;font-size:28px;color:#fff;
  background:rgba(8,18,28,.66);border-radius:999px;padding:2px 20px;unicode-bidi:plaintext}}
.sub{{position:absolute;left:60px;right:60px;top:1300px;display:flex;justify-content:center;opacity:0}}
.sub .in{{background:rgba(10,16,24,.88);border-right:10px solid {T['orange']};border-radius:20px;
  padding:10px 30px 16px;font-weight:900;font-size:60px;line-height:1.35;text-align:center;direction:rtl}}
.sub .w{{display:inline-block;margin:0 7px;transition:none}}
.sub .w.on{{color:{T['orange']};transform:scale(1.08)}}
.handle{{position:absolute;top:1452px;left:0;right:0;text-align:center;font-weight:800;font-size:36px;
  direction:ltr;opacity:.75}}
#outro{{position:absolute;inset:0;opacity:0;background:radial-gradient(ellipse at 50% 40%,#173A2E 0%,#0C2119 70%,#07140F 100%);
  display:flex;flex-direction:column;align-items:center;justify-content:center;gap:46px}}
#outro .b{{font-weight:900;font-size:92px;background:{T['orange']};border-radius:30px;padding:4px 46px;unicode-bidi:plaintext}}
#outro .tt{{font-weight:900;font-size:84px;unicode-bidi:plaintext}}
#outro .search{{width:800px;height:118px;background:#fff;border-radius:60px;display:flex;align-items:center;
  padding:0 46px;gap:26px;direction:ltr;box-shadow:0 20px 50px rgba(0,0,0,.4)}}
#outro .search .q{{font-weight:800;font-size:52px;color:#14212C;white-space:pre}}
#outro .search .caret{{width:5px;height:60px;background:{T['orange']}}}
#outro ul{{list-style:none;display:flex;flex-direction:column;gap:22px}}
#outro li{{font-weight:800;font-size:50px;display:flex;gap:22px;align-items:center;direction:rtl}}
#outro li i{{display:inline-block;width:46px;height:46px;border-radius:50%;background:{T['orange']};position:relative}}
#outro li i:after{{content:'';position:absolute;left:30%;top:18%;width:28%;height:46%;border-right:7px solid #fff;
  border-bottom:7px solid #fff;transform:rotate(45deg)}}
#outro .f{{font-weight:800;font-size:44px;opacity:.85;unicode-bidi:plaintext}}
"""

JS = r"""
const TL = __TL__;
const W = __W__, FX = __FX__, FY = __FY__;
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const easeIO = t => t < .5 ? 4*t*t*t : 1 - Math.pow(-2*t + 2, 3)/2;
const easeOut = t => 1 - Math.pow(1 - t, 3);
const backOut = t => { const c1 = 1.9, c3 = c1 + 1; return 1 + c3*Math.pow(t - 1, 3) + c1*Math.pow(t - 1, 2); };
function cam(t) {
  const K = TL.cams; let a = K[0], b = K[0];
  for (let i = 0; i < K.length; i++) { if (K[i].t <= t) { a = K[i]; b = K[i + 1] || K[i]; } }
  let c;
  if (t < a.t + a.d && a.from) {
    const p = easeIO(clamp((t - a.t) / a.d, 0, 1));
    c = {cx: a.from.cx + (a.cx - a.from.cx)*p, cy: a.from.cy + (a.cy - a.from.cy)*p,
         s: Math.exp(Math.log(a.from.s) + (Math.log(a.s) - Math.log(a.from.s))*p)};
  } else c = {cx: a.cx, cy: a.cy, s: a.s};
  const drift = 1 + 0.035*clamp((t - a.t) / Math.max(1, (b.t - a.t) || 4), 0, 1);
  c.s *= drift; return c;
}
const bounceOut = t => { const n = 7.5625, d = 2.75;
  if (t < 1/d) return n*t*t; if (t < 2/d) return n*(t -= 1.5/d)*t + .75;
  if (t < 2.5/d) return n*(t -= 2.25/d)*t + .9375; return n*(t -= 2.625/d)*t + .984375; };
function lcamAt(t) {
  // line-art camera: one place per scene on a long ground line; whip pan between scenes, drift inside
  const L = TL.lcam, S = L.scenes, n = S.length;
  let i = 0;
  for (let k = 1; k < n; k++) if (t >= S[k].t - .3) i = k;
  const state = (k, tt) => {
    const a = k === 0 ? 0 : S[k].t + .4, b = k + 1 < n ? S[k + 1].t - .3 : L.end;
    const q = easeIO(clamp((tt - a) / Math.max(.5, b - a), 0, 1)), odd = k % 2;
    return {cx: S[k].cx + (odd ? -16 : 16)*q, cy: S[k].cy, s: S[k].s*(odd ? 1.05 - .05*q : 1 + .05*q)};
  };
  if (i > 0 && t < S[i].t + .4) {
    const u = clamp((t - S[i].t + .3)/.7, 0, 1), p = easeIO(u);
    const A = state(i - 1, S[i].t - .3), B = state(i, S[i].t + .4);
    const s = Math.exp(Math.log(A.s) + (Math.log(B.s) - Math.log(A.s))*p)*(1 - .1*Math.sin(Math.PI*p));
    const dp = (u < .5 ? 12*u*u : 12*(1 - u)*(1 - u))/.7;          // d(easeIO)/dt
    return {cx: A.cx + (B.cx - A.cx)*p, cy: A.cy + (B.cy - A.cy)*p, s: s, i: i, v: Math.abs(B.cx - A.cx)*dp*s};
  }
  const c = state(i, t); c.i = i; c.v = 0; return c;
}
let tagsSized = false;
function sizeTags() {   // fit each name tag to its text (fonts are loaded before the first frame)
  document.querySelectorAll('.ntag').forEach(tg => {
    const tx = tg.querySelector('.ntt'), r = tg.querySelector('.ntr'), fl = tg.querySelector('.ntf');
    const u = parseFloat(tg.dataset.u), tw = tx.textContent ? tx.getComputedTextLength() : 0;
    const pad = 24*u, fw = fl ? 46*u : 0, gap = (fl && tw) ? 12*u : 0, w = tw + 2*pad + fw + gap;
    r.setAttribute('x', (-w/2).toFixed(1)); r.setAttribute('width', w.toFixed(1));
    if (fl) fl.setAttribute('x', (w/2 - pad - fw).toFixed(1));
    tx.setAttribute('x', (-w/2 + pad + tw/2).toFixed(1));
  });
  tagsSized = true;
}
function drawArt(t) {
  let cur = -1;
  if (TL.lcam) {
    const c = lcamAt(t), fy = TL.lcam.fy; cur = c.i;
    const wt = `translate(540,${fy}) scale(${c.s.toFixed(4)}) translate(${(-c.cx).toFixed(2)},${(-c.cy).toFixed(2)})`;
    document.getElementById('world').setAttribute('transform', wt);
    document.getElementById('worldc').setAttribute('transform', wt);
    const far = document.getElementById('far');
    if (far) far.setAttribute('transform', `translate(540,${fy}) scale(${(1 + (c.s - 1)*.3).toFixed(4)}) ` +
      `translate(${(-540 + (540 - c.cx)*TL.lcam.par).toFixed(2)},${-fy})`);
    // horizontal motion blur during the whip pan (half of the distance travelled in one frame)
    const mb = document.getElementById('mbg'), blur = Math.min(28, c.v/30*.5);
    if (blur > 2) { document.getElementById('mbx').setAttribute('stdDeviation', `${blur.toFixed(1)} 0`);
      mb.setAttribute('filter', 'url(#mb)'); } else mb.removeAttribute('filter');
  }
  const boil = document.getElementById('boil');
  if (boil) boil.setAttribute('seed', 1 + Math.floor(Math.max(0, t)*8) % 6);
  if (TL.ground) {
    const gl = document.getElementById('groundline');
    gl.setAttribute('stroke-dashoffset', (1 - easeOut(clamp((t - TL.ground.start)/.8, 0, 1))).toFixed(4));
    gl.style.opacity = t > TL.ground.end ? 0 : .55;
  }
  if (!tagsSized) sizeTags();
  for (const a of TL.art) {
    const g = document.getElementById(a.id), lab = a.lab ? document.getElementById(a.id + '-lab') : null;
    if (t < a.start || t > a.end + .35 || (cur >= 0 && Math.abs(a.scene - cur) > 1)) {
      g.setAttribute('opacity', 0); if (lab) lab.setAttribute('opacity', 0); continue; }
    g.setAttribute('opacity', clamp((a.end + .35 - t)/.35, 0, 1));
    const lt = t - a.start;
    let tx = a.x, ty = a.y, sc = a.s, rot = 0;
    if (a.move) tx += a.move*easeIO(clamp((lt - .5)/Math.max(.5, a.mend - a.start - .5), 0, 1));
    if (a.gait) {
      const walking = lt > .5 && t < a.mend, ph = walking ? Math.floor(lt/a.gait) % 2 : 0;
      g.querySelectorAll('[data-alt]').forEach(p => p.setAttribute('d', ph ? p.dataset.alt : p.dataset.d));
      if (walking) ty -= Math.abs(Math.sin(lt*Math.PI/a.gait))*7;
    }
    if (a.anim === 'pop') sc *= backOut(clamp(lt/.45, 0, 1));
    if (a.anim === 'fall') ty -= 720*(1 - bounceOut(clamp(lt/.8, 0, 1)));
    if (a.anim === 'slide') tx += (a.flip ? 1 : -1)*760*(1 - easeOut(clamp(lt/.6, 0, 1)));
    if (a.loop === 'bob') ty += Math.sin(lt*2.4 + a.phase)*10;
    if (a.loop === 'pulse') sc *= 1 + .05*Math.sin(lt*5 + a.phase);
    if (a.loop === 'spin') rot = lt*110;
    if (a.loop === 'swing') rot = Math.sin(lt*2.6 + a.phase)*7;
    if (a.loop === 'shake') rot = lt < 1.2 ? Math.sin(lt*38)*7*(1.2 - lt) : 0;
    g.setAttribute('transform', `translate(${tx.toFixed(1)},${ty.toFixed(1)}) rotate(${rot.toFixed(2)},0,${(a.cy*sc).toFixed(1)}) scale(${(a.flip ? -sc : sc).toFixed(4)},${sc.toFixed(4)})`);
    g.querySelectorAll('.ln').forEach((p, i) => {
      p.setAttribute('stroke-dashoffset', (1 - easeOut(clamp((lt - i*a.stagger)/a.dur, 0, 1))).toFixed(4));
    });
    g.querySelectorAll('.fl').forEach(p => p.setAttribute('opacity', clamp((lt - a.dur*.55)/.3, 0, 1).toFixed(3)));
    if (a.kind === 'search') {   // the query is typed letter by letter, then the results come in
      const q = g.querySelector('.sq'), car = g.querySelector('.sc');
      const n = clamp(Math.floor((lt - .35)/.075) + 1, 0, a.q.length);
      if (q.textContent.length !== n) q.textContent = a.q.slice(0, n);
      const len = n ? q.getComputedTextLength() : 0;
      car.setAttribute('x', (a.qx - len - 12).toFixed(1));
      car.setAttribute('opacity', (n < a.q.length || Math.floor(t*2.5) % 2 === 0) ? 1 : 0);
      const done = .35 + a.q.length*.075 + .2;
      g.querySelectorAll('.sr').forEach((r, k) => { const p = clamp((lt - done - .18*k)/.3, 0, 1);
        r.setAttribute('opacity', p.toFixed(3)); r.setAttribute('transform', `translate(0,${((1 - easeOut(p))*26).toFixed(1)})`); });
    }
    if (lab) {   // name tag and shirt number: crisp text that follows the drawing, never mirrored
      const lp = clamp((lt - a.labat)/.3, 0, 1);
      lab.setAttribute('opacity', (lp*clamp((a.end + .35 - t)/.35, 0, 1)).toFixed(3));
      lab.setAttribute('transform', `translate(${tx.toFixed(1)},${(ty + (1 - easeOut(lp))*14).toFixed(1)}) scale(${sc.toFixed(4)})`);
    }
  }
  const pf = document.getElementById('progfill');
  if (pf) pf.style.width = (100*clamp(t/TL.outro.start, 0, 1)).toFixed(2) + '%';
}
function scr(x, y, c) { return [FX + (x - c.cx)*c.s, FY + (y - c.cy)*c.s]; }
function seek(t) {
  const c = cam(t);
  document.getElementById('cam').setAttribute('transform', `translate(${FX},${FY}) scale(${c.s}) translate(${-c.cx},${-c.cy})`);
  for (const e of TL.cards) {
    const el = document.getElementById(e.id);
    if (t < e.start || t > e.end) { el.style.opacity = 0; continue; }
    const a = easeOut(clamp((t - e.start)/.35, 0, 1)), b = clamp((e.end - t)/.25, 0, 1);
    if (e.kin) {
      // title word by word, then the marker sweeps under the *words* (right to left)
      el.style.opacity = b; el.style.transform = `translateY(${-(1 - b)*24}px)`;
      const ws = el.querySelectorAll('.tw');
      ws.forEach((w, k) => { const p = clamp((t - e.start - .04 - .07*k)/.3, 0, 1);
        w.style.opacity = Math.min(1, p*1.6);
        w.style.transform = `translateY(${((1 - easeOut(p))*36).toFixed(1)}px) scale(${(.82 + .18*backOut(p)).toFixed(3)})`; });
      const q = easeOut(clamp((t - e.start - .2 - .07*ws.length)/.4, 0, 1));
      el.querySelectorAll('.hm').forEach(h => h.style.setProperty('--hp', (q*100).toFixed(1) + '%'));
      const pl = el.querySelector('.pill');
      if (pl) { const pp = clamp((t - e.start)/.3, 0, 1); pl.style.opacity = pp; pl.style.transform = `scale(${backOut(pp).toFixed(3)})`; }
    } else {
      el.style.opacity = Math.min(a, b);
      el.style.transform = `translateY(${(1 - a)*60 - (1 - b)*20}px) scale(${.94 + .06*a})`;
    }
    if (e.stat) {
      const n = document.getElementById(e.id + '-n'); const p = clamp((t - e.start - .15)/.7, 0, 1);
      n.textContent = e.stat.prefix + Math.round(e.stat.value*easeOut(p)).toLocaleString('en-US') + e.stat.suffix;
    }
  }
  for (const e of TL.icons) {
    const el = document.getElementById(e.id);
    if (t < e.start || t > e.end) { el.style.opacity = 0; continue; }
    const a = clamp((t - e.start)/.45, 0, 1), b = clamp((e.end - t)/.2, 0, 1);
    const s = (a < 1 ? backOut(a) : 1) * (b < 1 ? b : 1);
    const bob = Math.sin((t - e.start)*2.4 + e.phase)*10;
    el.style.opacity = Math.min(1, a*3) * b;
    el.style.transform = `translate(${e.x - e.size/2}px, ${e.y - e.size/2 + bob}px) scale(${s}) rotate(${(1 - Math.min(a, 1))*-18}deg)`;
  }
  for (const e of TL.pins) {
    const el = document.getElementById(e.id);
    if (t < e.start || t > e.end) { el.style.opacity = 0; continue; }
    const [x, y] = scr(e.x, e.y, c);
    const a = clamp((t - e.start)/.35, 0, 1), b = clamp((e.end - t)/.25, 0, 1);
    el.style.opacity = Math.min(a, b);
    el.style.transform = `translate(${x}px, ${y}px) scale(${backOut(a)})`;
    const ring = el.querySelector('.ring'); const ph = ((t - e.start) % 1.3) / 1.3;
    ring.style.transform = `scale(${.3 + ph*1.1})`; ring.style.opacity = 1 - ph;
  }
  for (const e of TL.shots) {
    const el = document.getElementById(e.id);
    if (t < e.start || t > e.end + .3) { el.style.opacity = 0; continue; }
    const a = clamp((t - e.start)/.35, 0, 1), b = clamp((e.end + .3 - t)/.3, 0, 1);
    el.style.opacity = Math.min(a, b);
    const p = clamp((t - e.start)/Math.max(1, e.end - e.start), 0, 1);
    el.querySelector('img').style.transform =
      `translate(${(e.dir ? 1 : -1)*26*p}px, ${-16*p}px) scale(${1.05 + .11*easeIO(p)})`;
  }
  drawArt(t);
  for (const e of (TL.mcards || [])) {      // satellite map cards taped over the drawing band
    const w = document.getElementById(e.id), M = TL.mc;
    if (t < e.start - .01 || t > e.end + .3) { w.style.display = 'none'; continue; }
    w.style.display = 'block';
    const a = easeOut(clamp((t - e.start)/.4, 0, 1)), out = clamp((t - e.end)/.3, 0, 1);
    const sc = (.86 + .14*backOut(clamp((t - e.start)/.45, 0, 1)))*(1 - .06*out);
    w.style.opacity = (a*(1 - out)).toFixed(3);
    w.style.transform = `rotate(${e.rot}deg) scale(${sc.toFixed(4)})`;
    const q = clamp((t - e.start)/Math.max(1, e.end - e.start), 0, 1), s = e.s*(1 + .05*q);
    w.querySelector('.mc-map').style.transform =
      `translate(${(M.iw/2 - (e.cx - M.x0)*s).toFixed(2)}px, ${(M.ih/2 - (e.cy - M.y0)*s).toFixed(2)}px) scale(${(s/M.pxu).toFixed(5)})`;
    w.querySelectorAll('.mc-pin').forEach((el, k) => {
      const p = e.pins[k], x = M.iw/2 + (p.x - e.cx)*s, y = M.ih/2 + (p.y - e.cy)*s;
      const pa = backOut(clamp((t - e.start - .35 - .25*k)/.4, 0, 1));
      el.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) scale(${Math.max(0, pa).toFixed(3)})`;
    });
    w.querySelectorAll('.mc-chip').forEach((el, k) => {
      const ca = easeOut(clamp((t - e.chips[k].at)/.35, 0, 1));
      el.style.opacity = ca.toFixed(3);
      el.style.transform = `translate(${(-(1 - ca)*60).toFixed(1)}px, ${(22 + k*74).toFixed(1)}px)`;
    });
    const arc = w.querySelector('.mca');
    if (arc) arc.style.strokeDashoffset = (1 - easeIO(clamp((t - e.start - .6)/1.2, 0, 1))).toFixed(4);
  }
  const svg = document.getElementById('arcs'); let html = '';
  for (const e of TL.arcs) {
    if (t < e.start || t > e.end) continue;
    const [x1, y1] = scr(e.x1, e.y1, c), [x2, y2] = scr(e.x2, e.y2, c);
    const mx = (x1 + x2)/2, my = (y1 + y2)/2, dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy);
    const qx = mx, qy = my - L*0.32;
    const p = easeIO(clamp((t - e.start)/e.draw, 0, 1)), b = clamp((e.end - t)/.25, 0, 1);
    const d = `M${x1},${y1} Q${qx},${qy} ${x2},${y2}`;
    const hx = (1-p)*(1-p)*x1 + 2*(1-p)*p*qx + p*p*x2, hy = (1-p)*(1-p)*y1 + 2*(1-p)*p*qy + p*p*y2;
    html += `<path d="${d}" fill="none" stroke="#F07D1A" stroke-width="9" stroke-linecap="round" pathLength="1"
      stroke-dasharray="${p} 1" opacity="${b}"/>` +
      `<circle cx="${hx}" cy="${hy}" r="15" fill="#fff" stroke="#F07D1A" stroke-width="6" opacity="${b}"/>`;
  }
  svg.innerHTML = html;
  let active = null;
  for (const ch of TL.subs) {
    const el = document.getElementById(ch.id);
    const on = t >= ch.start && t < ch.end; el.style.opacity = on ? 1 : 0;
    if (!on) continue; active = ch;
    const a = easeOut(clamp((t - ch.start)/.16, 0, 1));
    el.style.transform = `translateY(${(1 - a)*24}px)`;
    for (const w of ch.words) {
      document.getElementById(w.id).classList.toggle('on', t >= w.start && t < w.end + .06);
    }
  }
  const o = document.getElementById('outro');
  const oa = clamp((t - TL.outro.start)/.4, 0, 1); o.style.opacity = oa;
  if (oa > 0) {
    const q = TL.outro.handle, n = Math.floor(clamp((t - TL.outro.start - .5)/1.1, 0, 1)*q.length);
    document.getElementById('q').textContent = q.slice(0, n);
    document.getElementById('caret').style.opacity = (Math.floor(t*2.5) % 2) ? 0 : 1;
    const it = document.querySelectorAll('#outro .pop');
    it.forEach((el, i) => { const p = clamp((t - TL.outro.start - .25 - i*.22)/.4, 0, 1);
      el.style.opacity = p; el.style.transform = `scale(${backOut(p)})`; });
  }
  document.getElementById('chrome').style.opacity = 1 - oa;
}
window.seek = seek;
"""


CSS2 = """
.pill{display:inline-block;font-weight:900;font-size:42px;color:#fff;background:var(--acc);border-radius:14px;
  padding:2px 22px;margin-bottom:12px;unicode-bidi:plaintext}
#art{position:absolute;inset:0;overflow:visible}
#prog{position:absolute;left:150px;right:150px;top:1530px;height:7px;border-radius:4px;background:rgba(255,255,255,.16);
  overflow:hidden}
#progfill{position:absolute;right:0;top:0;bottom:0;width:0;background:var(--acc);border-radius:4px}
.lineart #map,.lineart .grain{display:none}
.lineart #stage{background:radial-gradient(ellipse at 50% 42%,#1C1F2E 0%,#12141E 58%,#0A0B11 100%)}
.lineart .card{top:270px}
.lineart .card .in{background:none;border:none;box-shadow:none;padding:0 10px}
.lineart .card .t{font-size:80px;line-height:1.25}
.lineart .card .stat{font-size:190px;color:var(--acc)}
.lineart .hl{color:var(--acc)}
.lineart .sub .w.on{color:var(--acc)}
.lineart .sub{top:1310px}
.lineart .sub .in{border-right-color:var(--acc);background:rgba(14,16,24,.80)}
"""

# looks of the line-art style (only with "look" in the spec): titles word by word, marker under *words*
CSS3 = """
.lineart .card .t.kin{direction:rtl;unicode-bidi:isolate}
.lineart .tw{display:inline-block;unicode-bidi:isolate}
.lineart .hm{background-image:linear-gradient(var(--mark),var(--mark));background-repeat:no-repeat;
  background-position:100% var(--mpos);background-size:var(--hp,0%) var(--mh);padding:0 .1em;border-radius:.14em;
  -webkit-box-decoration-break:clone;box-decoration-break:clone}
.look-night,.look-chalk{--mark:var(--acc);--mh:.1em;--mpos:96%}
.look-paper{--mark:#FFE15A;--mh:62%;--mpos:78%}
.look-paper,.look-paper #outro{color:#1F1D1B}
.look-paper #stage{background-color:#F5F1E7}
.look-paper .card .t,.look-paper .card .lab,.look-paper .hl{color:#1F1D1B}
.look-paper .card .stat{color:var(--acc)}
.look-paper .pill,.look-chalk .pill{background:none;border:4px solid currentColor;border-radius:16px;padding:0 20px}
.look-paper .pill{color:#1F1D1B}
.look-paper .tag{background:#FFE15A;color:#1F1D1B}
.look-paper .brand{color:#1F1D1B}
.look-paper .vign{background:radial-gradient(ellipse at 50% 46%,rgba(0,0,0,0) 62%,rgba(80,56,20,.13) 100%)}
.look-paper .sub .in{background:#FFFDF7;color:#1F1D1B;border:4px solid #1F1D1B;border-radius:20px;
  box-shadow:9px 9px 0 rgba(31,29,27,.16)}
.look-paper .sub .w{padding:0 6px;border-radius:10px}
.look-paper .sub .w.on{color:#1F1D1B;background:#FFE15A}
.look-paper .handle{color:#1F1D1B;opacity:.55}
.look-paper #prog{background:rgba(31,29,27,.14)}
.look-paper #outro{background-color:#F5F1E7}
.look-paper #outro .b{background:#FFE15A;color:#1F1D1B}
.look-paper #outro .search{border:4px solid #1F1D1B;box-shadow:9px 9px 0 rgba(31,29,27,.16)}
.look-paper #outro .search .caret{background:#1F1D1B}
.look-chalk #stage{background-color:#213B31}
.look-chalk .card .t{color:#F3F1EA}
.look-chalk .pill{color:#F3F1EA}
.look-chalk .tag{background:var(--acc);color:#16291F}
.look-chalk .vign{background:radial-gradient(ellipse at 50% 46%,rgba(0,0,0,0) 58%,rgba(4,12,9,.42) 100%)}
.look-chalk .sub .in{background:rgba(14,28,22,.84);color:#F3F1EA}
.look-chalk #prog{background:rgba(243,241,234,.16)}
.look-chalk #outro{background-color:#213B31}
.look-chalk #outro .b{background:var(--acc);color:#16291F}
"""

# satellite map card ("card" in a line-art scene), like a photo taped on the page
CSS4 = """
.mc{position:absolute;left:__X__px;top:__Y__px;width:__W__px;height:__H__px;display:none;transform-origin:50% 50%}
.mc-card{position:absolute;inset:0;border:__B__px solid #fff;border-radius:26px;overflow:hidden;background:#0b2a4a;
  box-shadow:0 22px 44px rgba(20,16,10,.35),0 2px 0 rgba(0,0,0,.08)}
.mc-map{position:absolute;left:0;top:0;width:__IMGW__px;height:__IMGH__px;transform-origin:0 0}
.mc-map img,.mc-map svg{position:absolute;left:0;top:0;width:__IMGW__px;height:__IMGH__px}
.mc-tape{position:absolute;top:-14px;width:150px;height:46px;background:rgba(246,232,190,.82);
  box-shadow:0 2px 4px rgba(0,0,0,.12)}
.mc-tape.l{left:-34px;transform:rotate(-24deg)}
.mc-tape.r{right:-34px;transform:rotate(22deg)}
.mc-pin{position:absolute;left:0;top:0;width:0;height:0}
.mc-dot{position:absolute;left:-13px;top:-13px;width:26px;height:26px;border-radius:50%;background:#FF3B4E;
  border:5px solid #fff;box-shadow:0 0 0 7px rgba(255,59,78,.3)}
.mc-tag{position:absolute;left:0;bottom:24px;transform:translateX(-50%);display:flex;align-items:center;gap:8px;
  direction:rtl;white-space:nowrap;background:#FFE15A;color:#1F1D1B;font-weight:800;font-size:32px;
  padding:6px 18px 8px;border-radius:999px;border:3px solid #1F1D1B}
.mc-chip{position:absolute;left:22px;top:0;display:flex;align-items:center;gap:10px;direction:rtl;white-space:nowrap;
  background:#fff;color:#1F1D1B;font-weight:800;font-size:34px;padding:8px 20px 10px;border-radius:999px;
  border:3px solid #1F1D1B;box-shadow:0 5px 0 rgba(31,29,27,.25);opacity:0}
.mc-chip svg,.mc-tag svg{display:block;flex:none}
""".replace("__X__", str(MC["x"])).replace("__Y__", str(MC["y"])).replace("__W__", str(MC["w"])) \
   .replace("__H__", str(MC["h"])).replace("__B__", str(MC["b"])).replace("__IMGW__", str(BASEMAP["w"])) \
   .replace("__IMGH__", str(BASEMAP["h"]))

# English reels ("lang": "en", Mohammed, 28/12/2026): the same page, read left to right
CSS_LTR = """
.sub .in{direction:ltr}
body:not(.look-paper) .sub .in{border-right:none;border-left:10px solid var(--acc)}
.lineart .card .t.kin{direction:ltr}
.lineart .hm{background-position:0 var(--mpos)}
#outro li{direction:ltr}
.mc-tag,.mc-chip{direction:ltr}
#progfill{right:auto;left:0}
"""


def build(spec, timing, photos=None):
    photos = photos or {}
    scenes = spec["scenes"]
    segs, words = timing["segments"], timing["words"]
    sh = lambda x: round(x + LEAD, 3)
    total_voice = timing["duration"] + LEAD
    outro_cfg = spec.get("outro") or {}
    outro_start = total_voice + 0.25
    total = outro_start + float(outro_cfg.get("seconds", 3.5))

    # camera keyframes (intro zoom from far away, then one move per scene)
    cams, prev, starts = [], None, []
    pins, arcs, cards, icons, needed, shots, art, mcards = [], [], [], [], [], [], [], []
    style = spec.get("style", "map")
    if style not in ("map", "lineart"):
        sys.exit('"style" must be "map" or "lineart"')
    lang = str(spec.get("lang", "ar")).lower()
    if lang not in ("ar", "en"):
        sys.exit('"lang" must be "ar" (default) or "en"')
    ltr = lang == "en"
    look = spec.get("look", "night")
    if look not in LOOKS:
        sys.exit(f'"look" must be one of {", ".join(LOOKS)}')
    camera = spec.get("camera", "pan" if "look" in spec else "still")
    if camera not in ("pan", "still"):
        sys.exit('"camera" must be "pan" or "still"')
    pan = style == "lineart" and camera == "pan"
    palette = LOOKS[look]["accents"]
    slots = [(205, 770), (875, 740), (180, 1135), (900, 1110)]
    for i, sc in enumerate(scenes):
        view = sc.get("map") or ({"view": "morocco"} if i == 0 else None)
        start = 0.0 if i == 0 else sh(segs[i]["start"]) - 0.15
        end = sh(segs[i]["end"]) if i + 1 < len(scenes) else outro_start
        starts.append(max(0.0, start))
        if i in photos:
            shots.append({"id": f"ph{i}", "start": -HOOK_PRE if i == 0 else max(0.0, start), "end": end,
                          "dir": i % 2})
        if view:
            c = camera_for(view)
            frm = prev if prev else {"cx": c["cx"], "cy": c["cy"], "s": c["s"] * 0.22}
            cams.append({"t": start, "d": 1.1 if i == 0 else 0.9, "from": frm, **c})
            prev = c
            needed.append(c)
            pin_ids = [] if i in photos else list(view.get("pins") or [])
            if view.get("view") == "place" and i not in photos:
                pin_ids.insert(0, view["place"])
            if view.get("view") == "route" and i not in photos:
                a, b = place(view["from"]), place(view["to"])
                arcs.append({"x1": a["x"], "y1": a["y"], "x2": b["x"], "y2": b["y"],
                             "start": start + 0.6, "draw": 1.2, "end": end})
                pin_ids += [view["from"], view["to"]]
            seen = set()
            for k, pid in enumerate(pin_ids):
                p = place(pid)
                if p["id"] in seen:
                    continue
                seen.add(p["id"])
                pins.append({"id": f"pin{i}_{k}", "x": p["x"], "y": p["y"], "name": p["name"],
                             "start": start + 0.7 + 0.25 * k + (1.0 if view.get("view") == "route" and pid is view.get("to") else 0),
                             "end": end})
        card_start = (-HOOK_PRE if i == 0 else sh(segs[i]["start"]) - 0.05)
        card_end = (sh(segs[i + 1]["start"]) - 0.05) if i + 1 < len(scenes) else sh(segs[i]["end"]) + 0.35
        if sc.get("card"):
            if style != "lineart":
                sys.exit('"card" (satellite map card) is for the line-art style only')
            if sc.get("stat"):
                sys.exit('"card" and "stat" do not go together in one scene (the big number would be covered)')
            mcards.append(map_card(sc["card"], i, card_start, card_end))
        if sc.get("title") or sc.get("stat"):
            st = None
            if sc.get("stat"):
                raw = str(sc["stat"].get("value", ""))
                m = re.fullmatch(r"(\D*)([\d,]+)(\D*)", raw)
                if m:
                    st = {"prefix": m.group(1), "value": int(m.group(2).replace(",", "")), "suffix": m.group(3)}
            cards.append({"id": f"card{i}", "start": card_start, "end": card_end, "stat": st,
                          "title": sc.get("title"), "statraw": (sc.get("stat") or {}).get("value"),
                          "label": (sc.get("stat") or {}).get("label"), "pill": sc.get("pill"),
                          "kin": style == "lineart" and "look" in spec})
        if style == "lineart":
            items = [a if isinstance(a, dict) else {"prop": a} for a in (sc.get("art") or [])][:5]
            row = ROWS.get(len(items), [])
            ox = -i * STEP if pan else 0
            for k, it in enumerate(items):
                if "icon" in it:            # a licensed colour icon of assets/icons.json, sitting on its bottom
                    kind, name = "icon", str(it["icon"])
                    if name not in ICONS:
                        sys.exit(f"Unknown icon '{name}' (see agent/render/assets/icons.json)")
                elif "search" in it:        # a search bar (no brand, no logo): the query is typed, results appear
                    kind, name = "search", "search-bar"
                    if not str(it["search"]).strip():
                        sys.exit('"search" needs the words that are typed')
                else:
                    kind, name = "prop", str(it.get("prop", ""))
                    if name not in lineart.PROPS:
                        sys.exit(f"Unknown line-art prop '{name}' (see agent/render/lineart.py)")
                anim = it.get("anim", "draw" if kind == "prop" else "pop")
                if anim not in ("draw", "pop", "fall", "slide"):
                    sys.exit(f"Unknown anim '{anim}'")
                move = float(it.get("move", 0))
                s = float(it.get("s", 1.2 if kind == "prop" else 1.0))
                entry = {"id": f"art{i}_{k}", "kind": kind, "prop": name, "x": float(it.get("x", row[k])) + ox,
                         "y": float(it.get("y", GROUND_Y if kind != "search" else 760)), "s": s,
                         "flip": bool(it.get("flip", False)) and kind == "prop", "anim": anim, "loop": it.get("loop"),
                         "start": round(card_start + 0.15 + float(it.get("at", 0.25 * k)), 3),
                         "end": round(outro_start, 3) if pan else card_end, "mend": card_end,
                         "dur": 0.8 if anim == "draw" else 0.3, "stagger": 0.12 if anim == "draw" else 0.03,
                         "cy": (lineart.CENTER_Y.get(name, -150) if kind == "prop" else -ICON_PX / 2 if kind == "icon" else 0),
                         "phase": round(k * 1.3, 2),
                         "accent": palette.get(it.get("accent")), "scene": i, "move": move,
                         "gait": lineart.GAIT_STEP.get(name, 0) if move else 0}
                if kind == "search":
                    if ltr:
                        sys.exit('"search" is not available in an English reel ("lang": "en")')
                    w_bar = float(it.get("w", 720))
                    entry.update({"q": str(it["search"]).strip(), "w": w_bar, "qx": w_bar / 2 - 104,
                                  "results": max(0, min(4, int(it.get("results", 3))))})
                kit = it.get("kit")
                if kit is not None:
                    kit = KITS.get(kit, kit)
                    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(kit)):
                        sys.exit(f'"kit" must be one of {", ".join(KITS)} or a colour like "#C8102E"')
                entry["kit"] = kit
                flag = it.get("flag")
                if flag and f"flag-{flag}" not in ICONS:
                    sys.exit(f"Unknown flag '{flag}' (flag-{flag} is not in assets/icons.json)")
                label, num = str(it.get("label") or "").strip(), str(it.get("num") or "").strip()
                if len(label) > 18 or len(num) > 3:
                    sys.exit('"label" is 18 letters at most, "num" 3 characters at most')
                if label or num or flag:
                    entry.update({"lab": True, "label": label, "num": num, "flag": flag,
                                  "top": (lineart.top_y(name) if kind == "prop" else -ICON_PX if kind == "icon" else -60),
                                  "labat": 0.85 if anim == "draw" else 0.35})
                art.append(entry)
        for k, name in enumerate((sc.get("icons") or [])[:4]):
            x, y = slots[k]
            if sc.get("stat") and k < 2:
                y += 120  # the card is taller with a big number
            icons.append({"id": f"ico{i}_{k}", "name": name, "x": x, "y": y, "size": 190,
                          "start": card_start + 0.3 + 0.2 * k, "end": card_end, "phase": k * 1.7})

    sub_chunks = subtitle_chunks(words, segs)
    subs = []
    for j, ch in enumerate(sub_chunks):
        subs.append({"id": f"sub{j}", "start": sh(ch["start"]), "end": sh(ch["end"]),
                     "words": [{"id": f"sub{j}_{k}", "text": clean(w["text"]), "start": sh(w["start"]),
                                "end": sh(w["end"])} for k, w in enumerate(ch["words"])]})
    lcam = None
    if pan:
        shots_cam = []
        for i, sc in enumerate(scenes):
            zoom = float(sc.get("zoom", 1.0))
            if not 0.8 <= zoom <= 1.4:
                sys.exit('"zoom" must be between 0.8 and 1.4')
            focus = sc.get("focus") or [540, CAM_Y]
            if not (isinstance(focus, list) and len(focus) == 2):
                sys.exit('"focus" must be [x, y]')
            shots_cam.append({"t": starts[i], "cx": float(focus[0]) - i * STEP, "cy": float(focus[1]), "s": zoom})
        lcam = {"scenes": shots_cam, "end": round(outro_start, 3), "fy": CAM_Y, "par": PARALLAX}
    return {"cams": cams, "pins": pins, "arcs": arcs, "cards": cards, "icons": icons, "subs": subs,
            "shots": shots, "art": art, "style": style, "look": look, "lcam": lcam, "mcards": mcards,
            "mc": {"iw": MC_IW, "ih": MC_IH, "x0": BASEMAP["x0"], "y0": BASEMAP["y0"], "pxu": BASEMAP["pxu"]},
            "ground": {"start": -HOOK_PRE, "end": round(outro_start, 3),
                       "x0": 1080 + 400, "x1": -(len(scenes) - 1) * STEP - 400 if pan else 0} if style == "lineart" else None,
            "outro": {"start": round(outro_start, 3), "handle": CFG["handle"]},
            "total": round(total, 3), "starts": starts, "needed": needed}


def visible_countries(needed):
    """Only draw countries near what the camera will show (faster frames)."""
    boxes = []
    for c in needed:
        half_w, half_h = W / c["s"] * 0.9, H / c["s"] * 0.9
        boxes.append((c["cx"] - half_w, c["cy"] - half_h, c["cx"] + half_w, c["cy"] + half_h))
    out = []
    for ctry in MAP["countries"]:
        lon0, lat0, lon1, lat1 = ctry["bbox"]
        x0, y0 = proj(lat1, lon0)
        x1, y1 = proj(lat0, lon1)
        if ctry["id"] == "MAR" or any(x0 < b[2] and x1 > b[0] and y0 < b[3] and y1 > b[1] for b in boxes):
            out.append(ctry)
    return out


def page_html(spec, tl, photos=None):
    photos = photos or {}
    lang = "en" if str(spec.get("lang", "ar")).lower() == "en" else "ar"   # checked in build()
    ltr = lang == "en"
    countries = visible_countries(tl["needed"])
    paths = "".join(f"<path class='{'mar' if c['id'] == 'MAR' else 'land'}' d='{c['d']}'/>" for c in countries)
    svg = (f"<svg id='map' width='{W}' height='{H}' viewBox='0 0 {W} {H}'>"
           "<defs><pattern id='hatch' width='9' height='9' patternUnits='userSpaceOnUse' patternTransform='rotate(40)'>"
           f"<rect width='9' height='9' fill='{T['orange']}'/><rect width='3.2' height='9' fill='#FF9F4D'/></pattern></defs>"
           f"<g id='cam'>{paths}</g></svg>")
    cards = []
    for c in tl["cards"]:
        inner = f"<div class='pill'>{esc(c['pill'])}</div>" if c.get("pill") else ""
        if c.get("title"):
            inner += (f"<div class='t kin'>{rich_words(c['title'], ltr)}</div>" if c.get("kin")
                      else f"<div class='t'>{rich(c['title'])}</div>")
        if c.get("statraw") is not None:
            num = esc(c["statraw"]) if not c.get("stat") else ""
            inner += f"<div class='stat' id='{c['id']}-n'>{num}</div>"
            if c.get("label"):
                inner += f"<div class='lab'>{rich(c['label'])}</div>"
        cards.append(f"<div class='card' id='{c['id']}'><div class='in'>{inner}</div></div>")
    icons = "".join(f"<div class='ico' id='{e['id']}' style='left:0;top:0;width:{e['size']}px;height:{e['size']}px'>"
                    f"{icon_svg(e['name'], e['size'])}</div>" for e in tl["icons"])
    shots = "".join(f"<div class='photo' id='{e['id']}'><img src='{photos[int(e['id'][2:])]}'>"
                    f"<div class='ai'>{'Illustration' if ltr else 'صورة توضيحية'}</div></div>" for e in tl["shots"])
    look = LOOKS[tl.get("look", "night")]
    lineart_style = tl.get("style") == "lineart"
    palette = look["accents"] if lineart_style else ACCENTS
    accent = palette.get(spec.get("accent"), palette["orange"])
    art, tex = "", None
    if lineart_style:
        line = look["line"]
        gx0, gx1 = (tl["ground"]["x0"], tl["ground"]["x1"]) if tl.get("lcam") else (70, 1010)
        ground = (f"<path id='groundline' d='M{gx0},{GROUND_Y} L{gx1},{GROUND_Y}' pathLength='1' fill='none' "
                  f"stroke='{line}' stroke-width='6' stroke-linecap='round' opacity='.55' "
                  "stroke-dasharray='1 1' stroke-dashoffset='1'/>")
        items, crisp, labels = [], [], []
        for a in tl["art"]:
            if a["kind"] == "prop":
                items.append(f"<g id='{a['id']}' opacity='0'>"
                             f"{lineart.prop_svg(a['prop'], line, a['accent'] or accent, a['id'], fill=a.get('kit'))}</g>")
            elif a["kind"] == "icon":
                ic = ICONS[a["prop"]]
                crisp.append(f"<g id='{a['id']}' opacity='0'><svg x='{-ICON_PX // 2}' y='{-ICON_PX}' width='{ICON_PX}' "
                             f"height='{ICON_PX}' viewBox='0 0 {ic['w']} {ic['h']}' overflow='visible'>{ic['body']}</svg></g>")
            else:
                crisp.append(f"<g id='{a['id']}' opacity='0'>{search_svg(a, tl['look'], a['accent'] or accent)}</g>")
            if a.get("lab"):
                labels.append(label_svg(a, tl["look"]))
        items = "".join(items)
        crisp = "".join(crisp) + "".join(labels)
        far = ""
        if tl.get("lcam"):
            left = -len(spec["scenes"]) * STEP * PARALLAX - 400
            far = (f"<g id='far' opacity='{look['far_opacity']}' style='color:{line}'>"
                   f"{far_layer(look['far'], left, accent)}</g>")
        defs = tex_filter(look["texture"]) if look["texture"] else ""
        if tl.get("lcam"):
            defs += (f"<filter id='mb' filterUnits='userSpaceOnUse' x='-40' y='{TEX_Y0}' width='{W + 80}' "
                     f"height='{TEX_Y1 - TEX_Y0}'><feGaussianBlur id='mbx' stdDeviation='0 0'/></filter>")
        defs = f"<defs>{defs}</defs>" if defs else ""
        filt = " filter='url(#tex)'" if look["texture"] else ""
        art = (f"<svg id='art' width='{W}' height='{H}'>{defs}<g id='mbg'><g{filt}>{far}<g id='world'>{ground}{items}"
               f"</g></g><g id='worldc'>{crisp}</g></g></svg>")
        if look["texture"]:
            tex = texture_uri(look["texture"])
    mch = ""
    if tl.get("mcards"):
        bm = BASEMAP
        src = bm["file"].resolve().as_uri()
        uw, uh = bm["w"] / bm["pxu"], bm["h"] / bm["pxu"]
        for e in tl["mcards"]:
            arc = (f"<path class='mca' d='{e['arc']}' fill='none' stroke='#FFE15A' stroke-width='{8 / e['s']:.3f}' "
                   "stroke-linecap='round' pathLength='1' stroke-dasharray='1' stroke-dashoffset='1'/>"
                   if e["arc"] else "")
            svg_m = (f"<svg viewBox='{bm['x0']} {bm['y0']} {uw} {uh}' width='{bm['w']}' height='{bm['h']}'>"
                     f"<path d='{MAR['d']}' fill='rgba(32,170,64,.58)' stroke='rgba(150,255,150,.95)' stroke-width='3' "
                     f"vector-effect='non-scaling-stroke' stroke-linejoin='round'/>{arc}</svg>")
            pins_h = "".join(f"<div class='mc-pin'><div class='mc-tag'><span>{esc(p['name'])}</span>"
                             f"{icon_svg('flag-' + p['flag'], 36) if p.get('flag') else ''}</div>"
                             f"<div class='mc-dot'></div></div>" for p in e["pins"])
            chips_h = "".join(f"<div class='mc-chip'><span>{esc(ch['text'])}</span>"
                              f"{icon_svg(ch['icon'], 40) if ch.get('icon') else ''}</div>" for ch in e["chips"])
            mch += (f"<div class='mc' id='{e['id']}'><div class='mc-card'><div class='mc-map'><img src='{src}'>"
                    f"{svg_m}</div>{pins_h}{chips_h}</div><div class='mc-tape l'></div><div class='mc-tape r'></div></div>")
    bg = f" style=\"background-image:url('{tex}');background-size:cover\"" if tex else ""
    body_cls = tl.get("style", "map") + (f" look-{tl['look']}" if lineart_style and "look" in spec else "")
    pins = "".join(f"<div class='pin' id='{p['id']}'><div class='ring'></div><div class='dot'></div>"
                   f"<div class='lbl'>{esc(p['name'])}</div></div>" for p in tl["pins"])
    subs = "".join(f"<div class='sub' id='{s['id']}'><div class='in'>" +
                   "".join(f"<span class='w' id='{w['id']}'>{esc(w['text'])}</span>" for w in s["words"]) +
                   "</div></div>" for s in tl["subs"])
    o = spec.get("outro") or {}
    d_pts, d_title, d_footer, d_tag = ((["New trend every day", "Verified facts"], "Follow us",
                                        "Send it to someone who needs to know", "TRENDING TODAY") if ltr else
                                       (["ترند جديد كل نهار", "معلومة مأكدة"], "تابعنا",
                                        "صيفطها لشي واحد خاصو يعرف", "ترند اليوم"))
    pts = "".join(f"<li class='pop'><i></i><span>{esc(p)}</span></li>"
                  for p in (o.get("points") or d_pts))
    outro = (f"<div id='outro'{bg}><div class='b pop'>{esc(CFG['brand'])}</div>"
             f"<div class='tt pop'>{esc(o.get('title', d_title))}</div>"
             f"<div class='search pop'>{icon_svg('magnifying-glass-tilted-left', 64)}<span class='q' id='q'></span>"
             f"<span class='caret' id='caret'></span></div><ul>{pts}</ul>"
             f"<div class='f pop'>{esc(o.get('footer', d_footer))}</div></div>")
    head = (f"<div class='head'><div class='tag'>{esc(spec.get('tag', d_tag))}</div>"
            f"<div class='brand'>{esc(CFG['brand'])}</div></div>")
    js = (JS.replace("__TL__", json.dumps({k: v for k, v in tl.items() if k not in ("needed", "starts")},
                                          ensure_ascii=False))
          .replace("__W__", str(W)).replace("__FX__", str(FOCUS[0])).replace("__FY__", str(FOCUS[1])))
    if ltr:  # English reel: the name tags of the drawings read left to right too
        art = art.replace("direction='rtl'", "direction='ltr'")
    # the Arabic opening tag stays written out in full: agent/youtube/make_short.py looks for it
    html_open = "<html lang='en' dir='ltr'>" if ltr else "<html lang='ar' dir='rtl'>"
    return ("<!doctype html>" + html_open + "<head><meta charset='utf-8'>"
            f"<style>{font_css()}\n{CSS}\n{CSS2}\n{CSS3}\n{CSS4}{CSS_LTR if ltr else ''}</style></head><body class='{body_cls}' "
            f"style='--acc:{accent}'><div id='stage'{bg}>{svg}<div class='grain'></div>{shots}{art}{mch}"
            f"<svg id='arcs' width='{W}' height='{H}'></svg>{pins}<div class='vign'></div>"
            f"<div id='chrome'>{head}{''.join(cards)}{icons}{subs}<div class='handle'>{esc(CFG['handle'])}</div>"
            f"<div id='prog'><div id='progfill'></div></div></div>"
            f"{outro}</div><script>{js}</script></body></html>")


def render_video(html, total, out_mp4, audio_wav, cover_t, cover_path, crf=20):
    from playwright.sync_api import sync_playwright

    n = int(round(total * FPS))
    with tempfile.TemporaryDirectory() as tmp:
        hp = pathlib.Path(tmp) / "reel.html"
        hp.write_text(html, "utf-8")
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(FPS),
               "-i", "-", "-i", str(audio_wav), "-map", "0:v", "-map", "1:a", "-shortest",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p",
               "-profile:v", "high", "-level", "4.1", "-c:a", "aac", "-b:a", "160k",
               "-movflags", "+faststart", str(out_mp4)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            page.goto(hp.as_uri())
            page.evaluate("document.fonts.ready.then(() => true)")
            cover_i = int(round(cover_t * FPS))
            for i in range(n):
                page.evaluate(f"seek({i / FPS:.4f})")
                img = page.screenshot(type="jpeg", quality=92)
                proc.stdin.write(img)
                if i == cover_i:
                    cover_path.write_bytes(img)
            browser.close()
        proc.stdin.close()
        if proc.wait() != 0:
            sys.exit("ffmpeg failed")


def make_audio(tl, timing, voice_path, seed, out_wav):
    from sound import make_soundtrack

    cuts = list(tl["starts"]) + [tl["outro"]["start"]]
    durs = [max(0.5, b - a) for a, b in zip(cuts, cuts[1:])] + [tl["total"] - tl["outro"]["start"]]
    with tempfile.TemporaryDirectory() as tmp:
        bed = pathlib.Path(tmp) / "bed.wav"
        make_soundtrack(durs, bed, seed=seed, cta_index=len(durs) - 1)
        if voice_path is None:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(bed), "-af",
                            "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "44100", str(out_wav)], check=True)
            return
        ms = int(LEAD * 1000)
        fc = (f"[1:a]adelay={ms}|{ms},aformat=sample_rates=44100:channel_layouts=stereo,apad,asplit=2[v1][v2];"
              "[0:a]volume=0.55[bd];[bd][v1]sidechaincompress=threshold=0.015:ratio=10:attack=15:release=400[dk];"
              "[dk][v2]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(bed), "-i", str(voice_path),
                        "-filter_complex", fc, "-map", "[a]", "-ar", "44100", str(out_wav)], check=True)


def scene_images(folder, scenes):
    """{scene index: data URI} for the scenes whose "image" arrived as FOLDER/scene-0N.jpg|png|webp."""
    out = {}
    for i, sc in enumerate(scenes):
        if not sc.get("image"):
            continue
        for ext, mime in (("jpg", "image/jpeg"), ("jpeg", "image/jpeg"), ("png", "image/png"), ("webp", "image/webp")):
            f = folder / f"scene-{i + 1:02d}.{ext}"
            if f.exists():
                out[i] = f"data:{mime};base64," + base64.b64encode(f.read_bytes()).decode("ascii")
                break
        else:
            print(f"warning: no image for scene {i + 1}: the map is shown instead", file=sys.stderr)
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    preview = "--preview" in sys.argv
    if len(args) != 2:
        sys.exit(__doc__)
    spec = json.loads(pathlib.Path(args[0]).read_text("utf-8"))
    out = pathlib.Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    scenes = spec.get("scenes") or []
    if not 2 <= len(scenes) <= 10:
        sys.exit("A reel v2 needs 2 to 10 scenes.")
    timing, voice_path = load_timing(out, scenes, preview)
    photos = scene_images(out, scenes)
    tl = build(spec, timing, photos)
    html = page_html(spec, tl, photos)
    with tempfile.TemporaryDirectory() as tmp:
        wav = pathlib.Path(tmp) / "mix.wav"
        make_audio(tl, timing, voice_path, spec.get("seed"), wav)
        name = "preview.mp4" if voice_path is None else "reel.mp4"
        cover_t = float(spec.get("cover_ms", 1600)) / 1000
        crf = min(30, max(18, int(spec.get("crf", 20))))
        render_video(html, tl["total"], out / name, wav, cover_t, out / "cover.jpg", crf=crf)
    print(json.dumps({"video": str(out / name), "cover": str(out / "cover.jpg"), "seconds": tl["total"],
                      "voice": voice_path is not None, "subtitles": len(tl["subs"]),
                      "images": len(photos)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
