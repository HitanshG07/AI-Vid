"""Stage 0 - story lint (before any audio/render). Fails closed.
    python pipeline/stage0_story_lint.py stories/<dir>

Checks: author schema (bans time_range_sec / lip_sync_character_id), estimated duration vs format + 56.1-99.9 s
deadzone, max hold per shot (close-up 2.2 s, others 2.8 s; estimated from words at 3.4 w/s), multi-voice (>= 2
speakers, distinct voices per speaker), STILLPOINT/standalone separation, Jaccard <= 0.42 vs the last 30 stories,
cold open (shot 1 is a spoken line: voice at 0.00 s, no silent opener), pace_wpm >= 175.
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


def lint(story_dir, history_root=None):
    import jsonschema
    story_dir = Path(story_dir)
    story = json.loads((story_dir / "story.json").read_text(encoding="utf-8"))
    errs = []
    schema = json.loads((ROOT / "schema" / "story_author.schema.json").read_text(encoding="utf-8"))
    for e in jsonschema.Draft202012Validator(schema).iter_errors(story):
        errs.append(f"schema: {'/'.join(map(str, e.path))}: {e.message[:120]}")
    if errs:
        return errs
    total = sum(est_sec(s) for s in story["shots"])
    lo, hi = FORMATS[story["format"]]
    if DEADZONE[0] <= total <= DEADZONE[1]:
        errs.append(f"estimated {total:.1f}s is in the 56.1-99.9 s deadzone")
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
