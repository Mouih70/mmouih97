#!/usr/bin/env python3
"""Voice-over of the reels (runs in GitHub Actions): Azure AI Speech or Gemini TTS.

voice.json with "engine": "gemini" goes to agent/voice/gemini_tts.py (Gemini voices, key
GEMINI_API_KEY); any other voice.json is read by Azure as below.

The agent's sandbox cannot reach Azure, so the workflow .github/workflows/voice.yml
runs this script on GitHub when a voice.json is pushed to the marketmall-media branch.

For every voice.json under posts/ and agent/voice/samples/ whose voice_timing.json
is missing or was made from another version of voice.json, it writes next to it:
  voice.mp3          the narration (48 kHz mono MP3)
  voice_timing.json  {"source_sha", "voice", "duration",
                      "segments": [{"start", "end"}], "words": [{"text", "start", "end"}]}
and removes voice_status.json. On failure it writes voice_status.json
{"ok": false, "source_sha", "error"} instead, so the agent sees the error with git.

voice.json:
  {"voice": "ar-MA-JamalNeural" | "ar-MA-MounaNeural",
   "rate": "+0%",            (optional, -20% .. +20%)
   "pause_ms": 250,          (optional, silence between segments, 0 .. 800)
   "segments": ["first sentence", "second sentence", ...]}

Env: AZURE_SPEECH_KEY, AZURE_SPEECH_REGION (GitHub repository secrets).
"""
import hashlib
import html
import json
import os
import pathlib
import re
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[2]
# Several Gemini voices in one run (the Trial versions of a reel, playbook 2.10, Mohammed 16/12/2026):
# wait this long between two Gemini requests so a per-minute quota is not hit.
GEMINI_GAP_S = 21
ROOTS = ["posts", "agent/voice/samples", "agent/voice/lab"]
VOICES = {"ar-MA-JamalNeural", "ar-MA-MounaNeural"}
MAX_SEGMENTS = 14
MAX_CHARS = 1500


def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pending():
    for root in ROOTS:
        base = REPO / root
        if not base.exists():
            continue
        for vj in sorted(base.glob("**/voice.json")):
            h = sha(vj)
            timing = vj.parent / "voice_timing.json"
            if timing.exists():
                try:
                    if json.loads(timing.read_text("utf-8")).get("source_sha") == h:
                        continue
                except ValueError:
                    pass
            status = vj.parent / "voice_status.json"
            if status.exists() and os.environ.get("VOICE_RETRY") != "1":
                try:
                    if json.loads(status.read_text("utf-8")).get("source_sha") == h:
                        continue  # same request already failed; edit voice.json to retry
                except ValueError:
                    pass
            yield vj, h


def build_ssml(spec: dict) -> str:
    voice = spec.get("voice")
    if voice not in VOICES:
        raise ValueError(f"voice must be one of {sorted(VOICES)}")
    rate = str(spec.get("rate", "+0%"))
    m = re.fullmatch(r"([+-]?)(\d{1,2})%", rate)
    if not m or int(m.group(2)) > 20:
        raise ValueError("rate must look like +5% or -10% (max 20%)")
    pause = int(spec.get("pause_ms", 250))
    if not 0 <= pause <= 800:
        raise ValueError("pause_ms must be between 0 and 800")
    segs = [str(s).strip() for s in spec.get("segments") or [] if str(s).strip()]
    if not 1 <= len(segs) <= MAX_SEGMENTS:
        raise ValueError(f"1 to {MAX_SEGMENTS} segments needed")
    if sum(len(s) for s in segs) > MAX_CHARS:
        raise ValueError(f"narration longer than {MAX_CHARS} characters")
    parts = []
    for i, seg in enumerate(segs):
        parts.append(f'<bookmark mark="seg{i}"/>{html.escape(seg, quote=False)}')
        if i < len(segs) - 1 and pause:
            parts.append(f'<break time="{pause}ms"/>')
    return (
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
        'xmlns:mstts="https://www.w3.org/2001/mstts" xml:lang="ar-MA">'
        f'<voice name="{voice}"><prosody rate="{rate}">{"".join(parts)}</prosody></voice></speak>'
    ), len(segs)


