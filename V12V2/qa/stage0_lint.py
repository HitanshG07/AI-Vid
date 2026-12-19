"""Stage 0 lint (pure Python, any interpreter): V12 schema, duration band, zero mid-word cuts, hair allow/black
lists, 585x559 outfits, emotion names, narration-vs-gaze/face lexicon, master loudness (-14.0 LUFS, <= -1.0 dBTP).

  python V12V2/qa/stage0_lint.py <episode_dir> [--no-audio]
Writes <ep>/qa/stage0.json; exit 1 on any failure. Each failure names the layer that owns the fix.
"""
from __future__ import annotations

import json
import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine.camera_presets import PRESETS  # noqa: E402
from engine.faces import MAP as FACEMAP, family  # noqa: E402
from engine.schema_v12 import (ALLOWED_HAIR, BLACKLISTED_HAIR, GAZES, GRADES, MOVES, TRANSITIONS,  # noqa: E402
                               band_of, build_timeline,
                               load_json, load_words, mid_word_cuts, norm)

OUTFITS = ROOT.parent / "assets" / "outfits"
LEX = load_json(ROOT / "qa" / "lexicon.json")


def png_size(p: Path):
    with open(p, "rb") as f:
        head = f.read(24)
    return struct.unpack(">II", head[16:24])


def _states(shot, actor):
    """All (face, gaze) values the actor takes in this shot (start + events)."""
    a = shot.spec.get("actors", {}).get(actor, {})
    faces = [a.get("face")] if a.get("face") else []
    gazes = [a.get("gaze")] if a.get("gaze") else []
    for ev in shot.spec.get("events", []):
        if ev.get("actor") == actor:
            if "face" in ev:
                faces.append(ev["face"])
            if "gaze" in ev:
                gazes.append(ev["gaze"])
    return faces, gazes


