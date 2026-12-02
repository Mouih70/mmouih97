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
Writes FOLDER/reel.mp4 and FOLDER/cover.jpg (frame used as cover, see "cover_ms").
"""
import base64
import json
import math
import pathlib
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
function drawArt(t) {
  if (TL.ground) {
    const gl = document.getElementById('groundline');
    gl.setAttribute('stroke-dashoffset', (1 - easeOut(clamp((t - TL.ground.start)/.8, 0, 1))).toFixed(4));
    gl.style.opacity = t > TL.ground.end ? 0 : .55;
  }
  for (const a of TL.art) {
    const g = document.getElementById(a.id);
    if (t < a.start || t > a.end + .35) { g.setAttribute('opacity', 0); continue; }
    g.setAttribute('opacity', clamp((a.end + .35 - t)/.35, 0, 1));
    const lt = t - a.start;
    let tx = a.x, ty = a.y, sc = a.s, rot = 0;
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
    el.style.opacity = Math.min(a, b);
    el.style.transform = `translateY(${(1 - a)*60 - (1 - b)*20}px) scale(${.94 + .06*a})`;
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
    pins, arcs, cards, icons, needed, shots, art = [], [], [], [], [], [], []
    style = spec.get("style", "map")
    if style not in ("map", "lineart"):
        sys.exit('"style" must be "map" or "lineart"')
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
        if sc.get("title") or sc.get("stat"):
            st = None
            if sc.get("stat"):
                raw = str(sc["stat"].get("value", ""))
                m = re.fullmatch(r"(\D*)([\d,]+)(\D*)", raw)
                if m:
                    st = {"prefix": m.group(1), "value": int(m.group(2).replace(",", "")), "suffix": m.group(3)}
            cards.append({"id": f"card{i}", "start": card_start, "end": card_end, "stat": st,
                          "title": sc.get("title"), "statraw": (sc.get("stat") or {}).get("value"),
                          "label": (sc.get("stat") or {}).get("label"), "pill": sc.get("pill")})
        if style == "lineart":
            items = [a if isinstance(a, dict) else {"prop": a} for a in (sc.get("art") or [])][:5]
            row = ROWS.get(len(items), [])
            for k, it in enumerate(items):
                name = str(it.get("prop", ""))
                if name not in lineart.PROPS:
                    sys.exit(f"Unknown line-art prop '{name}' (see agent/render/lineart.py)")
                anim = it.get("anim", "draw")
                if anim not in ("draw", "pop", "fall", "slide"):
                    sys.exit(f"Unknown anim '{anim}'")
                art.append({"id": f"art{i}_{k}", "prop": name, "x": float(it.get("x", row[k])),
                            "y": float(it.get("y", GROUND_Y)), "s": float(it.get("s", 1.2)),
                            "flip": bool(it.get("flip", False)), "anim": anim, "loop": it.get("loop"),
                            "start": round(card_start + 0.15 + float(it.get("at", 0.25 * k)), 3), "end": card_end,
                            "dur": 0.8 if anim == "draw" else 0.3, "stagger": 0.12 if anim == "draw" else 0.03,
                            "cy": lineart.CENTER_Y.get(name, -150), "phase": round(k * 1.3, 2),
                            "accent": ACCENTS.get(it.get("accent"))})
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
    return {"cams": cams, "pins": pins, "arcs": arcs, "cards": cards, "icons": icons, "subs": subs,
            "shots": shots, "art": art, "style": style,
            "ground": {"start": -HOOK_PRE, "end": round(outro_start, 3)} if style == "lineart" else None,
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
            inner += f"<div class='t'>{rich(c['title'])}</div>"
        if c.get("statraw") is not None:
            num = esc(c["statraw"]) if not c.get("stat") else ""
            inner += f"<div class='stat' id='{c['id']}-n'>{num}</div>"
            if c.get("label"):
                inner += f"<div class='lab'>{rich(c['label'])}</div>"
        cards.append(f"<div class='card' id='{c['id']}'><div class='in'>{inner}</div></div>")
    icons = "".join(f"<div class='ico' id='{e['id']}' style='left:0;top:0;width:{e['size']}px;height:{e['size']}px'>"
                    f"{icon_svg(e['name'], e['size'])}</div>" for e in tl["icons"])
    shots = "".join(f"<div class='photo' id='{e['id']}'><img src='{photos[int(e['id'][2:])]}'>"
                    f"<div class='ai'>صورة توضيحية</div></div>" for e in tl["shots"])
    accent = ACCENTS.get(spec.get("accent"), THEME["orange"])
    art = ""
    if tl.get("style") == "lineart":
        art = (f"<svg id='art' width='{W}' height='{H}'><path id='groundline' d='M70,{GROUND_Y} L1010,{GROUND_Y}' "
               f"pathLength='1' fill='none' stroke='{LINE}' stroke-width='6' stroke-linecap='round' opacity='.55' "
               "stroke-dasharray='1 1' stroke-dashoffset='1'/>" +
               "".join(f"<g id='{a['id']}' opacity='0'>{lineart.prop_svg(a['prop'], LINE, a['accent'] or accent, a['id'])}</g>"
                       for a in tl["art"]) + "</svg>")
    pins = "".join(f"<div class='pin' id='{p['id']}'><div class='ring'></div><div class='dot'></div>"
                   f"<div class='lbl'>{esc(p['name'])}</div></div>" for p in tl["pins"])
    subs = "".join(f"<div class='sub' id='{s['id']}'><div class='in'>" +
                   "".join(f"<span class='w' id='{w['id']}'>{esc(w['text'])}</span>" for w in s["words"]) +
                   "</div></div>" for s in tl["subs"])
    o = spec.get("outro") or {}
    pts = "".join(f"<li class='pop'><i></i><span>{esc(p)}</span></li>"
                  for p in (o.get("points") or ["ترند جديد كل نهار", "معلومة مأكدة"]))
    outro = (f"<div id='outro'><div class='b pop'>{esc(CFG['brand'])}</div>"
             f"<div class='tt pop'>{esc(o.get('title', 'تابعنا'))}</div>"
             f"<div class='search pop'>{icon_svg('magnifying-glass-tilted-left', 64)}<span class='q' id='q'></span>"
             f"<span class='caret' id='caret'></span></div><ul>{pts}</ul>"
             f"<div class='f pop'>{esc(o.get('footer', 'صيفطها لشي واحد خاصو يعرف'))}</div></div>")
    head = (f"<div class='head'><div class='tag'>{esc(spec.get('tag', 'ترند اليوم'))}</div>"
            f"<div class='brand'>{esc(CFG['brand'])}</div></div>")
    js = (JS.replace("__TL__", json.dumps({k: v for k, v in tl.items() if k not in ("needed", "starts")},
                                          ensure_ascii=False))
          .replace("__W__", str(W)).replace("__FX__", str(FOCUS[0])).replace("__FY__", str(FOCUS[1])))
    return ("<!doctype html><html lang='ar' dir='rtl'><head><meta charset='utf-8'>"
            f"<style>{font_css()}\n{CSS}\n{CSS2}</style></head><body class='{tl.get('style', 'map')}' "
            f"style='--acc:{accent}'><div id='stage'>{svg}<div class='grain'></div>{shots}{art}"
            f"<svg id='arcs' width='{W}' height='{H}'></svg>{pins}<div class='vign'></div>"
            f"<div id='chrome'>{head}{''.join(cards)}{icons}{subs}<div class='handle'>{esc(CFG['handle'])}</div>"
            f"<div id='prog'><div id='progfill'></div></div></div>"
            f"{outro}</div><script>{js}</script></body></html>")


def render_video(html, total, out_mp4, audio_wav, cover_t, cover_path):
    from playwright.sync_api import sync_playwright

    n = int(round(total * FPS))
    with tempfile.TemporaryDirectory() as tmp:
        hp = pathlib.Path(tmp) / "reel.html"
        hp.write_text(html, "utf-8")
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(FPS),
               "-i", "-", "-i", str(audio_wav), "-map", "0:v", "-map", "1:a", "-shortest",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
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
        render_video(html, tl["total"], out / name, wav, cover_t, out / "cover.jpg")
    print(json.dumps({"video": str(out / name), "cover": str(out / "cover.jpg"), "seconds": tl["total"],
                      "voice": voice_path is not None, "subtitles": len(tl["subs"]),
                      "images": len(photos)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
