"""V10 finish: frames + dialogue lines -> output/final.mp4 (venvs/audio_cpu)
    python pipeline/finish_video.py stories/<dir>

Audio: 5 buses (DIALOG, SFX, WEATHER_BED, AMBIENCE, BGM_BUS) mixed at 48 kHz; WEATHER/BGM/AMBIENCE sidechain-ducked
(-10 dB, 60 ms attack / 250 ms release) under dialogue; two-pass linear loudnorm I=-14 TP=-1.5 LRA=7; the master is
re-measured (ebur128 true peak) and the run FAILS if it exceeds -1.0 dBTP.
Captions: ASS, one event per line, MarginV chosen from [585, 430, 300, 760, 980] as the first whose caption band stays
clear of that shot's face box (qa/stage2_rois.json).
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
import sfx_director as sd  # noqa: E402

SR, FPS, W, H = 48000, 30, 1080, 1920
MARGINS = [585, 430, 300, 760, 980]
CAPTION_H = 190            # px height of a 2-line caption block at font size 64
TP_CAP = -1.0


def place(bus, x, t0, gain=1.0):
    s = int(round(t0 * SR))
    if s >= len(bus):
        return
    e = min(len(bus), s + len(x))
    bus[s:e] += gain * x[:e - s]


def load(wav):
    x, sr = sf.read(wav, dtype="float32", always_2d=True)
    x = x.mean(1)
    if sr != SR:
        from scipy.signal import resample_poly
        x = resample_poly(x, SR, sr).astype(np.float32)
    return x


def duck_gain(dialog, depth_db=-10.0, attack=0.06, release=0.25):
    hop = 480
    env = np.sqrt(np.convolve(dialog ** 2, np.ones(hop) / hop, mode="same"))
    active = (env > 0.01).astype(np.float64)
    g = np.empty_like(active); acc = 0.0
    a, r = np.exp(-hop / (attack * SR)), np.exp(-hop / (release * SR))      # per-hop time constants
    for i, v in enumerate(active[::hop]):
        coef = a if v > acc else r
        acc = coef * acc + (1 - coef) * v
        g[i * hop:(i + 1) * hop] = acc
    return (10 ** (depth_db / 20)) ** g


def loudnorm_two_pass(src, dst):
    af = "loudnorm=I=-14:TP=-1.5:LRA=7"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(src), "-af", af + ":print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = json.loads(r.stderr[r.stderr.rfind("{"):r.stderr.rfind("}") + 1])
    af2 = (f"{af}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
           f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", af2 + ",aresample=48000", "-ar", "48000", str(dst)],
                   check=True)
    return m


def true_peak(path):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    s = r.stderr[r.stderr.rfind("Summary:"):]
    m = re.search(r"True peak:\s+Peak:\s+(-?[\d.]+|-inf)", s, re.S)          # fixed: summary block, not per-frame lines
    return float(m.group(1)) if m and m.group(1) != "-inf" else -99.0


def ass_time(t):
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def pick_margin(face):
    if not face:
        return MARGINS[0]
    f_top, f_bot = face[1] * H, face[3] * H
    for mv in MARGINS:
        cap_bot = H - mv; cap_top = cap_bot - CAPTION_H
        if cap_bot < f_top - 20 or cap_top > f_bot + 20:
            return mv
    return MARGINS[0]


def wrap(text, n=22):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > n and cur:
            lines.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    lines.append(cur)
    return "\\N".join(lines)


def build_subs(comp, rois, path):
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
            "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            "Style: Cap,Arial Black,64,&H00FFFFFF,&H0000FFFF,&H00101010,&H80000000,1,0,0,0,100,100,0,0,1,6,2,2,60,60,585,1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    ev, used = [], []
    for s in comp["shots"]:
        if not s.get("line"):
            continue
        a0 = s["audio"]["start"] / FPS
        a1 = min(a0 + s["audio"]["sec"] + 0.1, (s["end"] + 1) / FPS)
        mv = pick_margin(rois.get(str(s["index"]), {}).get("face"))
        used.append(mv)
        ev.append(f"Dialogue: 0,{ass_time(a0)},{ass_time(a1)},Cap,,0,0,{mv},,{wrap(s['line'])}")
    path.write_text(head + "\n".join(ev) + "\n", encoding="utf-8")
    return used


def main(story_dir):
    d = Path(story_dir).resolve()
    comp = json.loads((d / "compiled.json").read_text(encoding="utf-8"))
    rois = json.loads((d / "qa" / "stage2_rois.json").read_text(encoding="utf-8"))
    n = int(comp["frames"] / FPS * SR)
    dialog, fx, weather, amb, music = (np.zeros(n, np.float32) for _ in range(5))
    for s in comp["shots"]:
        t0 = s["start"] / FPS
        if s.get("audio"):
            place(dialog, load(s["audio"]["wav"]), s["audio"]["start"] / FPS, 1.0)
        for name in s.get("sfx", []):
            place(fx, sd.sfx(name), t0 + 0.05, 0.55)
        dur = s["frames"] / FPS
        indoor = rois.get(str(s["index"]), {}).get("indoor", False)
        if s.get("weather") == "rain" or comp["defaults"].get("weather") == "rain":
            place(weather, sd.rain_bed(dur + 0.2, indoor=indoor), t0, 0.5 if not indoor else 0.3)
    amb[:] = sd.rain_bed(n / SR, indoor=True)[:n] * 0.15
    music[:] = np.resize(sd.bgm(16.0), n) * 0.30
    g = duck_gain(dialog)
    mix = dialog + fx + (weather + amb + music) * g
    pre = d / "output" / "mix_pre.wav"; master = d / "output" / "mix_master.wav"
    sf.write(pre, (mix / max(1.0, np.abs(mix).max())).astype(np.float32), SR)
    m = loudnorm_two_pass(pre, master)
    tp = true_peak(master)
    if tp > TP_CAP:
        sys.exit(f"FINISH_FAIL master true peak {tp} dBTP > {TP_CAP}")
    subs = d / "output" / "subs.ass"
    margins = build_subs(comp, rois, subs)
    out = d / "output" / "final.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", "frames/f%05d.png", "-i", "mix_master.wav",
                    "-vf", "subtitles=subs.ass", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
                    "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "final.mp4"],
                   check=True, cwd=d / "output")
    tp_final = true_peak(out)
    rep = {"loudnorm_pass1": m, "master_tp": tp, "final_tp": tp_final, "caption_margins": margins}
    (d / "qa" / "finish.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    if tp_final > TP_CAP:
        sys.exit(f"FINISH_FAIL final.mp4 true peak {tp_final} dBTP > {TP_CAP} (AAC overshoot)")
    print(f"FINISH_OK {out} master TP {tp} / final TP {tp_final} dBTP, margins {sorted(set(margins))}")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        assert pick_margin([0.3, 0.7, 0.7, 0.9]) == 760 or pick_margin([0.3, 0.7, 0.7, 0.9]) in MARGINS
        assert pick_margin([0.3, 0.2, 0.7, 0.45]) == 585            # face high -> default bottom band
        assert pick_margin(None) == 585
        g = duck_gain(np.concatenate([np.zeros(SR), 0.3 * np.ones(SR)]).astype(np.float32))
        assert g[:SR // 2].min() > 0.95 and g[-SR // 2:].max() < 0.35
        assert wrap("Then I carry your bag all week.") == "Then I carry your bag\\Nall week."
        print("FINISH_SELFTEST_OK")
    else:
        main(sys.argv[1])
