"""Procedural SFX + BGM (original, synthesized - no stock libraries). 48 kHz mono float.
    sfx(name) -> np.ndarray          beds: rain_bed(sec, indoor), bgm(sec, bpm)
Unknown SFX names raise KeyError (fail closed: a story must only use sounds that exist)."""
import numpy as np

SR = 48000
RNG = np.random.default_rng(20)


def _t(sec):
    return np.arange(int(SR * sec)) / SR


def _lp(x, a):
    """one-pole low-pass, a in (0,1): higher = darker"""
    y = np.empty_like(x); acc = 0.0
    for i, v in enumerate(x):
        acc = a * acc + (1 - a) * v; y[i] = acc
    return y


def _env(n, attack, decay):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t / decay)


def _noise(sec):
    return RNG.standard_normal(int(SR * sec)).astype(np.float64)


def thump(f0=70, sec=0.45, drop=0.5):
    t = _t(sec)
    f = f0 * (1 - drop * t / sec)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), 0.002, 0.12)


def splash(sec=0.7, dark=0.6):
    n = _noise(sec)
    return (_lp(n, dark) - _lp(n, 0.97)) * _env(len(n), 0.005, sec / 3) * 2.5


def whoosh(sec=0.5):
    n = _noise(sec); t = _t(sec)
    a = 0.95 - 0.5 * np.sin(np.pi * t / sec)
    y = np.empty_like(n); acc = 0.0
    for i, v in enumerate(n):
        acc = a[i] * acc + (1 - a[i]) * v; y[i] = acc
    return y * np.sin(np.pi * t / sec) * 3


def creak(sec=0.7):
    t = _t(sec)
    f = 420 + 160 * np.sin(2 * np.pi * 3 * t) + 40 * RNG.standard_normal(len(t)).cumsum() / np.sqrt(len(t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sign(np.sin(ph)) * 0.3 + np.sin(2 * ph) * 0.3) * np.sin(np.pi * t / sec) ** 0.5 * 0.6


def fwoomp(sec=0.5):
    n = _noise(sec); t = _t(sec)
    return _lp(n, 0.9) * np.sin(np.pi * np.minimum(1, t / (sec * 0.7))) * 4


def stinger(sec=1.6):
    """descending 'wah-wah-wah-waaah' (sawtooth with wobble)"""
    out = []
    for i, (f, d) in enumerate(((392, 0.32), (370, 0.32), (349, 0.32), (330, 0.64))):
        t = _t(d)
        ff = f * (1 + 0.012 * np.sin(2 * np.pi * (6 if i == 3 else 0) * t))
        ph = np.cumsum(ff) / SR
        saw = 2 * (ph % 1) - 1
        out.append(_lp(saw, 0.6) * _env(len(t), 0.02, d * 1.2) * np.minimum(1, (d - t) / 0.03))
    return np.concatenate(out) * 0.8


SFX = {
    "desk_slam_heavy": lambda: thump(85, 0.5) + 0.4 * np.pad(splash(0.25, 0.3), (0, int(SR * 0.25))),
    "door_creak": creak,
    "whoosh_fast": whoosh,
    "splash_slip": lambda: splash(0.6, 0.5),
    "splash_big": lambda: splash(1.1, 0.7) * 1.3,
    "thud_cartoon": lambda: thump(120, 0.4, 0.7),
    "umbrella_open": fwoomp,
    "stinger_comedy": stinger,
    "stinger_comedy_vinyl": stinger,
    "rain_indoor_muffled": lambda: rain_bed(1.0, indoor=True),
}


def sfx(name):
    x = SFX[name]()
    return (x / (np.abs(x).max() + 1e-9) * 0.7).astype(np.float32)


def rain_bed(sec, indoor=False):
    n = _noise(sec)
    y = _lp(n, 0.85 if indoor else 0.35)
    drops = (RNG.random(len(n)) < (0.0008 if not indoor else 0.0002)) * RNG.random(len(n))
    y = y + _lp(drops * 6, 0.5)
    return (y / (np.abs(y).max() + 1e-9) * (0.25 if indoor else 0.45)).astype(np.float32)


def bgm(sec, bpm=124):
    """original chiptune loop: square lead (C major pentatonic hook), triangle bass, noise hat."""
    beat = 60 / bpm
    t = _t(sec)
    out = np.zeros(len(t))
    hook = [0, 4, 7, 9, 7, 4, 2, 4, 0, 2, 4, 7, 9, 12, 9, 7]          # semitones over C5
    bass = [0, 0, 5, 5, 7, 7, 5, 5]                                   # C F G F
    for i in range(int(sec / (beat / 2))):
        s = int(i * beat / 2 * SR); e = min(len(t), s + int(beat / 2 * SR * 0.9))
        if s >= len(t):
            break
        f = 523.25 * 2 ** (hook[i % 16] / 12)
        tt = np.arange(e - s) / SR
        out[s:e] += 0.18 * np.sign(np.sin(2 * np.pi * f * tt)) * np.exp(-tt / 0.18)
        if i % 2 == 0:
            fb = 130.81 * 2 ** (bass[(i // 4) % 8] / 12)
            tri = 2 * np.abs(2 * ((fb * tt) % 1) - 1) - 1
            out[s:e] += 0.35 * tri * np.exp(-tt / 0.3)
        hs = s + int(beat / 4 * SR)
        hn = min(len(t), hs + int(0.03 * SR))
        if hs < len(t):
            out[hs:hn] += 0.08 * RNG.standard_normal(hn - hs) * np.exp(-np.arange(hn - hs) / SR / 0.01)
    return (out / (np.abs(out).max() + 1e-9) * 0.5).astype(np.float32)


if __name__ == "__main__":
    for n in SFX:
        x = sfx(n)
        assert len(x) > SR * 0.2 and 0.5 < np.abs(x).max() <= 0.71 and np.isfinite(x).all(), n
    b = bgm(4.0)
    assert len(b) == 4 * SR and b.std() > 0.02
    try:
        sfx("pixabay_boom"); raise SystemExit("unknown sfx accepted")
    except KeyError:
        pass
    print("SFX_DIRECTOR_OK", len(SFX), "sfx")
