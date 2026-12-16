#!/usr/bin/env python3
"""Ask GitHub Actions for a reel's voice-over (and its AI scene images) and wait for them.

Usage (inside the repo, on the marketmall-media branch):
  python3 agent/render/voice.py send FOLDER [FOLDER ...]
                                                   write FOLDER/voice.json (+ FOLDER/images.json when scenes
                                                   have an "image" prompt) from FOLDER/spec.json, commit, push
                                                   (this starts the workflow); several folders (the Trial
                                                   versions of a reel, playbook 2.10) go in one commit and one
                                                   push, so one workflow run makes all their voices
  python3 agent/render/voice.py wait FOLDER [SEC]  pull until FOLDER/voice.mp3 + voice_timing.json arrive
                                                   (and images_status.json when images were asked; default
                                                   480 s); exit 2 on a voice error, exit 3 on timeout.
                                                   An image error does not fail the wait: the reel then
                                                   shows the map for those scenes.

spec.json (reel v2) gives the text: "voice" is one of VOICES below, optional "voice_style" (Gemini, how to
speak; "style" is the visual style of reel2.py, used here only when it is not "map" or "lineart"),
optional "rate" (Azure, e.g. "+5%"), and one "say" per scene. The workflow
.github/workflows/voice.yml runs agent/voice/azure_tts.py (Azure or Gemini TTS) and
agent/voice/gemini_images.py with the repo secrets (GEMINI_API_KEY, AZURE_SPEECH_KEY/REGION).
"""
import hashlib
import json
import pathlib
import sys
import time

from common import REPO_ROOT

VOICES = {  # name in spec.json -> (engine, voice id)
    "puck": ("gemini", "Puck"), "fenrir": ("gemini", "Fenrir"),            # men
    "zephyr": ("gemini", "Zephyr"), "laomedeia": ("gemini", "Laomedeia"),  # women
    "jamal": ("azure", "ar-MA-JamalNeural"), "mouna": ("azure", "ar-MA-MounaNeural"),
}
GEMINI_TTS_MODEL = "gemini-3.8-flash-tts"
GEMINI_STYLE = ("energetic, upbeat and fast-paced, like a young Moroccan social-media news presenter "
                "speaking Moroccan Darija")
IMAGE_MODEL = "gemini-nano-banana-2.1"
VISUAL_STYLES = ("map", "lineart")   # values of "style" that are reel2.py's visual style, not a way to speak


def speaking_style(spec: dict) -> str:
    """How Gemini should speak. Until 13/12/2026 the line-art reels sent "lineart" here by mistake."""
    st = spec.get("voice_style") or spec.get("style")
    return GEMINI_STYLE if not st or str(st) in VISUAL_STYLES else str(st)


def git(*args, check=True):
    import subprocess
    return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=check)


def voice_request(spec: dict) -> dict:
    name = str(spec.get("voice", "puck")).lower()
    if name not in VOICES:
        sys.exit(f'"voice" must be one of {sorted(VOICES)}')
    segs = [str(s.get("say", "")).strip() for s in spec.get("scenes") or []]
    if not segs or not all(segs):
        sys.exit('Every scene needs a "say" text for the voice-over.')
    engine, voice = VOICES[name]
    if engine == "gemini":
        return {"engine": "gemini", "model": spec.get("tts_model", GEMINI_TTS_MODEL), "voice": voice,
                "style": speaking_style(spec), "segments": segs, "nonce": int(time.time())}
    return {"voice": voice, "rate": spec.get("rate", "+0%"), "pause_ms": spec.get("pause_ms", 250),
            "segments": segs, "nonce": int(time.time())}


def images_request(spec: dict):
    items = []
    for i, sc in enumerate(spec.get("scenes") or []):
        prompt = sc.get("image")
        if isinstance(prompt, dict):
            prompt = prompt.get("prompt")
        if prompt and str(prompt).strip():
            items.append({"file": f"scene-{i + 1:02d}", "prompt": str(prompt).strip()})
    if not items:
        return None
    return {"engine": "gemini", "model": spec.get("image_model", IMAGE_MODEL), "aspect_ratio": "9:16",
            "image_size": "1K", "images": items, "nonce": int(time.time())}


