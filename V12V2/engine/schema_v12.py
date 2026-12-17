"""V12V2 story / words / timeline schema. Pure Python (no bpy): Stage 0, layers and tests all import it.

story.json shots are defined by WORD INDEXES, never seconds, so every cut is derived from words.json and can
never land mid-word. `build_timeline()` turns story + words into frozen Shot records (frames) that every layer reads.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

FPS = 30
BANDS = ((20.0, 30.0), (31.0, 56.0), (56.1, 80.0), (100.0, 165.0))
ALLOWED_HAIR = {"short_wavy_brown", "brown_bun", "vintage_50s_brown", "spiky_blonde", "blonde_a", "girl_long",
                "ponytail_black"}
BLACKLISTED_HAIR = {"messy_brown", "beanie_hat", "curly_hair_a"}
MOVES = {"static", "push_in", "pull_out", "dolly_left", "dolly_right", "crane_up", "pan_left", "pan_right",
         "tilt_up", "tilt_down", "handheld"}
TRANSITIONS = {"cut", "flash_white", "flash_black"}
GRADES = {"none", "sepia", "desat", "red_void", "cool_night", "warm_memory"}
GAZES = {"camera", "forward", "down", "up", "left", "right"}          # or "actor:<id>"
TAIL_SEC = 0.6                                                         # hold after the last word


def band_of(sec: float):
    return next((b for b in BANDS if b[0] <= sec <= b[1]), None)


@dataclass(frozen=True)
class Word:
    i: int
    text: str
    start: float
    end: float


@dataclass(frozen=True)
class Shot:
    id: int
    f0: int            # first frame (inclusive)
    f1: int            # last frame (inclusive); next shot starts at f1 + 1
    words: tuple       # Word records spoken in this shot
    spec: dict         # raw story.json shot dict

    @property
    def narration(self) -> str:
        return " ".join(w.text for w in self.words)

    @property
    def anim_end(self) -> int:
        """Animations must settle 1 frame before the next shot."""
        return self.f1 - 1


@dataclass(frozen=True)
class Timeline:
    fps: int
    total_frames: int
    shots: tuple
    words: tuple

    @property
    def duration(self) -> float:
        return self.total_frames / self.fps

    def shot_at(self, frame: int) -> Shot:
        return next(s for s in self.shots if s.f0 <= frame <= s.f1)


def load_json(p) -> dict | list:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def load_words(p) -> tuple:
    raw = load_json(p)
    raw = raw["words"] if isinstance(raw, dict) else raw
    return tuple(Word(i, w["word"].strip(), float(w["start"]), float(w["end"])) for i, w in enumerate(raw))


def _cut_time(prev: Word, nxt: Word) -> float:
    """Middle of the silence between two words (zero-length gap -> boundary)."""
    return (prev.end + nxt.start) / 2.0 if nxt.start > prev.end else nxt.start


def build_timeline(story: dict, words: tuple) -> Timeline:
    fps = int(story.get("fps", FPS))
    shots_spec = story["shots"]
    cuts = [0]
    for a, b in zip(shots_spec, shots_spec[1:]):
        t = _cut_time(words[a["words"][1]], words[b["words"][0]])
        cuts.append(int(round(t * fps)))
    total = int(round((words[-1].end + float(story.get("tail_sec", TAIL_SEC))) * fps))
    cuts.append(total)
    shots = tuple(
        Shot(int(s["id"]), cuts[k], cuts[k + 1] - 1, tuple(words[s["words"][0]: s["words"][1] + 1]), s)
        for k, s in enumerate(shots_spec))
    return Timeline(fps, total, shots, words)


_TOKEN = re.compile(r"[^a-z0-9']+")


def norm(word: str) -> str:
    return _TOKEN.sub("", word.lower())


def mid_word_cuts(tl: Timeline) -> list:
    """Cut frames whose time falls strictly inside a spoken word (half-frame tolerance)."""
    bad = []
    half = 0.5 / tl.fps
    for s in tl.shots[1:]:
        t = s.f0 / tl.fps
        for w in tl.words:
            if w.start + half < t < w.end - half:
                bad.append((s.id, round(t, 3), w.text))
    return bad
