#!/usr/bin/env python3
"""Gemini text-to-speech engine for the reels (runs in GitHub Actions, called by azure_tts.py).

voice.json (written by agent/render/voice.py):
  {"engine": "gemini", "model": "gemini-3.8-flash-tts", "voice": "Puck",
   "style": "energetic, upbeat ...", "segments": ["first scene text", "..."], "nonce": 1764528000}

One API call reads the whole narration (segments joined by a <short pause> tag): the delivery
stays natural and a reel spends one request. Gemini returns no timestamps, so the timing is
measured on the audio itself: the pause closest to where each segment should end (by text
length) becomes the segment boundary, and the words of a segment are spread over its speech by
length, each boundary snapped to the quietest 10 ms frame nearby. Precise enough for 4-word
karaoke subtitles.

Env: GEMINI_API_KEY (GitHub repository secret, never printed). Standard library + ffmpeg.
"""
import array
import base64
import io
import json
import os
import re
import subprocess
import urllib.error
import urllib.request
import wave

API = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODELS = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"]
VOICES = {"Zephyr", "Puck", "Charon", "Kore", "Fenrir", "Leda", "Orus", "Aoede", "Callirrhoe", "Autonoe",
          "Enceladus", "Iapetus", "Umbriel", "Algieba", "Despina", "Erinome", "Algenib", "Rasalgethi",
          "Laomedeia", "Achernar", "Alnilam", "Schedar", "Gacrux", "Pulcherrima", "Achird",
          "Zubenelgenubi", "Vindemiatrix", "Sadachbia", "Sadaltager", "Sulafat"}
DEFAULT_STYLE = ("energetic, upbeat and fast-paced, like a young Moroccan social-media news presenter "
                 "speaking Moroccan Darija")
MAX_SEGMENTS, MAX_CHARS = 14, 1500
PUNCT = re.compile(r"[،,.:;!؟?«»\"()…]+")
FRAME = 0.01  # analysis frame (s)


def _key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise RuntimeError("GEMINI_API_KEY manquant : ajouter le secret du repo "
                           "(Settings > Secrets and variables > Actions)")
    return key


def _call(model: str, text: str, voice: str, style: str, key: str) -> dict:
    item = {"type": "text", "text": text}
    if style:
        item["annotations"] = [{"type": "speech_metadata", "style": style}]
    body = {"model": model, "input": [{"type": "user_input", "content": [item]}],
            "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": voice}]}}
    req = urllib.request.Request(API, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=240) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        msg = err.read().decode("utf-8", errors="replace").replace(key, "***")[:400]
        raise RuntimeError(f"HTTP {err.code}: {msg}") from None


def _audio(resp: dict):
    """Last audio payload of the response: (bytes, mime)."""
    found = []

    def walk(o):
        if isinstance(o, dict):
            mime = str(o.get("mime_type") or o.get("mimeType") or "")
            if isinstance(o.get("data"), str) and (o.get("type") == "audio" or mime.startswith("audio")):
                found.append((base64.b64decode(o["data"]), mime))
                return
            for value in o.values():
                walk(value)
        elif isinstance(o, list):
            for value in o:
                walk(value)

    walk(resp)
    if not found:
        raise RuntimeError("Gemini n'a pas renvoyé d'audio")
    return found[-1]


