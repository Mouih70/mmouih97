#!/usr/bin/env python3
"""Voice lab (runs in GitHub Actions only): tries Google's Gemini text-to-speech on test sentences.
Not used for publishing.

For every agent/voice/lab/<name>/request.json with "engine": "gemini" whose result.json is missing
or was made from another version of request.json, writes next to it sample.wav and result.json
({"ok", "source_sha", "api", "model", "voice", "seconds"} or {"ok": false, "error"}).
The workflow .github/workflows/voice-lab.yml encodes sample.wav to sample.mp3 and commits the results.

Needs the repo secret GEMINI_API_KEY (Google AI Studio). The key is never printed or written.
Standard library only.

request.json:
  {"engine": "gemini", "model": "gemini-3.8-flash-tts", "voice": "Puck",
   "style": "energetic and upbeat ...", "text": "first sentence <short pause> second sentence", "nonce": 1}
"""
import base64
import hashlib
import io
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
import wave

REPO = pathlib.Path(__file__).resolve().parents[3]
LAB = REPO / "agent" / "voice" / "lab"
BASE = "https://generativelanguage.googleapis.com/v1beta"
MODELS = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts", "gemini-3.1-flash-tts-preview",
          "gemini-2.5-flash-preview-tts"]
KEY = os.environ.get("GEMINI_API_KEY", "").strip()
WORKING = {}  # api/model that answered with audio, reused for the next requests


def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clean(msg: str) -> str:
    return msg.replace(KEY, "***") if KEY else msg


def pending():
    for rq in sorted(LAB.glob("*/request.json")):
        try:
            spec = json.loads(rq.read_text("utf-8"))
        except ValueError:
            continue
        if spec.get("engine") not in ("gemini", "gemini-image"):
            continue
        h = sha(rq)
        res = rq.parent / "result.json"
        if res.exists():
            try:
                if json.loads(res.read_text("utf-8")).get("source_sha") == h:
                    continue
            except ValueError:
                pass
        yield rq, h, spec


def post(url: str, body: dict):
    req = urllib.request.Request(url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
    try:
        with urllib.request.urlopen(req, timeout=240) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, clean(err.read().decode("utf-8", errors="replace"))[:600]
    except (urllib.error.URLError, TimeoutError, ValueError) as err:
        return 0, clean(f"{type(err).__name__}: {err}")[:600]


def audio_items(obj):
    """All audio payloads of a response, in document order: (bytes, mime)."""
    out = []

    def walk(o):
        if isinstance(o, dict):
            mime = str(o.get("mime_type") or o.get("mimeType") or "")
            if isinstance(o.get("data"), str) and (o.get("type") == "audio" or mime.startswith("audio")):
                out.append((base64.b64decode(o["data"]), mime))
                return
            for key in ("inlineData", "inline_data"):
                inner = o.get(key)
                if isinstance(inner, dict) and isinstance(inner.get("data"), str):
                    out.append((base64.b64decode(inner["data"]),
                                str(inner.get("mimeType") or inner.get("mime_type") or "")))
                    return
            for value in o.values():
                walk(value)
        elif isinstance(o, list):
            for value in o:
                walk(value)

    walk(obj)
    return out


def body_interactions(model, text, voice, style):
    item = {"type": "text", "text": text}
    if style:
        item["annotations"] = [{"type": "speech_metadata", "style": style}]
    return {"model": model, "input": [{"type": "user_input", "content": [item]}],
            "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": voice}]}}


def body_generate(text, voice, style):
    text = re.sub(r"\s*<[^>]+>\s*", " ... ", text).strip()  # older models: no inline tags
    prompt = f"{style}:\n{text}" if style else text
    return {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}


def attempts(spec):
    first = spec.get("model") or MODELS[0]
    models = [first] + [m for m in MODELS if m != first]
    if WORKING:
        yield WORKING["api"], WORKING["model"]
    for api in ("interactions", "generateContent"):
        for model in models:
            if WORKING and (api, model) == (WORKING["api"], WORKING["model"]):
                continue
            yield api, model


