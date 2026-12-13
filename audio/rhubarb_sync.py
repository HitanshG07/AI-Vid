"""Lip-sync cues per dialogue line: Rhubarb 1.14 with a 3-tier failsafe (run in venvs/audio_cpu).

    visemes_for(wav, text, fps=30) -> {"tier": 1|2|3, "cues": [[frame, "X".."H"], ...], "loud_x_frac": f}

Tier 1  rhubarb -r pocketSphinx with a slang-normalised dialog file (Roblox words spelled the way they sound).
Tier 2  if > 12% of loud frames come back as X (mouth closed while voice is loud): rhubarb -r phonetic.
Tier 3  if still > 12%: patch those loud-X frames from the DSP envelope (audio/lipsync_dsp.py) - screams, laughs.
Post:   -33 ms (1 frame) pre-roll, open shapes held >= 2 frames, A (M/B/P closure) snapped to >= 1 frame.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lipsync_dsp  # noqa: E402

RHUBARB = HERE.parent / "tools" / "rhubarb" / "rhubarb.exe"
LOUD_X_LIMIT = 0.12
OPEN = set("BCDEFGH")
# Roblox slang -> phonetic spelling Rhubarb's English recognizer can align
DIALOG_SLANG = {"robux": "robucks", "roblox": "robe locks", "obby": "obby", "noob": "newb", "afk": "a f k",
                "fps": "f p s", "lol": "lol", "oof": "oof", "op": "o p", "npc": "n p c", "gg": "g g", "brb": "b r b",
                "xp": "x p", "ui": "u i", "pvp": "p v p"}


def normalize_dialog(text):
    words = re.findall(r"[A-Za-z']+|\d+|[^\sA-Za-z\d]", text)
    out = [DIALOG_SLANG.get(w.lower(), w) for w in words]
    return re.sub(r"\s+([,.!?])", r"\1", " ".join(out))


def _rhubarb(wav, text, recognizer):
    with tempfile.TemporaryDirectory() as td:
        dlg = Path(td) / "dialog.txt"
        dlg.write_text(normalize_dialog(text), encoding="utf-8")
        r = subprocess.run([str(RHUBARB), "--consoleLevel", "Error", "-r", recognizer, "-f", "json", "--extendedShapes", "GHX",
                            "-d", str(dlg), str(wav)], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"rhubarb {recognizer} failed: {r.stderr[-400:]}")
        return json.loads(r.stdout)["mouthCues"]


def cues_to_frames(cues, n, fps):
    out = ["X"] * n
    for c in cues:
        a, b = int(round(c["start"] * fps)), int(round(c["end"] * fps))
        for f in range(max(a, 0), min(b, n)):
            out[f] = c["value"]
    return out


def loud_x_frac(frames, env):
    loud = env > 0.35
    if not loud.any():
        return 0.0
    return float(np.mean([frames[i] == "X" for i in np.flatnonzero(loud)]))


def dsp_patch(frames, rows):
    """Replace X on loud frames with a DSP-derived open shape (rows = lipsync_dsp [open, wide, round])."""
    out = list(frames)
    for i, (o, w, r) in enumerate(rows[:len(out)]):
        if out[i] == "X" and o > 0.35:
            out[i] = "F" if r > 0.55 else ("D" if o > 0.75 else ("C" if w > 0.5 else "B"))
    return out


def post(frames):
    f = frames[1:] + [frames[-1]] if frames else []                   # -33 ms: 1-frame pre-roll at 30 fps
    i = 0
    while i < len(f):                                                  # open shapes hold >= 2 frames
        if f[i] in OPEN and (i + 1 >= len(f) or f[i + 1] != f[i]):
            if i + 1 < len(f) and f[i + 1] not in ("A",):
                f[i + 1] = f[i]
            i += 2
        else:
            i += 1
    return f


def compress(frames):
    cues, prev = [], None
    for i, v in enumerate(frames):
        if v != prev:
            cues.append([i, v]); prev = v
    return cues


def visemes_for(wav, text, fps=30):
    rows = lipsync_dsp.mouth_frames(str(wav), fps=fps)
    n = len(rows)
    env = np.array([r[0] for r in rows]) if rows else np.zeros(0)
    tier, frames = 1, cues_to_frames(_rhubarb(wav, text, "pocketSphinx"), n, fps)
    frac = loud_x_frac(frames, env)
    if frac > LOUD_X_LIMIT:
        tier, frames = 2, cues_to_frames(_rhubarb(wav, text, "phonetic"), n, fps)
        frac = loud_x_frac(frames, env)
    if frac > LOUD_X_LIMIT:
        tier, frames = 3, dsp_patch(frames, rows)
        frac = loud_x_frac(frames, env)
    frames = post(frames)
    return {"tier": tier, "loud_x_frac": round(frac, 3), "frames": n, "cues": compress(frames)}


if __name__ == "__main__":
    assert normalize_dialog("I spent 500 Robux, lol!") == "I spent 500 robucks, lol!"
    assert post(["X", "D", "X", "X"]) == ["D", "D", "X", "X"]          # pre-roll + 2-frame hold
    assert post(["X", "X", "A", "X"]) == ["X", "A", "X", "X"]          # A keeps its 1 frame
    assert dsp_patch(["X", "X"], [[0.9, 0.2, 0.1], [0.1, 0, 0]]) == ["D", "X"]
    if len(sys.argv) > 2:
        print(json.dumps(visemes_for(sys.argv[1], sys.argv[2]))[:400])
    print("RHUBARB_SYNC_OK")