def send(folders):
    if isinstance(folders, pathlib.Path):
        folders = [folders]
    files, sent = [], []
    for folder in folders:
        spec = json.loads((folder / "spec.json").read_text("utf-8"))
        rel = folder.resolve().relative_to(REPO_ROOT).as_posix()
        req = voice_request(spec)
        (folder / "voice.json").write_text(json.dumps(req, ensure_ascii=False, indent=1) + "\n", "utf-8")
        files.append(f"{rel}/voice.json")
        img = images_request(spec)
        if img:
            (folder / "images.json").write_text(json.dumps(img, ensure_ascii=False, indent=1) + "\n", "utf-8")
            files.append(f"{rel}/images.json")
        sent.append({"folder": rel, "voice": req["voice"], "segments": len(req["segments"]),
                     "images": len(img["images"]) if img else 0})
    git("add", *files)
    label = folders[0].name if len(folders) == 1 else f"{folders[0].name} (+{len(folders) - 1})"
    git("commit", "-q", "-m", f"voice: demande {label}", "--", *files)
    import subprocess
    check = subprocess.run([sys.executable, str(REPO_ROOT / "agent" / "security" / "check_secrets.py")], cwd=REPO_ROOT)
    if check.returncode != 0:  # security (Mohammed, 01/12/2026): nothing secret leaves for the public repo
        sys.exit("check_secrets.py a bloqué le push : rien n'est parti sur GitHub (voir ci-dessus).")
    branch = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    push = git("push", "-q", "origin", branch, check=False)
    if push.returncode != 0:
        sys.exit("git push failed: " + push.stderr.strip())
    if len(sent) == 1:
        print(json.dumps({"sent": files, "voice": sent[0]["voice"], "segments": sent[0]["segments"],
                          "images": sent[0]["images"]}, ensure_ascii=False))
    else:
        print(json.dumps({"sent": files, "folders": sent}, ensure_ascii=False))


def _remote_json(branch: str, path: str):
    shown = git("show", f"origin/{branch}:{path}", check=False)
    if shown.returncode != 0:
        return None
    try:
        return json.loads(shown.stdout)
    except ValueError:
        return None


def wait(folder: pathlib.Path, timeout: float):
    folder = folder.resolve()
    rel = folder.relative_to(REPO_ROOT).as_posix()
    want_voice = hashlib.sha256((folder / "voice.json").read_bytes()).hexdigest()
    want_img = (hashlib.sha256((folder / "images.json").read_bytes()).hexdigest()
                if (folder / "images.json").exists() else None)
    branch = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    deadline = time.time() + timeout
    voice_res, img_res = None, None
    while True:
        git("fetch", "-q", "origin", branch, check=False)
        if voice_res is None:
            for name in ("voice_timing.json", "voice_status.json"):
                info = _remote_json(branch, f"{rel}/{name}")
                if info and info.get("source_sha") == want_voice:
                    voice_res = (name, info)
                    break
        if want_img and img_res is None:
            info = _remote_json(branch, f"{rel}/images_status.json")
            if info and info.get("source_sha") == want_img:
                img_res = info
        if voice_res is not None and (not want_img or img_res is not None):
            break
        if time.time() > deadline:
            if voice_res is not None:  # the voice is there, the images are late: go on without them
                img_res = {"ok": False, "error": f"images: timeout after {int(timeout)} s"}
                break
            print(json.dumps({"ok": False, "error": f"timeout after {int(timeout)} s"}))
            return 3
        time.sleep(15)
    pull = git("pull", "-q", "--rebase", "--autostash", "origin", branch, check=False)
    if pull.returncode != 0:
        sys.exit("git pull failed: " + pull.stderr.strip())
    name, info = voice_res
    out = {"ok": name == "voice_timing.json"}
    if out["ok"]:
        out.update(duration=info.get("duration"), words=len(info.get("words", [])), voice=info.get("voice"))
    else:
        out["error"] = info.get("error")
    if want_img:
        out["images"] = {"ok": bool(img_res.get("ok")), "files": sorted((img_res.get("files") or {}).values()),
                         "error": img_res.get("error")}
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out["ok"] else 2


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("send", "wait"):
        sys.exit(__doc__)
    if sys.argv[1] == "send":
        send([pathlib.Path(a) for a in sys.argv[2:]])
    else:
        folder = pathlib.Path(sys.argv[2])
        sys.exit(wait(folder, float(sys.argv[3]) if len(sys.argv) > 3 else 480))


if __name__ == "__main__":
    main()
