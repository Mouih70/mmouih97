#!/usr/bin/env python3
"""Voice lab (runs in GitHub Actions only): tries the open-source Chatterbox multilingual TTS
(Resemble AI, MIT licence) on test sentences. Not used for publishing.

For every agent/voice/lab/<name>/request.json whose result.json is missing or was made from
another version of request.json, writes next to it sample.wav and result.json
({"ok", "source_sha", "seconds", "segments": [{"start", "end", "synth_s"}], ...} or {"ok": false, "error"}).
The workflow .github/workflows/voice-lab.yml encodes sample.wav to sample.mp3 and commits the results.

request.json:
  {"engine": "chatterbox", "language": "ar", "exaggeration": 0.7, "cfg_weight": 0.0,
   "temperature": 0.8, "pause_ms": 250, "segments": ["...", "..."], "nonce": 1}
"""
import hashlib
import json
import pathlib
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[3]
LAB = REPO / "agent" / "voice" / "lab"


def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pending():
    for rq in sorted(LAB.glob("*/request.json")):
        h = sha(rq)
        res = rq.parent / "result.json"
        if res.exists():
            try:
                if json.loads(res.read_text("utf-8")).get("source_sha") == h:
                    continue
            except ValueError:
                pass
        yield rq, h


def write_result(folder: pathlib.Path, res: dict):
    (folder / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(json.dumps(res, ensure_ascii=False))


def main() -> int:
    jobs = list(pending())
    if not jobs:
        print("nothing to do")
        return 0
    if "--fail" in sys.argv:  # called by the workflow when an earlier step failed
        for rq, h in jobs:
            write_result(rq.parent, {"ok": False, "source_sha": h, "error": "install or run failed: see the Actions log"})
        return 0

    import torch
    import torchaudio
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS

    torch.manual_seed(1234)
    t0 = time.time()
    model = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    load_s = round(time.time() - t0, 1)
    for rq, h in jobs:
        folder = rq.parent
        try:
            spec = json.loads(rq.read_text("utf-8"))
            gap = torch.zeros(1, int(model.sr * int(spec.get("pause_ms", 250)) / 1000))
            pieces, timing, pos, t1 = [], [], 0.0, time.time()
            for seg in spec["segments"]:
                ts = time.time()
                wav = model.generate(seg, language_id=spec.get("language", "ar"),
                                     exaggeration=float(spec.get("exaggeration", 0.5)),
                                     cfg_weight=float(spec.get("cfg_weight", 0.5)),
                                     temperature=float(spec.get("temperature", 0.8)))
                wav = wav.reshape(1, -1).float().cpu()
                dur = wav.shape[-1] / model.sr
                timing.append({"start": round(pos, 3), "end": round(pos + dur, 3), "synth_s": round(time.time() - ts, 1)})
                pieces += [wav, gap]
                pos += dur + gap.shape[-1] / model.sr
            audio = torch.cat(pieces[:-1], dim=-1)
            torchaudio.save(str(folder / "sample.wav"), audio, model.sr)
            write_result(folder, {"ok": True, "source_sha": h, "engine": "chatterbox-multilingual",
                                  "sr": model.sr, "seconds": round(audio.shape[-1] / model.sr, 2),
                                  "model_load_s": load_s, "synth_s": round(time.time() - t1, 1),
                                  "segments": timing})
        except Exception as exc:  # report through git
            write_result(folder, {"ok": False, "source_sha": h, "error": f"{type(exc).__name__}: {exc}"[:500]})
    return 0


if __name__ == "__main__":
    sys.exit(main())
