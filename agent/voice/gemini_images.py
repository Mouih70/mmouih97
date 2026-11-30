#!/usr/bin/env python3
"""AI scene images for the reels with Gemini (runs in GitHub Actions, workflow voice.yml).

For every images.json under posts/ (and agent/voice/lab/) whose images_status.json is missing or
was made from another version of images.json, asks Gemini for one vertical illustration per scene
and writes next to it scene-01.jpg, scene-02.jpg, ... and images_status.json:
  {"ok": true|false, "source_sha", "model", "files": {"scene-01": "scene-01.jpg"}, "errors": {...},
   "error": "..."}
"ok" is true when at least one image arrived; the reel shows the map for the others.

images.json (written by agent/render/voice.py from the "image" prompts of spec.json):
  {"engine": "gemini", "model": "gemini-nano-banana-2.1", "aspect_ratio": "9:16", "image_size": "1K",
   "images": [{"file": "scene-01", "prompt": "what the scene shows"}], "nonce": 1764528000}

Every prompt gets the house style and the safety rules below appended, whatever the agent wrote:
illustrations only (never photo-realistic news "photos"), no real or recognizable people, no
children, no text, logos, flags or maps (the reel draws Morocco's map itself).
Image models are paid-only on the Gemini API: on the free tier the first call fails (HTTP 429)
and the script stops there, without retrying the other scenes.

Env: GEMINI_API_KEY (GitHub repository secret, never printed). Standard library only.
"""
import base64
import hashlib
import json
import os
import pathlib
import sys
import urllib.error
import urllib.request

REPO = pathlib.Path(__file__).resolve().parents[2]
ROOTS = ["posts", "agent/voice/lab"]
API = "https://generativelanguage.googleapis.com/v1beta/interactions"
HOUSE_STYLE = (
    "Vertical 9:16 stylized 3D editorial illustration (clearly an illustration, not a photo), vibrant warm "
    "colours with orange accents, cinematic lighting, simple bold shapes, calm space in the upper third. "
    "Strict rules: no real or recognizable people and no faces (people only as tiny anonymous silhouettes "
    "seen from behind), no children, no text, no letters, no numbers, no logos or brand marks, no flags, "
    "no maps or borders, no weapons, no violence, nothing gory or frightening."
)
MAX_IMAGES = 8


def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pending():
    for root in ROOTS:
        base = REPO / root
        if not base.exists():
            continue
        for ij in sorted(base.glob("**/images.json")):
            h = sha(ij)
            status = ij.parent / "images_status.json"
            if status.exists():
                try:
                    if json.loads(status.read_text("utf-8")).get("source_sha") == h:
                        continue
                except ValueError:
                    pass
            yield ij, h


def generate(model: str, prompt: str, aspect: str, size: str, key: str):
    body = {"model": model, "input": [{"type": "text", "text": f"{prompt}\n\n{HOUSE_STYLE}"}],
            "response_format": {"type": "image", "mime_type": "image/jpeg", "aspect_ratio": aspect,
                                "image_size": size}}
    req = urllib.request.Request(API, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        msg = err.read().decode("utf-8", errors="replace").replace(key, "***")[:300]
        raise RuntimeError(f"HTTP {err.code}: {msg}") from None
    found = []

    def walk(o):
        if isinstance(o, dict):
            if o.get("type") == "image" and isinstance(o.get("data"), str):
                found.append(base64.b64decode(o["data"]))
                return
            for value in o.values():
                walk(value)
        elif isinstance(o, list):
            for value in o:
                walk(value)

    walk(data)
    if not found:
        raise RuntimeError("pas d'image dans la réponse")
    img = found[-1]
    ext = "png" if img[:4] == b"\x89PNG" else "webp" if img[8:12] == b"WEBP" else "jpg"
    return img, ext


def main() -> int:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    failures = 0
    for ij, h in pending():
        folder = ij.parent
        status = folder / "images_status.json"
        res = {"ok": False, "source_sha": h, "files": {}, "errors": {}}
        try:
            spec = json.loads(ij.read_text("utf-8"))
            res["model"] = spec.get("model", "gemini-nano-banana-2.1")
            if not key:
                raise RuntimeError("GEMINI_API_KEY manquant : ajouter le secret du repo "
                                   "(Settings > Secrets and variables > Actions)")
            for item in (spec.get("images") or [])[:MAX_IMAGES]:
                name = str(item["file"])
                if not name.startswith("scene-") or "/" in name:
                    raise ValueError(f"bad file name {name!r}")
                try:
                    img, ext = generate(res["model"], str(item["prompt"]), spec.get("aspect_ratio", "9:16"),
                                        spec.get("image_size", "1K"), key)
                except RuntimeError as exc:
                    res["errors"][name] = str(exc)
                    if "HTTP 4" in str(exc):  # free tier, bad key, quota: the next calls would fail too
                        res["error"] = str(exc)
                        break
                    continue
                for old in folder.glob(f"{name}.*"):
                    old.unlink()
                (folder / f"{name}.{ext}").write_bytes(img)
                res["files"][name] = f"{name}.{ext}"
            res["ok"] = bool(res["files"])
        except Exception as exc:  # report to the agent through git
            res["error"] = str(exc)[:500]
        if not res["ok"]:
            failures += 1
        status.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", "utf-8")
        print(json.dumps({k: v for k, v in res.items() if k != "source_sha"}, ensure_ascii=False))
    return 0  # errors travel in images_status.json (a failed run would only spam e-mails)


if __name__ == "__main__":
    sys.exit(main())
