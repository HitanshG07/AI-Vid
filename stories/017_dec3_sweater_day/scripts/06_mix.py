"""Voice + ducked music bed + swell/shimmer on "exploded". No noise, no crackle."""

import json
import subprocess
from pathlib import Path

EP = Path(__file__).resolve().parents[1]
AUDIO = EP / "audio"
SFX = EP.parents[1] / "assets" / "sfx"  # no piano track exists here; roblox-story-bg.mp3 is the bed
timing = json.loads((AUDIO / "cuts.json").read_text())
duration = timing["duration_sec"]
words = json.loads((AUDIO / "words.json").read_text())
hit = next(w for w in words if w["word"].lower().strip(".,!?") == "exploded")
ms = round(hit["start"] * 1000)

def at(token):
    return round(next(w for w in words if w["word"].lower().strip(".,!?") == token)["start"] * 1000)


kiss_ms = round(int((AUDIO / "kiss_frame.txt").read_text()) / 24 * 1000)
# (file, onset ms, volume): owner-supplied one-shots in audio/, all REQUIRED (no synthesised noise, no fallbacks)
extra = [("sfx_scream.wav", at("screamed") - 50, 0.33), ("sfx_kiss.wav", kiss_ms, 0.9), ("sfx_applause.wav", at("cheered") - 100, 0.4)]
for name, _, _ in extra:
    if not (AUDIO / name).exists():
        raise SystemExit(f"required SFX missing: audio/{name}")
inputs = [str(AUDIO / "voice.mp3"), str(SFX / "roblox-story-bg.mp3"), str(SFX / "music_swell.wav"), str(SFX / "ignite_shimmer.wav")]
inputs += [str(AUDIO / n) for n, _, _ in extra]
parts = [
    "[0:a]asplit=2[voice][sc]",
    f"[1:a]volume=-22dB,afade=t=in:d=0.5,afade=t=out:st={duration - 1.5}:d=1.5[bed]",
    "[bed][sc]sidechaincompress=threshold=0.02:ratio=10:attack=15:release=450[duck]",
    f"[2:a]volume=0.15,adelay={ms}:all=1[swell]",
    f"[3:a]volume=0.20,adelay={ms}:all=1[shimmer]",
]
labels = ""
for k, (name, onset, vol) in enumerate(extra, start=4):
    parts.append(f"[{k}:a]volume={vol},adelay={max(0, onset)}:all=1[fx{k}]")
    labels += f"[fx{k}]"
graph = ";".join(parts) + f";[voice][duck][swell][shimmer]{labels}amix=inputs={4 + len(extra)}:duration=first:normalize=0,alimiter=limit=0.84:level=0:latency=1[mix]"
cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y"]
for i, f in enumerate(inputs):
    cmd += (["-stream_loop", "-1"] if i == 1 else []) + ["-i", f]
subprocess.run(cmd + ["-filter_complex", graph, "-map", "[mix]", "-t", str(duration), str(AUDIO / "review_mix.wav")], check=True)