def synthesize(spec):
    text, voice, style = spec["text"], spec.get("voice", "Puck"), spec.get("style", "")
    tried = []
    for api, model in attempts(spec):
        if api == "interactions":
            code, resp = post(f"{BASE}/interactions", body_interactions(model, text, voice, style))
        else:
            code, resp = post(f"{BASE}/models/{model}:generateContent", body_generate(text, voice, style))
        if code == 200 and isinstance(resp, dict):
            items = audio_items(resp)
            if items:
                WORKING.update(api=api, model=model)
                return items[-1], api, model, tried
            tried.append(f"{api}/{model}: 200 sans audio: {clean(json.dumps(resp)[:300])}")
            continue
        tried.append(f"{api}/{model}: HTTP {code}: {resp if isinstance(resp, str) else json.dumps(resp)[:300]}")
        if code in (401, 403, 429):  # bad key or quota: further calls would fail the same way
            break
    raise RuntimeError(" | ".join(tried)[:1500])


def to_wav(data: bytes, mime: str) -> bytes:
    if data[:4] == b"RIFF":
        return data
    found = re.search(r"rate=(\d+)", mime)
    rate = int(found.group(1)) if found else 24000  # Gemini TTS: 24 kHz mono 16-bit PCM
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data)
    return buf.getvalue()


def image_test(folder: pathlib.Path, h: str, spec: dict):
    """One image through the Interactions API (image models are paid-only on the Gemini API)."""
    body = {"model": spec.get("model", "gemini-nano-banana-2.1"),
            "input": [{"type": "text", "text": spec["prompt"]}],
            "response_format": {"type": "image", "mime_type": "image/jpeg",
                                "aspect_ratio": spec.get("aspect_ratio", "9:16"),
                                "image_size": spec.get("image_size", "1K")}}
    code, resp = post(f"{BASE}/interactions", body)
    if code != 200 or not isinstance(resp, dict):
        write_result(folder, {"ok": False, "source_sha": h, "model": body["model"],
                              "error": f"HTTP {code}: {resp if isinstance(resp, str) else json.dumps(resp)[:300]}"})
        return
    imgs = []

    def walk(o):
        if isinstance(o, dict):
            if o.get("type") == "image" and isinstance(o.get("data"), str):
                imgs.append((base64.b64decode(o["data"]), str(o.get("mime_type") or o.get("mimeType") or "")))
                return
            for value in o.values():
                walk(value)
        elif isinstance(o, list):
            for value in o:
                walk(value)

    walk(resp)
    if not imgs:
        write_result(folder, {"ok": False, "source_sha": h, "model": body["model"],
                              "error": "200 sans image: " + clean(json.dumps(resp)[:400])})
        return
    data, mime = imgs[-1]
    ext = "png" if data[:4] == b"\x89PNG" else "jpg"
    (folder / f"sample.{ext}").write_bytes(data)
    write_result(folder, {"ok": True, "source_sha": h, "model": body["model"], "mime": mime,
                          "bytes": len(data), "file": f"sample.{ext}"})


def write_result(folder: pathlib.Path, res: dict):
    (folder / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(json.dumps(res, ensure_ascii=False))


def main() -> int:
    jobs = list(pending())
    if not jobs:
        print("nothing to do")
        return 0
    for rq, h, spec in jobs:
        folder = rq.parent
        if "--fail" in sys.argv:
            write_result(folder, {"ok": False, "source_sha": h, "error": "the lab script crashed: see the Actions log"})
            continue
        if not KEY:
            write_result(folder, {"ok": False, "source_sha": h,
                                  "error": "GEMINI_API_KEY manquant : ajouter le secret du repo "
                                           "(Settings > Secrets and variables > Actions)"})
            continue
        if spec.get("engine") == "gemini-image":
            image_test(folder, h, spec)
            continue
        try:
            (data, mime), api, model, tried = synthesize(spec)
            wav_bytes = to_wav(data, mime)
            (folder / "sample.wav").write_bytes(wav_bytes)
            with wave.open(io.BytesIO(wav_bytes)) as w:
                seconds = round(w.getnframes() / w.getframerate(), 2)
            write_result(folder, {"ok": True, "source_sha": h, "api": api, "model": model,
                                  "voice": spec.get("voice"), "mime": mime, "seconds": seconds,
                                  "failed_attempts": tried})
        except Exception as exc:  # report through git
            write_result(folder, {"ok": False, "source_sha": h, "error": clean(f"{type(exc).__name__}: {exc}")[:1500]})
    return 0


if __name__ == "__main__":
    sys.exit(main())