def _pcm(data: bytes, mime: str):
    """(16-bit mono samples, rate) from a WAV file or headerless L16 PCM."""
    samples = array.array("h")
    if data[:4] == b"RIFF":
        with wave.open(io.BytesIO(data)) as w:
            rate, channels, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
            raw = w.readframes(w.getnframes())
        if width != 2:
            raise RuntimeError("audio Gemini inattendu (pas en 16 bits)")
        samples.frombytes(raw)
        if channels > 1:
            samples = array.array("h", samples[::channels])
        return samples, rate
    found = re.search(r"rate=(\d+)", mime)
    samples.frombytes(data[: len(data) // 2 * 2])
    return samples, int(found.group(1)) if found else 24000


def _energy(samples, rate):
    n = max(1, int(rate * FRAME))
    out = []
    for i in range(0, len(samples) - n + 1, n):
        chunk = samples[i:i + n]
        out.append((sum(v * v for v in chunk) / n) ** 0.5)
    return out


def _weight(text: str) -> float:
    return len(PUNCT.sub("", text).replace(" ", "")) + 1.5


def _pauses(silent, lo, hi, min_len):
    """Runs of silent frames of at least min_len frames, strictly inside [lo, hi)."""
    out, i = [], lo
    while i < hi:
        if silent[i]:
            j = i
            while j < hi and silent[j]:
                j += 1
            if j - i >= min_len and i > lo and j < hi:
                out.append((i, j))
            i = j
        else:
            i += 1
    return out


def _cuts(weights, lo, hi, pauses, tol=0.45):
    """Boundaries [lo, b1, ..., hi] splitting [lo, hi) into parts sized like weights; each inner
    boundary is the end of the pause nearest to where it should fall (longer pauses preferred),
    or the proportional position when no pause is close enough."""
    n = len(weights)
    if n <= 1:
        return [lo, hi]
    total, avg = sum(weights), (hi - lo) / n
    bounds, used, prev = [lo], set(), lo
    for k in range(1, n):
        target = lo + (hi - lo) * sum(weights[:k]) / total
        best, best_score = None, None
        for pi, (a, b) in enumerate(pauses):
            mid = (a + b) / 2
            if pi in used or mid <= prev + 5 or abs(mid - target) > tol * avg:
                continue
            score = abs(mid - target) / avg - 0.5 * min(1.0, (b - a) / 40)
            if best_score is None or score < best_score:
                best, best_score = pi, score
        if best is None:
            cut = int(round(max(target, prev + 5)))
        else:
            used.add(best)
            cut = pauses[best][1]
        cut = min(cut, hi - 1)
        bounds.append(cut)
        prev = cut
    bounds.append(hi)
    return bounds


PHRASE_END = tuple("،,.!؟?:;…")


def timing_from_audio(segments, samples, rate):
    """Segment and word timing measured on the audio: segments are split at the pauses between
    them, then each segment at the pauses after its commas, then words by length (each word
    boundary snapped to the quietest 10 ms frame within 80 ms)."""
    energy = _energy(samples, rate)
    nfr = len(energy)
    duration = len(samples) / rate
    loud = sorted(energy)[int(nfr * 0.9)] if nfr else 0.0
    thr = max(120.0, 0.07 * loud)
    silent = [e < thr for e in energy]
    speech = [i for i, s in enumerate(silent) if not s]
    if not speech:
        raise RuntimeError("audio Gemini silencieux")
    first, last = speech[0], speech[-1] + 1

    def onset(a, b):
        for f in range(a, b):
            if not silent[f]:
                return f
        return a

    def offset(a, b):
        for f in range(b - 1, a - 1, -1):
            if not silent[f]:
                return f + 1
        return b

    def snap(f, lo, hi):
        lo, hi = max(lo, f - 8), min(hi, f + 9)
        return min(range(lo, hi), key=lambda x: energy[x]) if hi > lo else f

    seg_b = _cuts([_weight(s) for s in segments], first, last, _pauses(silent, first, last, 12))
    seg_out, words = [], []
    for k, text in enumerate(segments):
        s0 = onset(seg_b[k], seg_b[k + 1])
        s1 = offset(s0, seg_b[k + 1])
        seg_out.append({"start": round(s0 * FRAME, 3)})
        phrases, cur = [], []
        for tok in text.split():
            cur.append(tok)
            if tok.endswith(PHRASE_END):
                phrases.append(cur)
                cur = []
        if cur:
            phrases.append(cur)
        ph_b = _cuts([_weight(" ".join(ph)) for ph in phrases], s0, s1, _pauses(silent, s0, s1, 8), tol=0.6)
        for j, toks in enumerate(phrases):
            p0 = onset(ph_b[j], ph_b[j + 1])
            p1 = max(offset(p0, ph_b[j + 1]), p0 + 5)
            tw = [_weight(t) for t in toks]
            edges, acc = [p0], 0.0
            for t in tw[:-1]:
                acc += t
                edges.append(snap(int(round(p0 + (p1 - p0) * acc / sum(tw))), p0 + 1, p1 - 1))
            edges.append(p1)
            for m, tok in enumerate(toks):
                a, b = edges[m], max(edges[m + 1], edges[m] + 5)
                words.append({"text": tok, "start": round(a * FRAME, 3), "end": round(b * FRAME - 0.02, 3)})
    for k in range(len(seg_out)):
        seg_out[k]["end"] = seg_out[k + 1]["start"] if k + 1 < len(seg_out) else round(duration, 3)
    return {"duration": round(duration, 3), "segments": seg_out, "words": words}


def synthesize(spec: dict, out_mp3) -> dict:
    key = _key()
    voice = spec.get("voice")
    if voice not in VOICES:
        raise ValueError(f"voice must be one of the Gemini voices ({', '.join(sorted(VOICES))})")
    segs = [str(s).strip() for s in spec.get("segments") or [] if str(s).strip()]
    if not 1 <= len(segs) <= MAX_SEGMENTS:
        raise ValueError(f"1 to {MAX_SEGMENTS} segments needed")
    if sum(len(s) for s in segs) > MAX_CHARS:
        raise ValueError(f"narration longer than {MAX_CHARS} characters")
    style = str(spec.get("style") or DEFAULT_STYLE)
    text = " <short pause> ".join(segs)
    first = spec.get("model") or MODELS[0]
    data = mime = model = None
    errors = []
    for candidate in [first] + [m for m in MODELS if m != first]:
        try:
            data, mime = _audio(_call(candidate, text, voice, style, key))
            model = candidate
            break
        except RuntimeError as exc:
            errors.append(f"{candidate}: {exc}")
            if "HTTP 404" not in str(exc):  # only an unknown model is worth another try
                break
    if data is None:
        raise RuntimeError("Gemini a refusé la synthèse (" + " | ".join(errors)[:600] + ")")
    samples, rate = _pcm(data, mime)
    info = timing_from_audio(segs, samples, rate)
    enc = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(rate), "-ac", "1",
                          "-i", "pipe:0", "-ar", "48000", "-b:a", "192k", str(out_mp3)],
                         input=samples.tobytes(), capture_output=True)
    if enc.returncode != 0:
        raise RuntimeError("ffmpeg: " + enc.stderr.decode(errors="replace")[:300])
    info.update(voice=f"gemini:{voice}", engine="gemini", model=model, timing="estimated")
    return info
