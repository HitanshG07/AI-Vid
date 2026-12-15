"""Real SFX + rain bed from assets/sfx (no synthesis). 48 kHz stereo float32.
    sfx(name) -> np.ndarray (n, 2) or None for bed-only cues;  rain_bed(sec) -> (n, 2)
Unknown SFX names raise KeyError (fail closed: a story must only use sounds that exist)."""
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 48000
SFX_DIR = Path(__file__).resolve().parent.parent / "assets" / "sfx"
SFX = {                                   # story cue -> assets/sfx file (None = covered by the rain bed)
    "desk_slam_heavy": "thud.wav",
    "door_creak": "rope_creak.wav",
    "whoosh_fast": "whoosh.wav",
    "splash_slip": "splash.wav",
    "splash_big": "swim_splash.wav",
    "thud_cartoon": "stone_thud.wav",
    "umbrella_open": "whoosh_hit.wav",
    "stinger_comedy": "music_end_chime.wav",
    "stinger_comedy_vinyl": "music_end_chime.wav",
    "rain_indoor_muffled": None,
}
RAIN_SRC = "waves_heavy.wav"              # ponytail: stand-in hiss; swap in a real rain recording when one is licensed


def _ff(path, af=None):
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        out = f.name
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path)] + (["-af", af] if af else []) +
                   ["-ac", "2", "-ar", str(SR), out], check=True)
    x, _ = sf.read(out, dtype="float32", always_2d=True)
    Path(out).unlink()
    return x


def sfx(name):
    f = SFX[name]
    return None if f is None else _ff(SFX_DIR / f)


def rain_bed(sec):
    """Subtle filtered bed: band-limited (1.2-7 kHz) hiss, crossfaded loop to `sec`."""
    x = _ff(SFX_DIR / RAIN_SRC, "highpass=f=1200,lowpass=f=7000")
    n, fade = int(sec * SR), int(0.5 * SR)
    ramp = np.linspace(0, 1, fade, dtype=np.float32)[:, None]
    loop = x.copy()
    loop[:fade] = x[:fade] * ramp + x[-fade:] * (1 - ramp)            # seamless wrap
    body = loop[:-fade]
    reps = int(np.ceil(n / len(body))) + 1
    return np.tile(body, (reps, 1))[:n]


if __name__ == "__main__":
    for k, v in SFX.items():
        x = sfx(k)
        assert v is None or (x.ndim == 2 and x.shape[1] == 2 and len(x) > SR * 0.2 and np.isfinite(x).all()), k
    b = rain_bed(7.3)
    assert b.shape == (int(7.3 * SR), 2) and b.std() > 1e-4
    try:
        sfx("pixabay_boom"); raise SystemExit("unknown sfx accepted")
    except KeyError:
        pass
    print("SFX_DIRECTOR_OK", len(SFX), "cues")
