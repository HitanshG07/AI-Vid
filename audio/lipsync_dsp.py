"""Audio-driven mouth shapes, no AI model (run with normal Python or inside Blender; numpy + ffmpeg).

    mouth_frames(voice_mp3, fps=24)  -> [[open, wide, round], ...] one row per video frame, values 0..1
    write_mouth_json(episode_dir)    -> audio/mouth.json  {"fps": 24, "frames": [...]}
    talk_frame(o, w, r)              -> mouth shape name: closed | s | a | e | o | wide

How it works: decode to 16 kHz mono float, split the voice into a dark band (200-900 Hz, "oo/oh" vowels) and a
bright band (2200-5500 Hz, "ee/s" sounds) with 2nd-order Butterworth band filters, take windowed RMS per video frame,
normalise loudness between a quiet floor and a loud ceiling (percentiles, so it adapts to any voice level),
smooth the jaw with a fast attack / slower release, and derive width/roundness from the bright-vs-dark balance.
"""
import json
import subprocess
from pathlib import Path

import numpy as np

SR = 16000


def decode(path, sr=SR):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def _biquad(x, kind, f0, sr=SR, q=0.7071):
    """Direct-form-I 2nd-order high/low-pass (bilinear transform, Butterworth Q)."""
    w = 2 * np.pi * f0 / sr
    cw, alpha = np.cos(w), np.sin(w) / (2 * q)
    if kind == "lp":
        b = np.array([(1 - cw) / 2, 1 - cw, (1 - cw) / 2])
    else:
        b = np.array([(1 + cw) / 2, -(1 + cw), (1 + cw) / 2])
    a = np.array([1 + alpha, -2 * cw, 1 - alpha])
    b, a = b / a[0], a / a[0]
    try:
        from scipy.signal import lfilter  # fast path when scipy exists
        return lfilter(b, a, x)
    except ImportError:
        y = np.zeros_like(x)
        x1 = x2 = y1 = y2 = 0.0
        for i, xi in enumerate(x):
            yi = b[0] * xi + b[1] * x1 + b[2] * x2 - a[1] * y1 - a[2] * y2
            x2, x1, y2, y1 = x1, xi, y1, yi
            y[i] = yi
        return y


def _band(x, lo, hi):
    for _ in range(2):                       # two passes each side = steeper skirts
        x = _biquad(x, "hp", lo)
    for _ in range(2):
        x = _biquad(x, "lp", hi)
    return x


def _rms_frames(x, fps, n):
    hop = SR / fps
    win = int(hop * 1.5)
    out = np.zeros(n)
    for i in range(n):
        c = int(i * hop + hop / 2)
        seg = x[max(0, c - win // 2): c + win // 2]
        out[i] = np.sqrt(np.mean(seg * seg)) if len(seg) else 0.0
    return out


def mouth_frames(voice, fps=24, samples=None):
    x = decode(voice) if samples is None else np.asarray(samples, dtype=np.float64)
    n = int(np.ceil(len(x) / SR * fps))
    if n == 0:
        return []
    loud = _rms_frames(x, fps, n)
    dark = _rms_frames(_band(x, 200, 900), fps, n)
    bright = _rms_frames(_band(x, 2200, 5500), fps, n)
    ceil = np.percentile(loud, 97)
    quiet = np.percentile(loud, 30) * 1.5
    span = max(ceil - quiet, 1e-9)
    raw_tilt = bright / np.maximum(dark + bright, 1e-9)           # 0 = dark "oo", 1 = bright "ee"
    voiced = raw_tilt[loud > quiet]
    if len(voiced) >= 20:
        # relative to THIS voice: a deep narrator is always "dark" in absolute terms, so spread its own
        # 15th..85th percentile tilt over 0.1..0.9 (keeps e/o variety for any voice)
        t_lo, t_hi = np.percentile(voiced, 15), np.percentile(voiced, 85)
        tilt_all = np.clip(0.1 + 0.8 * (raw_tilt - t_lo) / max(t_hi - t_lo, 1e-9), 0.0, 1.0)
    else:
        tilt_all = raw_tilt
    jaw, rows = 0.0, []
    for i in range(n):
        level = max(0.0, (loud[i] - quiet) / span)
        target = min(1.0, level ** 0.8)
        jaw += (target - jaw) * (0.7 if target > jaw else 0.45)
        if jaw <= 0.06:
            rows.append([0.0, 0.0, 0.0])
            continue
        tilt = tilt_all[i]
        rnd = jaw * max(0.0, 0.5 - tilt) * 1.4
        opn = jaw * 0.88 + jaw * (1 - tilt) * 0.45 + rnd * 0.3 + min(1.0, level) * 0.55
        wide = min(1.0, tilt * 1.6) * jaw
        rows.append([round(float(min(1.0, max(0.0, v))), 2) for v in (opn, wide, rnd)])
    return rows


TALK_SHAPES = ("closed", "s", "a", "e", "o", "wide")


def talk_frame(opn, wide, rnd):
    """Mouth shape for one frame: closed (silent), s (barely open), e (bright/wide vowel),
    o (dark/round vowel), wide (shout, fully open), a (normal open)."""
    if opn < 0.12:
        return "closed"
    if opn < 0.4:
        return "s"
    if wide > 0.5:
        return "e"
    if rnd > 0.2:
        return "o"
    return "wide" if opn >= 0.97 else "a"


def write_mouth_json(episode_dir, fps=24):
    ep = Path(episode_dir)
    frames = mouth_frames(ep / "audio" / "voice.mp3", fps)
    out = ep / "audio" / "mouth.json"
    out.write_text(json.dumps({"fps": fps, "frames": frames}), encoding="utf-8")
    return out


if __name__ == "__main__":
    # self-check on speech-like input (syllable bursts + pauses, like real narration):
    # silence stays closed; a dark 400 Hz syllable opens round; a bright 3.5 kHz syllable opens wide
    def syl(f, sec=0.4):
        t = np.arange(int(SR * sec)) / SR
        return 0.6 * np.sin(2 * np.pi * f * t) * np.sin(np.pi * t / sec) ** 0.3
    gap = np.zeros(int(SR * 0.5))
    sig = np.concatenate([gap, gap, syl(400), gap, syl(3500), gap])
    rows = mouth_frames(None, 24, samples=sig)
    quiet, low, high = rows[6], rows[24 + 5], rows[24 + 22 + 5]   # mid-gap, mid-dark syllable, mid-bright syllable
    assert quiet == [0.0, 0.0, 0.0], quiet
    assert low[0] > 0.5 and low[1] < 0.3 and low[2] > 0.2, low
    assert high[0] > 0.5 and high[1] > 0.5 and high[2] < 0.05, high
    assert talk_frame(*quiet) == "closed" and talk_frame(*low) == "o" and talk_frame(*high) == "e"
    assert talk_frame(0.2, 0, 0) == "s" and talk_frame(0.6, 0, 0) == "a" and talk_frame(1.0, 0, 0) == "wide"
    print("LIPSYNC_OK", quiet, low, high)
