#!/usr/bin/env python3
"""Render a Short of the YouTube channel (one everyday problem, one easy solution).

Usage:  python3 agent/youtube/make_short.py agent/voice/lab/yt-<slug>   -> youtube/yt-<slug>/short.mp4

The folder holds spec.json, voice.mp3 and voice_timing.json (agent/render/voice.py send, then wait).
It is not under posts/, so the Instagram agent never takes it for one of its reels.
"""
import json
import pathlib
import runpy
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
RENDER = ROOT / "agent" / "render"
CHANNEL = "الحل ساهل"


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
    (tmp / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")

    sys.path.insert(0, str(RENDER))
    import common
    base = common.load_config
    common.load_config = lambda: {**base(), "brand": CHANNEL, "handle": CHANNEL}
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
