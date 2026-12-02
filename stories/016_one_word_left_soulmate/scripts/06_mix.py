"""Create the dialogue, music and reveal-effects mix for audio review."""

import json
import subprocess
from pathlib import Path

EP = Path(__file__).resolve().parents[1]
AUDIO = EP / "audio"
SFX = EP.parents[1] / "assets" / "sfx"
timing = json.loads((AUDIO / "cuts.json").read_text())
duration = timing["duration_sec"]
reveal = round((timing["cuts"][6]["frame"] + 13) / 24 * 1000)
tail = round((duration - 2.6) * 1000)
words = json.loads((AUDIO / "words.json").read_text())
stay = next(row for row in words if row["word"].lower() == "stay.")
mute_at = stay["start"] - 0.40

graph = (
    "[1:a]asplit=2[early][late];"
    f"[early]afade=t=in:d=0.35,afade=t=out:st={mute_at - 0.16}:d=0.16,"
    f"atrim=duration={mute_at},volume=0.085[music];"
    f"[late]atrim=start={reveal / 1000},asetpts=PTS-STARTPTS,afade=t=in:d=0.45,"
    f"volume=0.070,adelay={reveal}:all=1[return];"
    "[2:a]asplit=2[climax][outro];"
    f"[climax]volume=0.14,adelay={reveal}:all=1[swell];"
    f"[outro]volume=0.095,adelay={tail}:all=1[tail];"
    f"[3:a]volume=0.13,adelay={reveal}:all=1[chime];"
    "[0:a][music][return][swell][tail][chime]amix=inputs=6:duration=first:normalize=0,"
    "alimiter=limit=0.84:level=0:latency=1[mix]"
)
subprocess.run([
    "ffmpeg", "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
    "-i", str(AUDIO / "voice.mp3"), "-i", str(SFX / "roblox-story-bg.mp3"),
    "-i", str(SFX / "music_swell.wav"), "-i", str(SFX / "chime_soft.wav"),
    "-filter_complex", graph, "-map", "[mix]", "-t", str(duration),
    str(AUDIO / "review_mix.wav"),
], check=True)
