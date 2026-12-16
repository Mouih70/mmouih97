#!/usr/bin/env python3
"""Make the Trial versions of a reel: the same reel with another hook (playbook 2.10).

Mohammed, 16/12/2026, after a video on Instagram Trial Reels: "dir max dyal les reels lli ta9dr 3lihom".
One reel becomes up to 5: the normal post plus versions whose only difference is the hook (scene 1 and
the first line of the caption), published as Trial Reels so the page learns faster which hook holds people.

Usage (inside the repo):
  python3 agent/render/variants.py MAIN_FOLDER HOOKS.json [--allow-relative-dates]

HOOKS.json: a list of versions, each
  {"hook_model": "question",                     (playbook 2.5: resultat, impact, question, tahdir, ...)
   "caption": "first line of the caption",       (replaces line 1 of MAIN_FOLDER/caption.txt)
   "scene": {"say": "...", "title": "...", "pill": "...", "art": [...]},
                                                 (replaces these keys of scene 1; a key set to null is removed)
   "other_scenes": {"4": {"say": "..."}},        (optional, same for other scenes, numbered from 1)
   "caption_edits": [["old text", "new text"]]}  (optional, exact replacements in the other caption lines)
Voice, look, accent, seed, the other scenes and the outro stay the same, so the hook is the only
difference. Versions are written to MAIN_FOLDER-hN, N following the highest existing one (from 2),
with spec.json ("crf": 26 unless the main spec or the version sets one: smaller files for the public
repo) and caption.txt. A Trial is watched over several days, so relative dates (اليوم, غدا, الليلة,
البارح...) are refused in the texts of the version: write the date instead.
Prints one JSON line per version.
"""
import copy
import json
import pathlib
import re
import sys

RELATIVE = re.compile(r"(?<![\u0600-\u06FF])[وفبل]?(?:اليوم|ليوم|غدا|غدوة|الليلة|البارح|لبارح)(?![\u0600-\u06FF])")
INVISIBLE = re.compile("[\u200b-\u200f\u2060\ufeff]")
TEXT_KEYS = ("say", "title", "pill")
TRIAL_CRF = 26


def fail(msg: str):
    sys.exit(f"variants.py: {msg}")


def merge(scene: dict, changes: dict) -> dict:
    out = copy.deepcopy(scene)
    for key, value in (changes or {}).items():
        if value is None:
            out.pop(key, None)
        else:
            out[key] = copy.deepcopy(value)
    return out


def siblings(main: pathlib.Path):
    """Existing versions of the reel: [(N, folder)] for MAIN_FOLDER-hN."""
    pat = re.compile(re.escape(main.name) + r"-h(\d+)$")
    return sorted((int(m.group(1)), p) for p in main.parent.iterdir() if p.is_dir() and (m := pat.match(p.name)))


def next_index(main: pathlib.Path) -> int:
    return max([n for n, _ in siblings(main)] + [1]) + 1


def texts(spec: dict, caption: str):
    for i, sc in enumerate(spec.get("scenes") or [], 1):
        for key in TEXT_KEYS:
            if sc.get(key):
                yield f"scene {i} {key}", str(sc[key])
    for n, line in enumerate(caption.splitlines(), 1):
        yield f"caption line {n}", line


def make(main: pathlib.Path, hooks: list, allow_relative: bool):
    spec = json.loads((main / "spec.json").read_text("utf-8"))
    caption = (main / "caption.txt").read_text("utf-8")
    lines = caption.rstrip("\n").split("\n")
    scenes = spec.get("scenes") or []
    if not scenes:
        fail(f"{main}/spec.json has no scenes")
    if not isinstance(hooks, list) or not hooks:
        fail("HOOKS.json must be a non-empty list")
    built, seen = [], {str(scenes[0].get("say", "")).strip()}
    for _, folder in siblings(main):  # versions made by an earlier run
        try:
            seen.add(str(json.loads((folder / "spec.json").read_text("utf-8"))["scenes"][0].get("say", "")).strip())
        except (OSError, ValueError, KeyError, IndexError):
            pass
    for k, hook in enumerate(hooks, 1):
        if not isinstance(hook, dict):
            fail(f"version {k}: an object is expected")
        first = str(hook.get("caption") or "").strip()
        if not first:
            fail(f"version {k}: \"caption\" (first line of the caption) is missing")
        if not isinstance(hook.get("scene"), dict):
            fail(f"version {k}: \"scene\" (changes of scene 1) is missing")
        v = copy.deepcopy(spec)
        v["scenes"][0] = merge(scenes[0], hook["scene"])
        for num, changes in (hook.get("other_scenes") or {}).items():
            i = int(num) - 1
            if not 0 <= i < len(scenes):
                fail(f"version {k}: no scene {num}")
            v["scenes"][i] = merge(v["scenes"][i], changes)
        v["crf"] = int(hook.get("crf", spec.get("crf", TRIAL_CRF)))
        say = str(v["scenes"][0].get("say", "")).strip()
        if not say or not str(v["scenes"][0].get("title", "")).strip():
            fail(f"version {k}: scene 1 needs a \"say\" and a \"title\"")
        if say in seen:
            fail(f"version {k}: scene 1 says the same thing as the main reel or another version")
        seen.add(say)
        new_lines = [first] + lines[1:]
        rest = "\n".join(new_lines[1:])
        for old, new in hook.get("caption_edits") or []:
            if old not in rest:
                fail(f"version {k}: caption_edits text not found: {old[:40]}")
            rest = rest.replace(old, new)
        cap = first + ("\n" + rest if rest else "") + "\n"
        if len(cap) > 2200:
            fail(f"version {k}: caption longer than 2200 characters")
        problems = []
        for where, text in texts(v, cap):
            if "\u2014" in text:
                problems.append(f"{where}: long dash")
            if INVISIBLE.search(text):
                problems.append(f"{where}: invisible character")
            if not allow_relative and RELATIVE.search(text):
                problems.append(f"{where}: relative date \"{RELATIVE.search(text).group(0)}\" (write the date)")
        if problems:
            fail(f"version {k}: " + "; ".join(problems))
        built.append((hook, v, cap))

    start = next_index(main)
    for n, (hook, v, cap) in enumerate(built, start):
        out = main.parent / f"{main.name}-h{n}"
        out.mkdir()
        (out / "spec.json").write_text(json.dumps(v, ensure_ascii=False, indent=2) + "\n", "utf-8")
        (out / "caption.txt").write_text(cap, "utf-8")
        print(json.dumps({"folder": str(out), "hook_model": hook.get("hook_model"),
                          "hook": cap.split("\n", 1)[0], "crf": v["crf"]}, ensure_ascii=False))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        sys.exit(__doc__)
    main_folder = pathlib.Path(args[0]).resolve()
    hooks = json.loads(pathlib.Path(args[1]).read_text("utf-8"))
    make(main_folder, hooks, "--allow-relative-dates" in sys.argv)


if __name__ == "__main__":
    main()