def synthesize(spec: dict, out_mp3: pathlib.Path) -> dict:
    import azure.cognitiveservices.speech as speechsdk

    key, region = os.environ.get("AZURE_SPEECH_KEY"), os.environ.get("AZURE_SPEECH_REGION")
    if not key or not region:
        raise RuntimeError("AZURE_SPEECH_KEY / AZURE_SPEECH_REGION manquants : ajouter les secrets du repo "
                           "(Settings > Secrets and variables > Actions)")
    ssml, n_segs = build_ssml(spec)
    cfg = speechsdk.SpeechConfig(subscription=key, region=region.strip())
    cfg.set_speech_synthesis_output_format(speechsdk.SpeechSynthesisOutputFormat.Audio48Khz192KBitRateMonoMp3)
    audio = speechsdk.audio.AudioOutputConfig(filename=str(out_mp3))
    synth = speechsdk.SpeechSynthesizer(speech_config=cfg, audio_config=audio)
    words, marks = [], {}

    def on_word(evt):
        if evt.boundary_type == speechsdk.SpeechSynthesisBoundaryType.Word:
            start = evt.audio_offset / 1e7
            words.append({"text": evt.text, "start": round(start, 3),
                          "end": round(start + evt.duration.total_seconds(), 3)})

    def on_mark(evt):
        marks[evt.text] = evt.audio_offset / 1e7

    synth.synthesis_word_boundary.connect(on_word)
    synth.bookmark_reached.connect(on_mark)
    result = synth.speak_ssml_async(ssml).get()
    if result.reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
        det = result.cancellation_details
        detail = f"{det.reason}: {det.error_details}" if det else str(result.reason)
        raise RuntimeError(f"Azure a refusé la synthèse ({detail})")
    try:
        duration = result.audio_duration.total_seconds()
    except Exception:  # older SDKs
        duration = (words[-1]["end"] + 0.3) if words else 0.0
    del synth  # flushes the MP3 file
    starts = [marks.get(f"seg{i}") for i in range(n_segs)]
    if starts and starts[0] is None:
        starts[0] = 0.0
    for i in range(1, n_segs):  # bookmark missing: fall back to the previous one
        if starts[i] is None:
            starts[i] = starts[i - 1]
    segments = [{"start": round(starts[i], 3),
                 "end": round(starts[i + 1] if i + 1 < n_segs else duration, 3)} for i in range(n_segs)]
    return {"voice": spec["voice"], "duration": round(duration, 3), "segments": segments, "words": words}


def main() -> int:
    failures = 0
    last_gemini = None
    for vj, h in pending():
        folder = vj.parent
        out_mp3, timing, status = folder / "voice.mp3", folder / "voice_timing.json", folder / "voice_status.json"
        rel = folder.relative_to(REPO).as_posix()
        try:
            spec = json.loads(vj.read_text("utf-8"))
            if spec.get("engine") == "gemini":
                from gemini_tts import synthesize as synthesize_gemini
                if last_gemini is not None:
                    pause = GEMINI_GAP_S - (time.monotonic() - last_gemini)
                    if pause > 0:
                        time.sleep(pause)
                try:
                    info = synthesize_gemini(spec, out_mp3)
                finally:
                    last_gemini = time.monotonic()
            else:
                info = synthesize(spec, out_mp3)
            if not out_mp3.exists() or out_mp3.stat().st_size < 1000:
                raise RuntimeError("fichier audio vide")
            info["source_sha"] = h
            timing.write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", "utf-8")
            status.unlink(missing_ok=True)
            print(f"OK {rel}: {info['duration']} s, {len(info['words'])} mots")
        except Exception as exc:  # report to the agent through git
            failures += 1
            for f in (out_mp3, timing):
                f.unlink(missing_ok=True)
            status.write_text(json.dumps({"ok": False, "source_sha": h, "error": str(exc)[:500]},
                                         ensure_ascii=False, indent=1) + "\n", "utf-8")
            print(f"ERREUR {rel}: {exc}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
