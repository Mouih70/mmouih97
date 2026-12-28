#!/usr/bin/env python3
"""Render a Short of the YouTube channel (one everyday problem, one easy solution).

Usage:  python3 agent/youtube/make_short.py agent/voice/lab/yt-<slug>   -> youtube/yt-<slug>/short.mp4

The folder holds spec.json, voice.mp3 and voice_timing.json (agent/render/voice.py send, then wait).
It is not under posts/, so the Instagram agent never takes it for one of its reels.

"lang": "en" in spec.json makes the English version (Mohammed, 28/12/2026: a few videos in English): left to
right, brand "Easy Fix", the channel's handle on screen, no search bar at the end. Without it: Arabic, as before.
"""
import json
import pathlib
import runpy
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
RENDER = ROOT / "agent" / "render"
CHANNEL = "الحل ساهل"
ENGLISH = {"brand": "Easy Fix", "handle": "@marketmall002"}
OUTRO_EN = {"title": "Follow for more", "points": ["One daily problem", "One easy fix"],
            "footer": "Send it to someone who needs it", "seconds": 2.0}
# English: each (text of reel2.py, replacement) must be found, so a change of reel2.py is noticed here
LTR = [
    ("<html lang='ar' dir='rtl'>", "<html lang='en' dir='ltr'>"),
    ("line-height:1.35;text-align:center;direction:rtl}}", "line-height:1.35;text-align:center;direction:ltr}}"),
    ("gap:22px;align-items:center;direction:rtl}}", "gap:22px;align-items:center;direction:ltr}}"),
    (".lineart .card .t.kin{direction:rtl;", ".lineart .card .t.kin{direction:ltr;"),
    ("background-position:100% var(--mpos)", "background-position:0% var(--mpos)"),
    ("#progfill{position:absolute;right:0;", "#progfill{position:absolute;left:0;"),
    (".lineart .sub .in{border-right-color:var(--acc);",
     "#outro .search{display:none!important}\n.lineart .sub .in{border-right:none;border-left:10px solid var(--acc);"),
    (".sub .w{{display:inline-block;margin:0 7px;", ".sub .w{{display:inline-block;margin:0 10px;"),
    # subtitles stop at the end of a sentence; its last word, alone, joins the words before it
    ("            if len(group) == 4 or sum(len(clean(x[\"text\"])) for x in group) >= 20:\n",
     "            stop = w['text'].rstrip()[-1:] in ('.', '?', '!')\n"
     "            if (stop and len(group) == 1 and chunks and chunks[-1][-1]['start'] >= seg['start'] - 0.05\n"
     "                    and chunks[-1][-1]['text'].rstrip()[-1:] not in ('.', '?', '!')\n"
     "                    and sum(len(clean(x['text'])) for x in chunks[-1] + group) <= 24):\n"
     "                chunks[-1].append(group[0])\n"
     "                group = []\n"
     "            elif stop or len(group) == 4 or sum(len(clean(x['text'])) for x in group) >= 20:\n"),
    ("text-anchor='middle' direction='rtl'>{esc(a.get('label')", "text-anchor='middle' direction='ltr'>{esc(a.get('label')"),
    ('ARABIC = re.compile(r"[', 'ARABIC = re.compile(r"[A-Za-z0-9'),  # titles come in word by word too
]


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    src = (ROOT / sys.argv[1]).resolve()
    if src.parent != ROOT / "agent" / "voice" / "lab" or not src.name.startswith("yt-"):
        sys.exit("expected a folder agent/voice/lab/yt-<slug>")
    for need in ("spec.json", "voice.mp3", "voice_timing.json"):
        if not (src / need).exists():
            sys.exit(f"{need} missing in {src.name}: it cannot become a Short")
    out = ROOT / "youtube" / src.name
    out.mkdir(parents=True, exist_ok=True)
    (out / "short.mp4").unlink(missing_ok=True)  # a failed render must not leave an old video behind
    tmp = pathlib.Path("/tmp/yt-short") / src.name
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    for f in src.iterdir():
        if f.name in ("voice.mp3", "voice.json", "voice_timing.json") or f.name.startswith("scene-"):
            shutil.copy(f, tmp / f.name)
    spec = json.loads((src / "spec.json").read_text(encoding="utf-8"))
    lang = spec.get("lang", "ar")
    if lang not in ("ar", "en"):
        sys.exit('"lang" must be "ar" or "en"')
    if lang == "en":
        spec["outro"] = {**OUTRO_EN, **(spec.get("outro") or {})}
        spec.setdefault("tag", "Problem solved")
        seen = json.dumps(spec, ensure_ascii=False)
        if any("\u0600" <= c <= "\u06ff" for c in seen):
            sys.exit("Arabic text left in an English spec.json")
    (tmp / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")

    sys.path.insert(0, str(RENDER))
    import common
    base = common.load_config
    common.load_config = lambda: {**base(), **(ENGLISH if lang == "en" else {"brand": CHANNEL, "handle": CHANNEL})}
    # YouTube only: a last word that would wrap the subtitle onto two lines (over the channel name)
    # is shown with the word before it instead. agent/render/reel2.py itself is not changed.
    code = (RENDER / "reel2.py").read_text(encoding="utf-8")
    old = "                chunks[-1].append(group[0])\n"
    if code.count(old) != 1:
        sys.exit("reel2.py changed: check the subtitle rule in make_short.py")
    new = ("                if sum(len(clean(x['text'])) for x in chunks[-1] + group) > 24 and len(chunks[-1]) > 2:\n"
           "                    group.insert(0, chunks[-1].pop())\n"
           "                    chunks.append(group)\n"
           "                else:\n"
           "                    chunks[-1].append(group[0])\n")
    for a, b in LTR if lang == "en" else []:
        if code.count(a) != 1:
            sys.exit(f"reel2.py changed: check the English rules in make_short.py ({a[:50]})")
        code = code.replace(a, b)
    script = tmp / "reel2_youtube.py"
    code = code.replace(old, new).replace("pathlib.Path(__file__).resolve().parent", f"pathlib.Path({str(RENDER)!r})")
    script.write_text(code, encoding="utf-8")
    sys.argv = [str(script), str(tmp / "spec.json"), str(tmp)]
    try:
        runpy.run_path(sys.argv[0], run_name="__main__")
    except SystemExit as e:
        if e.code:
            raise
    shutil.copy(tmp / "reel.mp4", out / "short.mp4")
    print(json.dumps({"short": str((out / "short.mp4").relative_to(ROOT))}))


if __name__ == "__main__":
    main()
