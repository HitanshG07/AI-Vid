"""Unit tests for V12V2 audio_master_v12 bgm_segments and single-bgm compatibility."""
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import audio_master_v12 as am  # noqa: E402


def _make_words(n_words: int, step: float = 0.5):
    return [{"word": f"w{i}", "start": round(i * step, 3), "end": round((i + 1) * step, 3)} for i in range(n_words)]


def test_bgm_segments_crossfade_and_single_bgm_compat():
    sr = 100
    words = _make_words(10, step=1.0)
    n = 10 * sr

    def fake_load(path, sec=None):
        val = 1.0 if "seg0" in Path(path).name or "single" in Path(path).name else 2.0
        length = max(1, int(round((sec or 10.0) * sr)))
        return np.full((length, 2), val, dtype=np.float32)

    # Single-track legacy bgm still works identically
    single = am.build_bgm_track({"bgm": "single.mp3", "bgm_db": 0}, words, n, 10.0, loader=fake_load, sr=sr)
    assert single.shape == (n, 2)
    assert np.allclose(single, 1.0, atol=1e-5)

    # Multi-segment bgm_segments performs smooth equal-power crossfade at boundary (t = 5.0 s, cf = 2.0 s -> [4.0, 6.0])
    cfg = {
        "bgm_segments": [
            {"from_word": 0, "to_word": 4, "file": "seg0.mp3", "db": 0, "crossfade_sec": 2.0},
            {"from_word": 5, "to_word": 9, "file": "seg1.mp3", "db": 0, "crossfade_sec": 2.0},
        ]
    }
    multi = am.build_bgm_track(cfg, words, n, 10.0, loader=fake_load, sr=sr)
    assert multi.shape == (n, 2)
    assert np.allclose(multi[:390], 1.0, atol=1e-5)
    assert np.allclose(multi[610:], 2.0, atol=1e-5)
    mid = float(multi[500, 0])
    expected_mid = (1.0 + 2.0) * np.sin(np.pi / 4.0)
    assert abs(mid - expected_mid) < 0.05
