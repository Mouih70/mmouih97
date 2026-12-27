#!/usr/bin/env python3
"""YouTube version of a reel already made for Instagram (same voice, "subscribe" end card).

Usage:  python3 agent/youtube/make_short.py posts/<folder>      -> youtube/<folder>/short.mp4

Reuses spec.json, voice.mp3 and voice_timing.json of the post, so no new Gemini voice is spent.
The Instagram post, agent/config.json and the scripts of agent/render/ are not touched.
"""
import json
import pathlib
import runpy
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
RENDER = ROOT / "agent" / "render"
CHANNEL = "شنو واقع؟"
OUTRO = {"title": "اشترك ف القناة", "points": ["ترند جديد كل نهار", "معلومة مأكدة"], "seconds": 2.0}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    src = (ROOT / sys.argv[1]).resolve()
    if src.parent != ROOT / "posts":
        sys.exit("expected a folder of posts/")
    for need in ("spec.json", "voice.mp3", "voice_timing.json"):
        if not (src / need).exists():
            sys.exit(f"{need} missing in {src.name}: this post cannot become a Short")
    out = ROOT / "youtube" / src.name
    out.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path("/tmp/yt-short") / src.name
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    for f in src.iterdir():
        if f.name in ("voice.mp3", "voice.json", "voice_timing.json") or f.name.startswith("scene-"):
            shutil.copy(f, tmp / f.name)
    spec = json.loads((src / "spec.json").read_text(encoding="utf-8"))
    spec["outro"] = OUTRO
    (tmp / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")

    sys.path.insert(0, str(RENDER))
    import common
    base = common.load_config
    common.load_config = lambda: {**base(), "brand": CHANNEL, "handle": CHANNEL}
    sys.argv = [str(RENDER / "reel2.py"), str(tmp / "spec.json"), str(tmp)]
    try:
        runpy.run_path(sys.argv[0], run_name="__main__")
    except SystemExit as e:
        if e.code:
            raise
    shutil.copy(tmp / "reel.mp4", out / "short.mp4")
    print(json.dumps({"short": str((out / "short.mp4").relative_to(ROOT))}))


if __name__ == "__main__":
    main()
