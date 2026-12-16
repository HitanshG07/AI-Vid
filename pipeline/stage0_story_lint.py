"""Stage 0 - story lint (before any audio/render). Fails closed.
    python pipeline/stage0_story_lint.py stories/<dir>

Checks: author schema (bans time_range_sec / lip_sync_character_id), estimated duration vs format + 80.1-99.9 s
deadzone, max hold per shot (close-up 2.2 s, others 2.8 s; estimated from words at 3.4 w/s), multi-voice (>= 2
speakers, distinct voices per speaker), STILLPOINT/standalone separation, Jaccard <= 0.42 vs the last 30 stories,
cold open (shot 1 is a spoken line: voice at 0.00 s, no silent opener), pace_wpm >= 175.
V11.1 stories (pipeline_version "V11.x") use lint_v11 + schema/story_v11.schema.json instead (run with
venvs/audio_cpu python: it has jsonschema).
Writes qa/stage0.json (pass/errors + story.json sha256) - the receipt hashes it.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine.story_compiler import DEADZONE, FORMATS  # noqa: E402

MAX_HOLD = {"close_up": 2.2, "insert": 2.2}
DEFAULT_HOLD = 2.8
WPS = 3.4
JACCARD_MAX = 0.42


def words(story):
    txt = " ".join([story.get("title", ""), story.get("logline", "")] + [s.get("line", "") for s in story["shots"]])
    return {w for w in re.findall(r"[a-z']+", txt.lower()) if len(w) > 3}


def est_sec(shot):
    if shot.get("line"):
        return len(shot["line"].split()) / WPS + 0.15
    return shot.get("hold_sec", 1.0)


HAIR_BLACKLIST = {"messy_brown", "beanie_hat", "curly_hair_a"}


def _v11_words(story):
    txt = " ".join([story.get("title", "")] + [s.get("narration", "") for s in story["shots"]])
    return {w for w in re.findall(r"[a-z']+", txt.lower()) if len(w) > 3}


def lint_v11(story_dir, story, history_root=None):
    """V11.1 glTF-Native stories (pipeline_version V11.x): schema, format band, contiguous word-locked frames,
    zero mid-word cuts, assets present, cast hair not blacklisted, Jaccard vs recent stories."""
    import jsonschema
    errs = []
    schema = json.loads((ROOT / "schema" / "story_v11.schema.json").read_text(encoding="utf-8"))
    for e in jsonschema.Draft202012Validator(schema).iter_errors(story):
        errs.append(f"schema: {'/'.join(map(str, e.path))}: {e.message[:120]}")
    if errs:
        return errs
    fps, dur, total = story["fps"], float(story["duration_sec"]), int(story["total_frames"])
    if DEADZONE[0] <= dur <= DEADZONE[1]:
        errs.append(f"duration {dur:.2f}s is in the {DEADZONE[0]}-{DEADZONE[1]} s deadzone")
    elif not any(lo <= dur <= hi for lo, hi in FORMATS.values()):
        errs.append(f"duration {dur:.2f}s fits no format band {FORMATS}")
    if story.get("format") and not (FORMATS[story["format"]][0] <= dur <= FORMATS[story["format"]][1]):
        errs.append(f"format {story['format']} does not contain {dur:.2f}s")
    if abs(total - round(dur * fps)) > 1:
        errs.append(f"total_frames {total} != duration*fps {round(dur * fps)}")
    shots = story["shots"]
    if [s["shot_id"] for s in shots] != list(range(1, len(shots) + 1)):
        errs.append("shot_id must run 1..N in order")
    if shots[0]["start_frame"] != 0:
        errs.append("shot 1 must start at frame 0")
    for prev, cur in zip(shots, shots[1:]):
        if cur["start_frame"] != prev["end_frame"]:
            errs.append(f"shot {cur['shot_id']}: start {cur['start_frame']} != previous end {prev['end_frame']} (gap/overlap)")
    if shots[-1]["end_frame"] != total:
        errs.append(f"last shot ends at {shots[-1]['end_frame']} != total_frames {total}")
    for s in shots:
        if s["end_frame"] <= s["start_frame"]:
            errs.append(f"shot {s['shot_id']}: empty frame range")
    wpath = story_dir / "words.json"
    if not wpath.exists():
        errs.append("words.json missing (cuts cannot be word-locked)")
    else:
        wl = json.loads(wpath.read_text(encoding="utf-8")).get("words", [])
        for s in shots[1:]:
            cut = s["start_frame"]
            for w in wl:
                if w["start"] * fps + 1 < cut < w["end"] * fps - 1:
                    errs.append(f"shot {s['shot_id']}: cut at frame {cut} is mid-word '{w['word']}'")
                    break
    for rel in [story["audio"]["vo"], story["audio"]["master_mix"], story["captions"]] +                ([story["audio"]["bgm"]] if story["audio"].get("bgm") else []):
        if not (story_dir / rel).exists():
            errs.append(f"missing {rel}")
    for cid, c in story["cast"].items():
        if c["hair"] in HAIR_BLACKLIST:
            errs.append(f"cast {cid}: hair {c['hair']} is blacklisted")
        elif not (ROOT / "assets" / "hair" / f"{c['hair']}.glb").exists():
            errs.append(f"cast {cid}: hair assets/hair/{c['hair']}.glb missing")
        if not (ROOT / c["face_atlas"]).exists():
            errs.append(f"cast {cid}: face atlas {c['face_atlas']} missing")
    for s in shots:
        for cid, act in s["cast_actions"].items():
            if cid not in story["cast"]:
                errs.append(f"shot {s['shot_id']}: {cid} not in cast")
            elif not act.get("face"):
                errs.append(f"shot {s['shot_id']}: {cid} has no face")
    mine = _v11_words(story)
    hist = sorted(Path(history_root or ROOT / "stories").glob("*/story.json"))
    for h in [h for h in hist if h.parent.resolve() != Path(story_dir).resolve()][-30:]:
        other = json.loads(h.read_text(encoding="utf-8"))
        if "shots" not in other:
            continue
        ow = _v11_words(other) if str(other.get("pipeline_version", "")).startswith("V11") else words(other)
        j = len(mine & ow) / max(1, len(mine | ow))
        if j > JACCARD_MAX:
            errs.append(f"jaccard {j:.2f} > {JACCARD_MAX} vs {h.parent.name}")
    return errs


def lint(story_dir, history_root=None):
    import jsonschema
    story_dir = Path(story_dir)
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    if str(story.get("pipeline_version", "")).startswith("V11"):
        return lint_v11(story_dir, story, history_root)
    errs = []
    schema = json.loads((ROOT / "schema" / "story_author.schema.json").read_text(encoding="utf-8"))
    for e in jsonschema.Draft202012Validator(schema).iter_errors(story):
        errs.append(f"schema: {'/'.join(map(str, e.path))}: {e.message[:120]}")
    if errs:
        return errs
    total = sum(est_sec(s) for s in story["shots"])
    lo, hi = FORMATS[story["format"]]
    if DEADZONE[0] <= total <= DEADZONE[1]:
        errs.append(f"estimated {total:.1f}s is in the {DEADZONE[0]}-{DEADZONE[1]} s deadzone")
    elif not (lo - 3 <= total <= hi + 3):
        errs.append(f"estimated {total:.1f}s far outside {story['format']} [{lo},{hi}]")
    for i, s in enumerate(story["shots"], 1):
        lim = MAX_HOLD.get(s["shot"], DEFAULT_HOLD)
        if est_sec(s) > lim + 0.4:                       # estimate tolerance; the compiler re-checks real durations
            errs.append(f"shot {i}: ~{est_sec(s):.1f}s exceeds {s['shot']} max hold {lim}s - split the line")
        if s.get("speaker") and s["speaker"] not in story["cast"]:
            errs.append(f"shot {i}: speaker {s['speaker']} not in cast")
    if not (story["shots"][0].get("speaker") and story["shots"][0].get("line")):
        errs.append("cold open: shot 1 must be a spoken line (voice at 0.00 s, no silent opening shot)")
    if story.get("pace_wpm", 0) < 175:
        errs.append(f"pace_wpm {story.get('pace_wpm')} < 175 (viral pacing target missing)")
    speakers = {s["speaker"] for s in story["shots"] if s.get("speaker")}
    if len(speakers) < 2:
        errs.append("multi-voice: need >= 2 speakers")
    voices = [story["cast"][s]["voice"] for s in speakers]
    if len(set(voices)) != len(voices):
        errs.append(f"multi-voice: speakers share a voice {voices}")
    mine = words(story)
    hist = sorted(Path(history_root or ROOT / "stories").glob("*/story.json"))
    hist = [h for h in hist if h.parent.resolve() != story_dir.resolve()][-30:]
    for h in hist:
        other = json.loads(h.read_text(encoding="utf-8"))
        if "shots" not in other:
            continue
        if other.get("series", "standalone") != story["series"]:
            continue
        ow = words(other)
        j = len(mine & ow) / max(1, len(mine | ow))
        if j > JACCARD_MAX:
            errs.append(f"jaccard {j:.2f} > {JACCARD_MAX} vs {h.parent.name}")
    return errs


def main(story_dir):
    errs = lint(story_dir)
    d = Path(story_dir)
    (d / "qa").mkdir(exist_ok=True)
    (d / "qa" / "stage0.json").write_text(json.dumps({
        "pass": not errs, "errors": errs,
        "story_sha256": hashlib.sha256((d / "story.json").read_bytes()).hexdigest()}, indent=1), encoding="utf-8")
    for e in errs:
        print("STAGE0_FAIL", e)
    if errs:
        sys.exit(1)
    print("STAGE0_PASS")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        main(sys.argv[1])
    else:
        import shutil
        import tempfile
        src = ROOT / "stories" / "ep020_campus_chaos" / "story.json"
        with tempfile.TemporaryDirectory() as td:
            d = Path(td) / "stories" / "ep998_x"; d.mkdir(parents=True)
            shutil.copy(src, d / "story.json")
            assert lint(d, Path(td) / "stories") == [], lint(d, Path(td) / "stories")
            dup = Path(td) / "stories" / "ep997_dup"; dup.mkdir(); shutil.copy(src, dup / "story.json")
            assert any("jaccard" in e for e in lint(d, Path(td) / "stories"))
            s = json.loads(src.read_text()); s["shots"][1]["time_range_sec"] = [0, 1]
            (d / "story.json").write_text(json.dumps(s))
            assert any("schema" in e for e in lint(d, Path(td) / "stories"))
            s = json.loads(src.read_text()); s["shots"].insert(0, {"shot": "wide_establishing", "hold_sec": 1.0})
            (d / "story.json").write_text(json.dumps(s))
            assert any("cold open" in e for e in lint(d, Path(td) / "stories"))
            s = json.loads(src.read_text()); s["cast"]["Juno"]["voice"] = s["cast"]["Max"]["voice"]
            (d / "story.json").write_text(json.dumps(s)); shutil.rmtree(dup)
            assert any("share a voice" in e for e in lint(d, Path(td) / "stories"))
        print("STAGE0_SELFTEST_OK")