def lint(ep: Path, audio=True) -> list:
    F = []
    fail = lambda layer, check, detail: F.append({"layer": layer, "check": check, "detail": detail})  # noqa: E731
    story = load_json(ep / "story.json")
    for k in ("episode_id", "narration", "set", "cast", "shots"):
        if k not in story:
            fail("story", "schema", f"missing key {k}")
    if F:
        return F
    words = load_words(ep / "audio" / "words.json")
    script = story["narration"].split()
    if [norm(w) for w in script] != [norm(w.text) for w in words]:
        fail("audio", "words_match_script", f"words.json has {len(words)} tokens vs script {len(script)}")
    # shots cover every word exactly once, in order
    nxt = 0
    for s in story["shots"]:
        a, b = s["words"]
        if a != nxt or b < a:
            fail("L1", "word_coverage", f"shot {s['id']} words {s['words']} (expected start {nxt})")
        nxt = b + 1
        if s.get("subject") != "world" and s.get("preset") not in PRESETS:
            fail("L1", "preset", f"shot {s['id']} preset {s.get('preset')}")
        if s.get("move", "static") not in MOVES:
            fail("L1", "move", f"shot {s['id']} move {s.get('move')}")
        if s.get("subject") == "world":
            if not (s.get("view") or ("pos" in s and "aim" in s)):
                fail("L1", "world_shot", f"shot {s['id']} subject world needs view or pos+aim")
        elif s.get("subject") not in story["cast"]:
            fail("L1", "subject", f"shot {s['id']} subject {s.get('subject')}")
        tr = s.get("transition_in")
        if tr and (tr.get("type") not in TRANSITIONS or not 2 <= int(tr.get("frames", 3)) <= 6):
            fail("L1", "transition", f"shot {s['id']} transition {tr} (flash_white/flash_black, 2-6 frames)")
        if s.get("grade", "none") not in GRADES:
            fail("L3", "grade", f"shot {s['id']} grade {s.get('grade')} not in {sorted(GRADES)}")
        if "fog" in s and not 0.0 <= float(s["fog"]) <= 0.08:
            fail("L3", "fog", f"shot {s['id']} fog density {s['fog']} outside 0-0.08")
        for name, act in s.get("actors", {}).items():
            if name not in story["cast"]:
                fail("L2", "actor", f"shot {s['id']} unknown actor {name}")
            g = act.get("gaze", "forward")
            if not (g in GAZES or (isinstance(g, str) and g.startswith("actor:") and g[6:] in story["cast"])):
                fail("L2", "gaze", f"shot {s['id']} {name} gaze {g}")
            if act.get("face") and act["face"] not in FACEMAP["faces"]:
                fail("L2", "face_name", f"shot {s['id']} {name} face {act['face']}")
        for ev in s.get("events", []):
            if not (a <= ev["word"] <= b):
                fail("L2", "event_word", f"shot {s['id']} event word {ev['word']} outside {s['words']}")
            if ev.get("face") and ev["face"] not in FACEMAP["faces"]:
                fail("L2", "face_name", f"shot {s['id']} event face {ev['face']}")
    statics = [s["id"] for s in story["shots"] if s.get("move") == "static"]
    if len(statics) > 1:
        fail("L1", "static_shots", f"{len(statics)} static shots {statics}; benchmark allows <= 1 per episode")
    if nxt != len(words):
        fail("L1", "word_coverage", f"shots end at word {nxt - 1}, words.json has {len(words)}")
    if F:
        return F
    tl = build_timeline(story, words)
    if not band_of(tl.duration):
        fail("L1", "duration_band", f"{tl.duration:.2f}s is outside 20-30 / 31-56 / 56.1-80 / 100-165 s")
    for sid, t, w in mid_word_cuts(tl):
        fail("L1", "mid_word_cut", f"shot {sid} cut at {t}s inside '{w}'")
    for s in tl.shots:
        if s.f1 - s.f0 < 15:
            fail("L1", "shot_too_short", f"shot {s.id} {s.f1 - s.f0 + 1} frames")
    for name, c in story["cast"].items():
        h = c.get("hair")
        if h in BLACKLISTED_HAIR or (h and h not in ALLOWED_HAIR):
            fail("L2", "hair", f"{name}: hair '{h}' is blacklisted / not allowed")
        if "gender" not in c:
            fail("L2", "gender", f"{name}: missing gender")
        for k in ("shirt", "pants"):
            if c.get(k):
                local_p = ep / "outfits" / c[k]
                p = local_p if local_p.exists() else OUTFITS / c[k]
                if not p.exists():
                    fail("L2", "outfit", f"{name}: {c[k]} missing")
                elif png_size(p) != (585, 559):
                    fail("L2", "outfit", f"{name}: {c[k]} is {png_size(p)}, not 585x559")
    # narration lexicon -> subject gaze / face
    for s in tl.shots:
        if s.spec["subject"] == "world":
            continue
        toks = {norm(w.text) for w in s.words}
        faces, gazes = _states(s, s.spec["subject"])
        fams = {family(f) for f in faces}
        for cue in LEX["cues"]:
            if not toks & set(cue["words"]):
                continue
            need = cue["need"]
            ok = True
            if "gaze" in need:
                ok = need["gaze"] in gazes
            if "face_family" in need:
                ok = need["face_family"] in fams
            if "face_family_not" in need:
                ok = need["face_family_not"] not in fams or len(fams) > 1
            if "face_family_any" in need:
                ok = bool(fams & set(need["face_family_any"]))
            if not ok:
                fail("L2", "gaze_emotion_lexicon",
                     f"shot {s.id} '{s.narration}' cue {sorted(toks & set(cue['words']))} needs {need} on "
                     f"{s.spec['subject']} (faces {faces}, gazes {gazes})")
    if audio:
        master = ep / story.get("audio", {}).get("master", "audio/master.wav")
        if not master.exists():
            fail("audio", "master_missing", str(master))
        else:
            m = measure(master)
            if abs(m["I"] + 14.0) > 0.5:
                fail("audio", "loudness", f"integrated {m['I']} LUFS (target -14.0 +-0.5)")
            if m["TP"] > -1.0:
                fail("audio", "true_peak", f"{m['TP']} dBTP > -1.0")
    return F


def measure(path) -> dict:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f",
                        "null", "-"], capture_output=True, text=True)
    s = r.stderr[r.stderr.rfind("Summary:"):]
    return {"I": float(re.search(r"I:\s+(-?[\d.]+) LUFS", s).group(1)),
            "TP": float(re.search(r"Peak:\s+(-?[\d.inf]+) dBFS", s).group(1))}


if __name__ == "__main__":
    ep = Path(sys.argv[1]).resolve()
    F = lint(ep, audio="--no-audio" not in sys.argv)
    (ep / "qa").mkdir(exist_ok=True)
    (ep / "qa" / "stage0.json").write_text(json.dumps({"pass": not F, "failures": F}, indent=1), encoding="utf-8")
    print("STAGE0", "PASS" if not F else f"FAIL ({len(F)})")
    for f in F:
        print("  ", f)
    sys.exit(1 if F else 0)
