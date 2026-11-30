#!/usr/bin/env python3
"""Ask GitHub Actions for a reel's voice-over (Azure, Moroccan voices) and wait for it.

Usage (inside the repo, on the marketmall-media branch):
  python3 agent/render/voice.py send FOLDER        write FOLDER/voice.json from FOLDER/spec.json,
                                                   commit it and push (this starts the workflow)
  python3 agent/render/voice.py wait FOLDER [SEC]  pull until FOLDER/voice.mp3 + voice_timing.json
                                                   arrive (default 480 s); exit 2 on an Azure error,
                                                   exit 3 on timeout

spec.json (reel v2) gives the text: "voice": "jamal" (man) or "mouna" (woman), optional "rate"
(e.g. "+5%"), and one "say" per scene. The workflow .github/workflows/voice.yml runs
agent/voice/azure_tts.py with the repo secrets AZURE_SPEECH_KEY / AZURE_SPEECH_REGION.
"""
import hashlib
import json
import pathlib
import subprocess
import sys
import time

from common import REPO_ROOT

VOICES = {"jamal": "ar-MA-JamalNeural", "mouna": "ar-MA-MounaNeural"}


def git(*args, check=True):
    return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=check)


def voice_request(spec: dict) -> dict:
    name = str(spec.get("voice", "jamal")).lower()
    if name not in VOICES:
        sys.exit(f'"voice" must be one of {sorted(VOICES)}')
    segs = [str(s.get("say", "")).strip() for s in spec.get("scenes") or []]
    if not segs or not all(segs):
        sys.exit('Every scene needs a "say" text for the voice-over.')
    return {"voice": VOICES[name], "rate": spec.get("rate", "+0%"), "pause_ms": spec.get("pause_ms", 250),
            "segments": segs, "nonce": int(time.time())}


def send(folder: pathlib.Path):
    spec = json.loads((folder / "spec.json").read_text("utf-8"))
    req = voice_request(spec)
    (folder / "voice.json").write_text(json.dumps(req, ensure_ascii=False, indent=1) + "\n", "utf-8")
    rel = folder.resolve().relative_to(REPO_ROOT).as_posix()
    git("add", f"{rel}/voice.json")
    git("commit", "-q", "-m", f"voice: demande {folder.name}", "--", f"{rel}/voice.json")
    branch = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    push = git("push", "-q", "origin", branch, check=False)
    if push.returncode != 0:
        sys.exit("git push failed: " + push.stderr.strip())
    print(json.dumps({"sent": f"{rel}/voice.json", "voice": req["voice"], "segments": len(req["segments"])},
                     ensure_ascii=False))


def wait(folder: pathlib.Path, timeout: float):
    folder = folder.resolve()
    rel = folder.relative_to(REPO_ROOT).as_posix()
    want = hashlib.sha256((folder / "voice.json").read_bytes()).hexdigest()
    branch = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    deadline = time.time() + timeout
    while True:
        git("fetch", "-q", "origin", branch, check=False)
        for name in ("voice_timing.json", "voice_status.json"):
            shown = git("show", f"origin/{branch}:{rel}/{name}", check=False)
            if shown.returncode != 0:
                continue
            try:
                info = json.loads(shown.stdout)
            except ValueError:
                continue
            if info.get("source_sha") != want:
                continue
            pull = git("pull", "-q", "--rebase", "--autostash", "origin", branch, check=False)
            if pull.returncode != 0:
                sys.exit("git pull failed: " + pull.stderr.strip())
            if name == "voice_timing.json":
                print(json.dumps({"ok": True, "duration": info.get("duration"), "words": len(info.get("words", []))}))
                return 0
            print(json.dumps({"ok": False, "error": info.get("error")}, ensure_ascii=False))
            return 2
        if time.time() > deadline:
            print(json.dumps({"ok": False, "error": f"timeout after {int(timeout)} s"}))
            return 3
        time.sleep(15)


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("send", "wait"):
        sys.exit(__doc__)
    folder = pathlib.Path(sys.argv[2])
    if sys.argv[1] == "send":
        send(folder)
    else:
        sys.exit(wait(folder, float(sys.argv[3]) if len(sys.argv) > 3 else 480))


if __name__ == "__main__":
    main()
