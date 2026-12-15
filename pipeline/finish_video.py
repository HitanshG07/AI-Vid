"""V10.1 finish: frames + dialogue -> output/final.mp4 (venvs/audio_cpu)
    python pipeline/finish_video.py stories/<dir>

5-bus STEREO mix at 48 kHz:
  DIALOG   lines placed on the timeline, pre-normalised to -15.0 LUFS / -2.5 dBTP -> output/voice_stem.wav
  BGM      assets/bgm/roblox-story-bg.mp3 (real stereo) looped, -32 LUFS, sidechain-ducked -10 dB under VO (~-42)
  WEATHER  one subtle filtered rain bed, -34 LUFS, ducked -8 dB under VO (~-42)
  SFX      real WAVs from assets/sfx (sfx_director.SFX map), each at -30 LUFS (12-18 dB under VO)
  (beds stem -> output/bgm_stem.wav for the Stage 3 voice-to-BGM separation check)
Master: two-pass loudnorm I=-14 TP=-1.5 LRA=7; pass 2 MUST report linear normalisation and 2 channels, and the
re-measured true peak must stay <= -1.0 dBTP, else FINISH_FAIL.
Captions: V7.4 voice_subs 96 pt ALL-CAPS 1-2 word SafeCenterPop cards (3-colour, pop-scale), Whisper word-timed on
voice_stem.wav and script-locked, one locked MarginV (560). Video: x264 CRF 17, BT.709 matrix + tags.
mix(story_dir) is reused by pipeline/gate05_preview.py.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "audio"))
sys.path.insert(0, str(ROOT / "pipeline"))
import sfx_director as sd  # noqa: E402

SR, FPS = 48000, 30
TP_CAP = -1.0
VO_LUFS, VO_TP = -15.0, -2.5
BGM_LUFS, RAIN_LUFS, SFX_LUFS = -32.0, -34.0, -30.0
BGM_DUCK_DB, RAIN_DUCK_DB = -10.0, -8.0
MARGIN_V = 560


def place(bus, x, t0, gain=1.0):
    s = int(round(t0 * SR))
    if s >= len(bus):
        return
    e = min(len(bus), s + len(x))
    bus[s:e] += gain * x[:e - s]


def load(path, stereo=True):
    x, sr = sf.read(str(path), dtype="float32", always_2d=True)
    if sr != SR:
        from scipy.signal import resample_poly
        x = resample_poly(x, SR, sr, axis=0).astype(np.float32)
    if stereo:
        return x if x.shape[1] == 2 else np.repeat(x[:, :1], 2, axis=1)
    return x.mean(1)


def ffload(path, af=None):
    """Any file (mp3/wav) -> 48 kHz stereo float via ffmpeg, optional filter."""
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        out = Path(f.name)
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(path)] + (["-af", af] if af else []) + ["-ac", "2", "-ar", str(SR), str(out)]
    subprocess.run(cmd, check=True)
    x = load(out); out.unlink()
    return x


def measure(x):
    """Integrated LUFS + true peak of a stereo float array (ffmpeg ebur128)."""
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        p = f.name
    sf.write(p, x, SR)
    r = subprocess.run(["ffmpeg", "-nostats", "-i", p, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    Path(p).unlink()
    s = r.stderr[r.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+|-inf) LUFS", s)
    tp = re.search(r"True peak:\s+Peak:\s+(-?[\d.]+|-inf)", s, re.S)
    f = lambda m: float(m.group(1)) if m and m.group(1) != "-inf" else -99.0   # noqa: E731
    return f(i), f(tp)


def to_lufs(x, target):
    lufs, _ = measure(x)
    return x * (10 ** ((target - lufs) / 20)) if lufs > -90 else x


def limit(x, peak_db):
    """Look-ahead brickwall (ffmpeg alimiter, 5 ms attack / 50 ms release), no make-up gain."""
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        src = Path(f.name)
    dst = src.with_name(src.stem + "_lim.wav")
    sf.write(src, x, SR)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af",
                    f"alimiter=limit={10 ** (peak_db / 20):.4f}:attack=5:release=50:level=disabled", str(dst)], check=True)
    y, _ = sf.read(dst, dtype="float32", always_2d=True)
    src.unlink(); dst.unlink()
    return y[:len(x)]


def duck_gain(dialog, depth_db=-10.0, attack=0.06, release=0.25):
    mono = dialog.mean(1) if dialog.ndim == 2 else dialog
    hop = 480
    env = np.sqrt(np.convolve(mono ** 2, np.ones(hop) / hop, mode="same"))
    active = (env > 0.01).astype(np.float64)
    g = np.empty_like(active); acc = 0.0
    a, r = np.exp(-hop / (attack * SR)), np.exp(-hop / (release * SR))
    for i, v in enumerate(active[::hop]):
        coef = a if v > acc else r
        acc = coef * acc + (1 - coef) * v
        g[i * hop:(i + 1) * hop] = acc
    return ((10 ** (depth_db / 20)) ** g)[:, None].astype(np.float32)


def loudnorm_two_pass(src, dst):
    af = "loudnorm=I=-14:TP=-1.5:LRA=7"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(src), "-af", af + ":print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = json.loads(r.stderr[r.stderr.rfind("{"):r.stderr.rfind("}") + 1])
    af2 = (f"{af}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
           f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true:print_format=json")
    r2 = subprocess.run(["ffmpeg", "-y", "-hide_banner", "-nostats", "-i", str(src), "-af", af2 + ",aresample=48000",
                         "-ar", "48000", "-ac", "2", str(dst)], capture_output=True, text=True, check=True)
    m2 = json.loads(r2.stderr[r2.stderr.rfind("{"):r2.stderr.rfind("}") + 1])
    return m, m2


def true_peak(path):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    s = r.stderr[r.stderr.rfind("Summary:"):]
    m = re.search(r"True peak:\s+Peak:\s+(-?[\d.]+|-inf)", s, re.S)
    return float(m.group(1)) if m and m.group(1) != "-inf" else -99.0


def channels(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return int(r.stdout.strip() or 0)


def mix(story_dir, out_name="mix_master.wav"):
    d = Path(story_dir).resolve()
    comp = json.loads((d / "compiled.json").read_text(encoding="utf-8"))
    rois_p = d / "qa" / "stage2_rois.json"
    rois = json.loads(rois_p.read_text(encoding="utf-8")) if rois_p.exists() else {}
    out = d / "output"; out.mkdir(exist_ok=True)
    n = int(comp["frames"] / FPS * SR)
    z = lambda: np.zeros((n, 2), np.float32)                         # noqa: E731
    dialog, fx, rain, music = z(), z(), z(), z()
    for s in comp["shots"]:
        if s.get("audio"):
            place(dialog, load(s["audio"]["wav"]), s["audio"]["start"] / FPS)
    for _ in range(2):                                              # limiter costs ~0.3 LU: settle on -15.0
        dialog = limit(to_lufs(dialog, VO_LUFS), VO_TP - 0.5)      # sample-peak margin -> true peak <= -2.5 dBTP
    sf.write(out / "voice_stem.wav", dialog, SR)
    for s in comp["shots"]:
        for name in s.get("sfx", []):
            x = sd.sfx(name)
            if x is not None:
                place(fx, to_lufs(x, SFX_LUFS), s["start"] / FPS + 0.05)
    if any(s.get("weather") == "rain" for s in comp["shots"]):
        bed = sd.rain_bed(n / SR)
        for s in comp["shots"]:                                      # muffled indoors: -6 dB
            if rois.get(str(s["index"]), {}).get("indoor"):
                a, b = int(s["start"] / FPS * SR), int((s["end"] + 1) / FPS * SR)
                bed[a:b] *= 0.5
        rain[:] = to_lufs(bed, RAIN_LUFS)[:n]
    music[:] = np.resize(to_lufs(ffload(ROOT / "assets" / "bgm" / "roblox-story-bg.mp3"), BGM_LUFS), (n, 2))
    beds = music * duck_gain(dialog, BGM_DUCK_DB) + rain * duck_gain(dialog, RAIN_DUCK_DB)
    sf.write(out / "bgm_stem.wav", beds, SR)
    pre, master = out / "mix_pre.wav", out / out_name
    m = limit(dialog + fx + beds, -3.5)                             # headroom so pass 2 stays linear at -14 / -1.5
    sf.write(pre, m.astype(np.float32), SR)
    p1, p2 = loudnorm_two_pass(pre, master)
    if p2.get("normalization_type") != "linear":
        sys.exit(f"FINISH_FAIL loudnorm pass 2 fell back to {p2.get('normalization_type')} (dynamic) - fix the mix levels")
    if channels(master) != 2:
        sys.exit("FINISH_FAIL master is not stereo")
    tp = true_peak(master)
    if tp > TP_CAP:
        sys.exit(f"FINISH_FAIL master true peak {tp} dBTP > {TP_CAP}")
    stats = {"voice_lufs": measure(dialog)[0], "bgm_lufs": measure(music)[0], "beds_lufs_ducked": measure(beds)[0],
             "loudnorm_pass1": p1, "loudnorm_pass2": p2, "master_tp": tp, "channels": 2}
    return master, stats


def build_subs(d, comp, path):
    import voice_subs as vs
    script = " ".join(s["line"] for s in comp["shots"] if s.get("line"))
    words = vs.script_lock(vs.word_timestamps(d / "output" / "voice_stem.wav", script), script)
    path.write_text(vs.build_ass(words, "SafeCenterPop", max_words=2, max_chars=12, size=96, margin_v=MARGIN_V,
                                 min_card_sec=0.30), encoding="utf-8")
    return len(words)


def main(story_dir):
    d = Path(story_dir).resolve()
    comp = json.loads((d / "compiled.json").read_text(encoding="utf-8"))
    master, stats = mix(d)
    subs = d / "output" / "subs.ass"
    nwords = build_subs(d, comp, subs)
    out = d / "output" / "final.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", "frames/f%05d.png", "-i", master.name,
                    "-vf", "subtitles=subs.ass,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
                    "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-shortest", "final.mp4"],
                   check=True, cwd=d / "output")
    tp_final = true_peak(out)
    rep = {**stats, "final_tp": tp_final, "caption_margin_v": MARGIN_V, "caption_words": nwords}
    (d / "qa" / "finish.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    if tp_final > TP_CAP:
        sys.exit(f"FINISH_FAIL final.mp4 true peak {tp_final} dBTP > {TP_CAP} (AAC overshoot)")
    print(f"FINISH_OK {out} master TP {stats['master_tp']} / final TP {tp_final} dBTP, VO {stats['voice_lufs']} LUFS")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        g = duck_gain(np.concatenate([np.zeros(SR), 0.3 * np.ones(SR)]).astype(np.float32), -10.0)
        assert g[:SR // 2].min() > 0.95 and g[-SR // 2:].max() < 0.35
        x = (0.5 * np.sin(np.linspace(0, 2000 * np.pi, SR * 2)))[:, None].repeat(2, 1).astype(np.float32)
        assert abs(measure(to_lufs(x, -20.0))[0] + 20.0) < 0.5
        assert np.abs(limit(x * 4, -3.0)).max() <= 10 ** (-3.0 / 20) + 1e-3
        print("FINISH_SELFTEST_OK")
    else:
        main(sys.argv[1])
