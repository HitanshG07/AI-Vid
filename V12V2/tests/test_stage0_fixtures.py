"""Stage 0 must catch each injected failure, and pass the real showcase."""
import json
import shutil
from pathlib import Path

import pytest

import stage0_lint

SHOW = Path(__file__).resolve().parents[1] / "showcase" / "bus_stop_street"


@pytest.fixture
def ep(tmp_path):
    (tmp_path / "audio").mkdir()
    shutil.copy(SHOW / "story.json", tmp_path / "story.json")
    shutil.copy(SHOW / "audio" / "words.json", tmp_path / "audio" / "words.json")
    return tmp_path


def _edit(ep, fn, name="story.json"):
    p = ep / name if name == "story.json" else ep / "audio" / name
    d = json.loads(p.read_text(encoding="utf-8"))
    fn(d)
    p.write_text(json.dumps(d), encoding="utf-8")


def _checks(ep):
    return {f["check"] for f in stage0_lint.lint(ep, audio=False)}


def test_showcase_passes():
    assert stage0_lint.lint(SHOW, audio=False) == []


def test_blacklisted_hair(ep):
    _edit(ep, lambda s: s["cast"]["mia"].update(hair="messy_brown"))
    assert "hair" in _checks(ep)


def test_gaze_camera_on_floor_line(ep):
    def f(s):
        shot = next(x for x in s["shots"] if "floor" in " ".join(s["narration"].split()[x["words"][0]:x["words"][1] + 1]))
        for a in shot["actors"].values():
            a["gaze"] = "camera"
        shot["events"] = [e for e in shot.get("events", []) if "gaze" not in e]
    _edit(ep, f)
    assert "gaze_emotion_lexicon" in _checks(ep)


def test_happy_face_on_sad_line(ep):
    def f(s):
        shot = next(x for x in s["shots"] if "soaking" in " ".join(s["narration"].split()[x["words"][0]:x["words"][1] + 1]))
        shot["actors"][shot["subject"]]["face"] = "big_smile"
    _edit(ep, f)
    assert "gaze_emotion_lexicon" in _checks(ep)


def test_overlapping_word_ranges(ep):
    _edit(ep, lambda s: s["shots"][1].update(words=[s["shots"][1]["words"][0] - 1, s["shots"][1]["words"][1]]))
    assert "word_coverage" in _checks(ep)


def test_too_short_duration(ep):
    def f(w):
        for x in w["words"]:
            x["start"], x["end"] = x["start"] * 0.5, x["end"] * 0.5
    _edit(ep, f, "words.json")
    assert "duration_band" in _checks(ep)


def test_unknown_face_name(ep):
    _edit(ep, lambda s: next(x for x in s["shots"] if "mia" in x.get("actors", {}))["actors"]["mia"].update(
        face="ecstatic_rainbow"))
    assert "face_name" in _checks(ep)


def test_two_static_shots(ep):
    def f(s):
        s["shots"][1]["move"] = "static"
        s["shots"][2]["move"] = "static"
    _edit(ep, f)
    assert "static_shots" in _checks(ep)


def test_world_shot_needs_view(ep):
    _edit(ep, lambda s: [s["shots"][0].pop(k, None) for k in ("view", "pos", "aim")])
    assert "world_shot" in _checks(ep)


def test_bad_transition_and_grade(ep):
    def f(s):
        s["shots"][2]["transition_in"] = {"type": "flash_white", "frames": 12}
        s["shots"][3]["grade"] = "rainbow"
    _edit(ep, f)
    assert {"transition", "grade"} <= _checks(ep)
